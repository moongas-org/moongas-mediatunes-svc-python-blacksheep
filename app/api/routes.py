"""
JSON API routes consumed by the mediatunes-svc web frontend.

The frontend single-page application lives in a separate repo; these
endpoints expose the media library data as JSON so it can render pages
client-side. They reuse the filtering/counting logic in
app/utils/mediascan_db/.
"""

import random
import secrets
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, cast

from blacksheep import Application, Request, Response, json
from blacksheep.exceptions import BadRequest, NotFound
from mediascan.utils.db.track.track_data_with_album_and_artist_data import (
    TrackDataWithAlbumAndArtistData,
)

from app.types.arg_types import args_dict_to_str
from app.utils.app_utils import (
    get_config,
    get_mediascan_db_albums,
    get_mediascan_db_artists,
    get_mediascan_db_tracks_album_artist_joined,
    get_state,
)
from app.utils.mediascan_db.albums import get_album, get_albums_with_total
from app.utils.mediascan_db.artists import (
    LanguageNames,
    get_artist,
    get_country_code_name_map,
    get_language_code_name_map,
    get_region_code_name_map,
    get_word_cloud_data_artists,
)
from app.utils.mediascan_db.mediafiles import get_mediafiles
from app.utils.mediascan_db.tracks import (
    get_artist_counts,
    get_cover_path,
    get_genre_counts,
    get_tracks_with_total,
    get_tracks_list,
    get_word_cloud_data_genres,
)
from app.utils.mediascan_db.trackstreaming import get_trackstreaming
from app.utils.request_args_utils import get_request_args
from app.utils.pagination import seeded_positions


class AlbumRow(NamedTuple):
    """Typed view of get_album(); SQLite returns explicitcover as a 0/1 integer."""

    id: int
    path: str
    name: str
    year: int
    explicitcover: int


def _album_json(album: AlbumRow) -> Dict[str, Any]:
    return {
        "id": int(album.id),
        "path": str(album.path),
        "name": str(album.name),
        "year": int(album.year),
        "explicitCover": bool(album.explicitcover),
    }


class ArtistRow(NamedTuple):
    """
    Typed view of an artist row, as returned by get_artist()
    (a pandas namedtuple built from the 'artist' table).
    """

    name: str
    countrycode: str
    regioncode: str
    city: str
    languagecode: str


def _pagination_args(request: Request) -> tuple[str, int]:
    seeds = request.query.get("seed")
    seed = seeds[0] if seeds else secrets.token_hex(8)
    offsets = request.query.get("offset")
    try:
        offset = int(offsets[0]) if offsets else 0
    except ValueError as ex:
        raise BadRequest("offset must be a non-negative integer.") from ex
    if offset < 0 or offset > 2**63 - 1 or len(seed) > 128:
        raise BadRequest("Invalid pagination parameters.")
    return seed, offset


def _pagination_metadata(
    seed: str, offset: int, limit: int, count: int, total: int
) -> Dict[str, Any]:
    return {
        "seed": seed,
        "offset": offset,
        "limit": limit,
        "hasMore": limit > 0 and count > limit,
        "total": total,
    }


def _artist_geo_counts(app: Application, kind: str) -> List[Dict[str, Any]]:
    """
    Count artists by a geo attribute and return user-facing names plus the
    filter criteria (so the client can build its own router links).
    """
    artists_df = get_mediascan_db_artists(app)

    country_map = get_country_code_name_map(app)
    region_map = get_region_code_name_map(app)
    language_map = get_language_code_name_map(app)

    # uniq_key -> [display_value, criteria_dict, count]
    counts: Dict[str, List[Any]] = {}
    name = ""
    for row in artists_df.itertuples():
        cc = str(row.countrycode)
        rc = str(row.regioncode)
        city = str(row.city)
        lc = str(row.languagecode)
        criteria: Dict[str, str] = {}
        value: str | LanguageNames
        if kind == "countries":
            name = "Country"
            if cc not in country_map:
                app.logger.error("Failed to find name for countrycode=%s", cc)
                continue
            value = country_map[cc]
            criteria = {"countryCode": cc}
        elif kind == "regions":
            name = "Region"
            if rc not in region_map:
                app.logger.error("Failed to find name for regioncode=%s", rc)
                continue
            value = region_map[rc]
            criteria = {"regionCode": rc}
        elif kind == "languages":
            name = "Language"
            if lc not in language_map:
                app.logger.error("Failed to find name for languagecode=%s", lc)
                continue
            value = language_map[lc]
            criteria = {"languageCode": lc}
        elif kind == "cities":
            name = "City"
            qualifiers: List[str] = []
            if rc in region_map:
                qualifiers.append(region_map[rc])
            if cc in country_map:
                qualifiers.append(country_map[cc])
            value = city
            if len(qualifiers):
                value = f"{city} ({', '.join(qualifiers)})"
            criteria = {"city": city, "regionCode": rc, "countryCode": cc}
        else:
            raise NotFound()

        display_key = value["nameEn"] if isinstance(value, dict) else value
        uniq_key = f"{display_key}|{sorted(criteria.items())}"
        if uniq_key in counts:
            counts[uniq_key][2] += 1
        else:
            counts[uniq_key] = [value, criteria, 1]

    # default sort: by count (descending)
    items = sorted(counts.values(), key=lambda item: item[2], reverse=True)
    return [
        {"name": name, "value": value, "criteria": criteria, "count": count}
        for value, criteria, count in items
    ]


def register_routes(app: Application, url_prefix: str = "") -> None:
    # url_prefix is used verbatim (from serverConfig.urlPrefix); to serve the
    # API under /api, set urlPrefix: /api in the config — it is NOT appended here.
    @app.router.get(url_prefix + "/config")
    async def api_config() -> Response:
        """Client-facing configuration (playback methods, limits, feature flags)."""
        cfg = get_config(app)
        return json(
            {
                "playbackMethodLocalEnabled": cfg.playback_methods.local.enabled,
                "webSearchPlaybackMethods": [
                    {"name": m.name, "searchQueryUrlFormat": m.search_query_url_format}
                    for m in cfg.playback_methods.webSearch
                    if m.enabled
                ],
                "ageVerification": cfg.age_verification,
                "limitBandwidth": cfg.limit_bandwidth,
                "maxResults": cfg.max_results,
                "maxResultsAlbumCovers": cfg.max_results_album_covers,
                "presentYear": datetime.now().year,
            }
        )

    @app.router.get(url_prefix + "/albums")
    async def albums(request: Request) -> Response:
        args = get_request_args(request)
        seed, offset = _pagination_args(request)
        app.logger.debug("api/albums args=%s", args_dict_to_str(args))
        album_list, total = get_albums_with_total(
            app,
            get_mediascan_db_albums(app),
            args,
            (seed, offset),
        )
        limit = get_config(app).max_results_album_covers
        pagination = _pagination_metadata(seed, offset, limit, len(album_list), total)
        if limit > 0:
            album_list = album_list[:limit]
        return json(
            {
                "albums": [
                    {
                        "artist": album.artist,
                        "album": album.album,
                        "year": album.year,
                        "coverPath": str(album.cover_path),
                        "explicitCover": album.explicit_cover,
                    }
                    for album in album_list
                ],
                "pagination": pagination,
            }
        )

    @app.router.get(url_prefix + "/album")
    async def album(request: Request) -> Response:
        args = get_request_args(request)
        app.logger.debug("api/album args=%s", args_dict_to_str(args))
        result = cast(
            AlbumRow | None,
            get_album(
                app,
                get_mediascan_db_tracks_album_artist_joined(app),
                get_mediascan_db_albums(app),
                args,
            ),
        )
        if result is None:
            app.logger.error("Album not found for request arguments: %s", args)
            raise NotFound()
        return json({"album": _album_json(result)})

    @app.router.get(url_prefix + "/tracks")
    async def tracks(request: Request) -> Response:
        args = get_request_args(request)
        seed, offset = _pagination_args(request)
        app.logger.debug("api/tracks args=%s", args_dict_to_str(args))
        (track_list, album_row), total = get_tracks_with_total(
            app,
            get_mediascan_db_tracks_album_artist_joined(app),
            args,
            (seed, offset),
        )
        limit = get_config(app).max_results
        pagination = _pagination_metadata(seed, offset, limit, len(track_list), total)
        if limit > 0:
            track_list = track_list[:limit]
        cover_path: Path = Path()
        if len(track_list):
            cover_path = get_cover_path(get_config(app), track_list[0])
        return json(
            {
                "files": [asdict(t) for t in track_list],
                "pagination": pagination,
                "coverPath": str(cover_path),
                "album": (
                    _album_json(cast(AlbumRow, album_row))
                    if album_row is not None
                    else None
                ),
            }
        )

    @app.router.get(url_prefix + "/mediafiles")
    async def mediafiles(request: Request) -> Response:
        track_ids = request.query.get("trackid")
        if not track_ids:
            raise BadRequest("A trackid query parameter is required.")
        try:
            track_id = int(track_ids[0])
        except ValueError as ex:
            raise BadRequest("trackid must be an integer.") from ex

        matching_mediafiles = get_mediafiles(app, track_id)
        return json(
            {"mediafiles": [asdict(mediafile) for mediafile in matching_mediafiles]}
        )

    @app.router.get(url_prefix + "/trackstreaming")
    async def trackstreaming(request: Request) -> Response:
        track_ids = request.query.get("trackid")
        if not track_ids:
            raise BadRequest("A trackid query parameter is required.")
        try:
            track_id = int(track_ids[0])
        except ValueError as ex:
            raise BadRequest("trackid must be an integer.") from ex

        matching_trackstreaming = get_trackstreaming(app, track_id)
        return json(
            {
                "trackstreaming": [
                    asdict(streaming_data) for streaming_data in matching_trackstreaming
                ]
            }
        )

    @app.router.get(url_prefix + "/artists")
    async def artists(request: Request) -> Response:
        args = get_request_args(request)
        seed, offset = _pagination_args(request)
        app.logger.debug("api/artists args=%s", args_dict_to_str(args))
        artist_counts = get_artist_counts(
            app,
            get_mediascan_db_tracks_album_artist_joined(app),
            args,
        )
        limit = get_config(app).max_results
        entries = list(artist_counts.items())
        total = len(entries)
        if request.query.get("sort") == ["random"]:
            positions = seeded_positions(
                get_state(app).engine,
                [name for name, _ in entries],
                seed,
                offset,
                limit + 1 if limit > 0 else 0,
            )
            entries = [entries[position] for position in positions]
        else:
            entries = entries[offset : offset + limit + 1 if limit > 0 else None]
        pagination = _pagination_metadata(seed, offset, limit, len(entries), total)
        if limit > 0:
            entries = entries[:limit]
        return json(
            {
                "artists": [{"name": name, "count": count} for name, count in entries],
                "pagination": pagination,
            }
        )

    @app.router.get(url_prefix + "/artist")
    async def artist(request: Request) -> Response:
        args = get_request_args(request)
        app.logger.debug("api/artist args=%s", args_dict_to_str(args))
        result = cast(
            ArtistRow | None,
            get_artist(
                app,
                get_mediascan_db_artists(app),
                args,
            ),
        )
        if result is None:
            app.logger.error("Artist not found for request arguments: %s", args)
            raise NotFound()
        return json(
            {
                "artist": {
                    "name": str(result.name),
                    "countryCode": str(result.countrycode),
                    "regionCode": str(result.regioncode),
                    "city": str(result.city),
                    "languageCode": str(result.languagecode),
                }
            }
        )

    @app.router.get(url_prefix + "/genres")
    async def genres(request: Request) -> Response:
        sort: str = ""
        values = request.query.get("sort")
        if values:
            sort = values[0]
        genre_counts = get_genre_counts(
            get_mediascan_db_tracks_album_artist_joined(app), sort=sort
        )
        return json(
            {
                "genres": [
                    {"genre": genre, "count": count}
                    for genre, count in genre_counts.items()
                ]
            }
        )

    @app.router.get(url_prefix + "/artist-geo/{kind}")
    async def artist_geo(kind: str, request: Request) -> Response:
        """kind is one of: countries, regions, cities, languages"""
        if kind not in ("countries", "regions", "cities", "languages"):
            raise NotFound()
        seed, offset = _pagination_args(request)
        limit = get_config(app).max_results
        items = _artist_geo_counts(app, kind)
        total = len(items)
        items = items[offset : offset + limit + 1 if limit > 0 else None]
        pagination = _pagination_metadata(seed, offset, limit, len(items), total)
        if limit > 0:
            items = items[:limit]
        return json({"items": items, "pagination": pagination})

    @app.router.get(url_prefix + "/wordcloud/genres")
    async def wordcloud_genres() -> Response:
        return json(
            {
                "words": get_word_cloud_data_genres(
                    get_mediascan_db_tracks_album_artist_joined(app)
                )
            }
        )

    @app.router.get(url_prefix + "/wordcloud/artists")
    async def wordcloud_artists(request: Request) -> Response:
        return json(
            {
                "words": get_word_cloud_data_artists(
                    app,
                    get_mediascan_db_artists(app),
                    get_request_args(request),
                )
            }
        )

    @app.router.get(url_prefix + "/random-track")
    async def random_track(request: Request) -> Response:
        """
        Same behavior as main.api_track (/api/track on the main router):
        returns a single random track matching the filter args.
        """
        cfg = get_config(app)
        args = get_request_args(request)
        app.logger.debug("api/random-track args=%s", args_dict_to_str(args))
        tracks_list: List[TrackDataWithAlbumAndArtistData] = get_tracks_list(
            app,
            get_mediascan_db_tracks_album_artist_joined(app),
            args,
        )
        if not len(tracks_list):
            raise NotFound()
        track = random.choice(tracks_list)
        cover_path = get_cover_path(cfg, track)
        return json(
            {
                "path": track.path,
                "coverPath": str(cover_path),
                "artist": track.artist,
                "albumartist": track.albumartist,
                "album": track.album,
                "title": track.title,
                "genre": track.genre,
                "year": track.year,
                "countryCode": track.countryCode,
                "regionCode": track.regionCode,
                "city": track.city,
                "languageCode": track.languageCode,
            }
        )
