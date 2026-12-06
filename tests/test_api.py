# pyright: reportUnknownMemberType=false
# ^ blacksheep.testing.TestClient stub types (e.g. ClientSession.get) contain Unknown,
#   which strict mode flags at every call site; suppressed file-wide for tests.

from functools import partial
from pathlib import Path
import sqlite3
from typing import Any, cast

import pytest
from blacksheep import Application
from blacksheep.server.routing import Router
from blacksheep.testing import TestClient
from mediascan.utils.db.mediafile.mediafile_data import MediaFileData
from mediascan.utils.db.trackstreaming.trackstreaming_data import TrackStreamingData
from mediascan.utils.db.track.track_data_with_album_and_artist_data import (
    TrackDataWithAlbumAndArtistData,
)

from app import create_app
from app.types.config.mediatunes_svc_config import MediatunesServiceConfig
from app.types.config.server_config import ServerConfig
from app.utils.app_utils import (
    get_config,
    get_mediascan_db_albums,
    get_mediascan_db_mediafiles,
    get_mediascan_db_trackstreaming,
    get_mediascan_db_tracks_album_artist_joined,
)
from app.utils.mediascan_db.mediafiles import get_mediafiles
from app.utils.mediascan_db.trackstreaming import get_trackstreaming


@pytest.fixture(autouse=True)
def isolated_router(monkeypatch: pytest.MonkeyPatch) -> None:
    # The default shared router can retain handlers bound to a previous test app.
    monkeypatch.setattr("app.Application", partial(Application, router=Router()))


@pytest.fixture()
def db_file(tmp_path: Path) -> Path:
    db_file = tmp_path / "api_test.db"
    conn = sqlite3.connect(db_file)
    conn.execute("""
        CREATE TABLE track (
            id INTEGER PRIMARY KEY,
            path TEXT,
            albumid INTEGER,
            artistid INTEGER,
            title TEXT,
            artist TEXT,
            albumartist TEXT,
            album TEXT,
            genre TEXT,
            year TEXT,
            hasspotify BOOLEAN,
            hasmedia BOOLEAN,
            haslyricstxt BOOLEAN,
            haslyricslrc BOOLEAN
        )
        """)
    conn.execute("""
        CREATE TABLE album (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT UNIQUE,
            name TEXT,
            year INTEGER,
            explicitcover BOOLEAN,
            hascover BOOLEAN,
            genre TEXT,
            artistid INTEGER
        )
        """)
    conn.execute("""
        CREATE TABLE artist (
            id INTEGER PRIMARY KEY,
            path TEXT UNIQUE,
            name TEXT,
            countrycode TEXT,
            regioncode TEXT,
            city TEXT,
            languagecode TEXT
        )
        """)
    conn.execute("""
        CREATE TABLE mediafile (
            id INTEGER PRIMARY KEY,
            albumpath TEXT,
            artistpath TEXT,
            title TEXT,
            artist TEXT,
            albumartist TEXT,
            album TEXT,
            genre TEXT,
            year INTEGER,
            artistid INTEGER,
            albumid INTEGER,
            trackid INTEGER,
            path TEXT,
            size INTEGER,
            format TEXT,
            duration REAL
        )
        """)
    conn.execute("""
        CREATE TABLE trackstreaming (
            trackid INTEGER NOT NULL,
            streamingservice TEXT NOT NULL,
            streamingtrackid TEXT NOT NULL,
            streamingtrackurl TEXT
        )
        """)
    conn.execute(
        "INSERT INTO artist (path, name, countrycode, regioncode, city, languagecode) "
        "VALUES ('/data/Music/A/Artist One', 'Artist One', 'US', 'US-AL', 'Huntsville', 'en')"
    )
    conn.execute(
        "INSERT INTO track (id, path, albumid, artistid, title, artist, albumartist, album, genre, year, "
        "hasspotify, hasmedia, haslyricstxt, haslyricslrc) "
        "VALUES (1, '/data/Music/A/Artist One/Album [2000]/01 - Track 1.mp3', "
        "1, 1, 'Track 1', 'Artist One', 'Artist One', 'Album', 'Rock', '2000', TRUE, TRUE, FALSE, TRUE)"
    )
    conn.execute(
        "INSERT INTO album (path, name, year, explicitcover, hascover, genre, artistid) "
        "VALUES ('/data/Music/A/Artist One/Album [2000]', 'Album Metadata Name', 2001, 1, 1, 'Rock', 1)"
    )
    conn.execute(
        "INSERT INTO mediafile (id, trackid, path, size) "
        "VALUES (1, 1, '/data/Music/A/Artist One/Album [2000]/01 - Track 1.mp3', 1024)"
    )
    conn.execute(
        "INSERT INTO mediafile (id, trackid, path, size) "
        "VALUES (2, 2, '/data/Music/A/Artist One/Album [2000]/02 - Track 2.mp3', 2048)"
    )
    conn.execute(
        "INSERT INTO mediafile (id, trackid, path, size) "
        "VALUES (3, 1, '/data/Music/A/Artist One/Album [2000]/alternate.mp3', 512)"
    )
    conn.execute(
        "INSERT INTO trackstreaming "
        "(trackid, streamingservice, streamingtrackid, streamingtrackurl) "
        "VALUES (1, 'spotify', 'spotify-track-1', 'https://open.spotify.com/track/spotify-track-1')"
    )
    conn.execute(
        "INSERT INTO trackstreaming "
        "(trackid, streamingservice, streamingtrackid, streamingtrackurl) "
        "VALUES (2, 'apple-music', 'apple-track-2', 'https://music.apple.com/track/apple-track-2')"
    )
    conn.commit()
    conn.close()
    return db_file


@pytest.fixture()
async def app(db_file: Path) -> Application:
    config = MediatunesServiceConfig(
        mediascan_database_file_path=f"sqlite:///{db_file}",
        # serve the API at /api, matching mediatunes-config.yml
        server_config=ServerConfig(url_prefix="/api"),
    )
    application = create_app(config)
    await application.start()
    return application


async def test_api_config(app: Application):
    client = TestClient(app)
    resp = await client.get("/api/config")
    assert resp.status == 200
    data = await resp.json()
    assert "playbackMethodLocalEnabled" in data
    assert "webSearchPlaybackMethods" in data
    assert "presentYear" in data


async def test_api_tracks(app: Application):
    client = TestClient(app)
    resp = await client.get("/api/tracks")
    assert resp.status == 200
    data = await resp.json()
    assert len(data["files"]) == 1
    assert data["files"][0]["id"] == 1
    assert data["files"][0]["title"] == "Track 1"
    assert data["files"][0]["genre"] == "Rock"
    assert data["files"][0]["hasspotify"] is True
    assert data["files"][0]["hasmedia"] is True
    assert data["files"][0]["haslyricstxt"] is False
    assert data["files"][0]["haslyricslrc"] is True
    assert data["album"]["name"] == "Album Metadata Name"


async def test_api_tracks_filtered(app: Application):
    client = TestClient(app)
    resp = await client.get("/api/tracks?genre=Jazz")
    assert resp.status == 200
    data = await resp.json()
    assert len(data["files"]) == 0
    assert data["album"] is None


@pytest.mark.parametrize(
    "value, expected_count", [("true", 1), ("1", 1), ("false", 0), ("0", 0)]
)
@pytest.mark.parametrize(
    "flag", ["hasspotify", "hasmedia", "haslyricstxt", "haslyricslrc"]
)
async def test_api_tracks_boolean_flag(
    app: Application, flag: str, value: str, expected_count: int
):
    if flag == "haslyricstxt":
        expected_count = 1 - expected_count
    client = TestClient(app)
    response = await client.get(f"/api/tracks?{flag}={value}")
    assert response.status == 200
    data = await response.json()
    assert len(data["files"]) == expected_count
    if expected_count:
        assert data["files"][0][flag] is (flag != "haslyricstxt")
    else:
        assert data["album"] is None

    response = await client.get(f"/api/album?{flag}={value}")
    assert response.status == (200 if expected_count else 404)

    response = await client.get(f"/api/random-track?{flag}={value}")
    assert response.status == (200 if expected_count else 404)


@pytest.mark.parametrize("endpoint", ["tracks", "album", "random-track"])
@pytest.mark.parametrize(
    "flag", ["hasspotify", "hasmedia", "haslyricstxt", "haslyricslrc"]
)
@pytest.mark.parametrize("value", ["", "yes"])
async def test_api_invalid_track_flag(
    app: Application, endpoint: str, flag: str, value: str
):
    response = await TestClient(app).get(f"/api/{endpoint}?{flag}={value}")
    assert response.status == 400


@pytest.mark.parametrize("has_lyrics_lrc, expected_count", [("true", 1), ("false", 0)])
async def test_api_combined_track_flags(
    app: Application, has_lyrics_lrc: str, expected_count: int
):
    query = f"hasspotify=true&hasmedia=true&haslyricstxt=false&haslyricslrc={has_lyrics_lrc}&genre=Rock"
    client = TestClient(app)
    response = await client.get("/api/tracks?" + query)
    assert response.status == 200
    assert len((await response.json())["files"]) == expected_count
    response = await client.get("/api/random-track?" + query)
    assert response.status == (200 if expected_count else 404)


async def test_api_relations_use_ids_after_paths_change(db_file: Path):
    with sqlite3.connect(db_file) as conn:
        conn.execute("UPDATE artist SET path = '/renamed/Artist', city = 'New City'")
        conn.execute("UPDATE album SET path = '/renamed/Album'")
    application = create_app(
        MediatunesServiceConfig(
            mediascan_database_file_path=f"sqlite:///{db_file}",
            server_config=ServerConfig(url_prefix="/api"),
        )
    )
    await application.start()
    client = TestClient(application)
    response = await client.get("/api/tracks?explicitCover=true&city=New%20City")
    data = await response.json()
    assert response.status == 200
    assert len(data["files"]) == 1
    assert data["files"][0]["artist_path"] == "/renamed/Artist"
    assert data["files"][0]["album_path"] == "/renamed/Album"
    assert data["files"][0]["year"] == 2000
    assert data["album"]["year"] == 2001
    assert data["coverPath"] == "/renamed/Album/cover.jpg"
    assert data["album"]["path"] == "/renamed/Album"
    albums = await client.get("/api/albums?city=New%20City&genre=Rock")
    assert len((await albums.json())["albums"]) == 1


@pytest.mark.parametrize("relation_id", [None, 99])
async def test_api_retains_tracks_without_related_rows(
    db_file: Path, relation_id: int | None
):
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            "UPDATE track SET albumid = ?, artistid = ?", (relation_id, relation_id)
        )
    application = create_app(
        MediatunesServiceConfig(
            mediascan_database_file_path=f"sqlite:///{db_file}",
            server_config=ServerConfig(url_prefix="/api"),
        )
    )
    await application.start()
    client = TestClient(application)
    response = await client.get("/api/tracks")
    data = await response.json()
    assert response.status == 200
    assert len(data["files"]) == 1
    assert data["album"] is None
    assert data["files"][0]["countryCode"] == ""
    assert data["files"][0]["artist_path"] == ""
    filtered = await client.get("/api/tracks?explicitCover=false")
    assert (await filtered.json())["files"] == []


async def test_api_empty_track_table_keeps_album_metadata(db_file: Path):
    with sqlite3.connect(db_file) as conn:
        conn.execute("DELETE FROM track")
    application = create_app(
        MediatunesServiceConfig(
            mediascan_database_file_path=f"sqlite:///{db_file}",
            server_config=ServerConfig(url_prefix="/api"),
        )
    )
    await application.start()
    client = TestClient(application)
    tracks = await client.get("/api/tracks")
    assert (await tracks.json())["files"] == []
    albums = await client.get("/api/albums")
    data = await albums.json()
    assert len(data["albums"]) == 1
    assert data["albums"][0]["artist"] == "Artist One"


SINGLE_ALBUM_JSON: dict[str, object] = {
    "id": 1,
    "path": "/data/Music/A/Artist One/Album [2000]",
    "name": "Album Metadata Name",
    "year": 2001,
    "explicitCover": True,
}
OTHER_ALBUM_JSON: dict[str, object] = {
    "id": 2,
    "path": "/data/Music/A/Artist One/Other [2000]",
    "name": "Album Metadata Name",
    "year": 2001,
    "explicitCover": False,
}


@pytest.mark.parametrize(
    "query, expected_album",
    [
        ("", None),
        ("genre=Jazz", None),
        ("album=Album", SINGLE_ALBUM_JSON),
        ("title=Track%201", SINGLE_ALBUM_JSON),
        ("title=Other", OTHER_ALBUM_JSON),
        ("artist=Missing", None),
    ],
)
async def test_api_tracks_single_album(
    multi_album_app: Application, query: str, expected_album: dict[str, object] | None
):
    response = await TestClient(multi_album_app).get("/api/tracks?" + query)
    assert response.status == 200
    assert (await response.json())["album"] == expected_album


async def test_api_tracks_single_album_without_metadata(db_file: Path):
    with sqlite3.connect(db_file) as conn:
        conn.execute("UPDATE album SET id = 99")
    application = create_app(
        MediatunesServiceConfig(
            mediascan_database_file_path=f"sqlite:///{db_file}",
            server_config=ServerConfig(url_prefix="/api"),
        )
    )
    await application.start()
    response = await TestClient(application).get("/api/tracks")
    assert response.status == 200
    data = await response.json()
    assert len(data["files"]) == 1
    assert data["album"] is None


async def test_api_tracks_single_album_ignores_max_results(
    multi_album_app: Application,
):
    get_config(multi_album_app).max_results = 1
    response = await TestClient(multi_album_app).get("/api/tracks?genre=Jazz")
    assert response.status == 200
    data = await response.json()
    assert len(data["files"]) == 1
    assert data["album"] is None


@pytest.mark.parametrize("limit", [1, 2, 3, 4, 0, -1])
@pytest.mark.parametrize(
    "query, matching_count",
    [
        ("", 3),
        ("sort=year", 3),
        ("artist=Artist%20One", 2),
        ("album=Album", 2),
        ("genre=Jazz", 2),
        ("artist=Missing", 0),
    ],
)
async def test_api_tracks_max_results(
    multi_album_app: Application, limit: int, query: str, matching_count: int
):
    get_config(multi_album_app).max_results = limit
    response = await TestClient(multi_album_app).get("/api/tracks?" + query)
    assert response.status == 200
    files = (await response.json())["files"]
    expected_count = min(limit, matching_count) if limit > 0 else matching_count
    assert len(files) == expected_count


async def test_api_tracks_max_results_after_sorting(multi_album_app: Application):
    tracks = get_mediascan_db_tracks_album_artist_joined(multi_album_app)
    tracks["track_year"] = tracks["title"].map(
        {"Track 1": "1990", "Other Track": "2010", "Second Track": "2000"}
    )
    get_config(multi_album_app).max_results = 1
    response = await TestClient(multi_album_app).get("/api/tracks?sort=year")
    assert response.status == 200
    tracks = (await response.json())["files"]
    assert [track["title"] for track in tracks] == ["Other Track"]


@pytest.mark.parametrize(
    "query, expected_title",
    [("{flag}=true", "Track 1"), ("{flag}=false", "Other Track"), ("", "Other Track")],
)
@pytest.mark.parametrize(
    "flag", ["hasspotify", "hasmedia", "haslyricstxt", "haslyricslrc"]
)
async def test_api_tracks_boolean_flag_before_limit(
    multi_album_app: Application, flag: str, query: str, expected_title: str
):
    tracks = get_mediascan_db_tracks_album_artist_joined(multi_album_app)
    tracks[flag] = tracks["title"] == "Track 1"
    tracks["track_year"] = tracks["title"].map(
        {"Track 1": "1990", "Other Track": "2010", "Second Track": "2000"}
    )
    get_config(multi_album_app).max_results = 1
    response = await TestClient(multi_album_app).get(
        "/api/tracks?sort=year&" + query.format(flag=flag)
    )
    assert response.status == 200
    assert [track["title"] for track in (await response.json())["files"]] == [
        expected_title
    ]


async def test_api_albums(app: Application):
    client = TestClient(app)
    resp = await client.get("/api/albums")
    assert resp.status == 200
    data = await resp.json()
    assert len(data["albums"]) == 1
    assert data["albums"][0]["album"] == "Album Metadata Name"
    assert data["albums"][0]["year"] == 2001
    assert data["albums"][0]["artist"] == "Artist One"
    assert data["albums"][0]["coverPath"].endswith("/Artist One/Album [2000]/cover.jpg")
    assert data["albums"][0]["explicitCover"] is True


async def test_get_mediascan_db_mediafiles_returns_loaded_table(app: Application):
    mediafiles = get_mediascan_db_mediafiles(app)

    assert mediafiles.to_dict(orient="records") == [
        {
            "id": 1,
            "albumpath": None,
            "artistpath": None,
            "title": None,
            "artist": None,
            "albumartist": None,
            "album": None,
            "genre": None,
            "year": None,
            "artistid": None,
            "albumid": None,
            "trackid": 1,
            "path": "/data/Music/A/Artist One/Album [2000]/01 - Track 1.mp3",
            "size": 1024,
            "format": None,
            "duration": None,
        },
        {
            "id": 2,
            "albumpath": None,
            "artistpath": None,
            "title": None,
            "artist": None,
            "albumartist": None,
            "album": None,
            "genre": None,
            "year": None,
            "artistid": None,
            "albumid": None,
            "trackid": 2,
            "path": "/data/Music/A/Artist One/Album [2000]/02 - Track 2.mp3",
            "size": 2048,
            "format": None,
            "duration": None,
        },
        {
            "id": 3,
            "albumpath": None,
            "artistpath": None,
            "title": None,
            "artist": None,
            "albumartist": None,
            "album": None,
            "genre": None,
            "year": None,
            "artistid": None,
            "albumid": None,
            "trackid": 1,
            "path": "/data/Music/A/Artist One/Album [2000]/alternate.mp3",
            "size": 512,
            "format": None,
            "duration": None,
        },
    ]


@pytest.mark.parametrize("track_id, expected_ids", [(1, [1, 3]), (2, [2]), (99, [])])
async def test_get_mediafiles_filters_without_changing_loaded_table(
    app: Application, track_id: int, expected_ids: list[int]
):
    result = get_mediafiles(app, track_id)

    assert [mediafile.id for mediafile in result] == expected_ids
    assert get_mediascan_db_mediafiles(app)["id"].tolist() == [1, 2, 3]
    assert all(isinstance(mediafile, MediaFileData) for mediafile in result)


@pytest.mark.parametrize(
    "track_id, expected_services",
    [(1, ["spotify"]), (2, ["apple-music"]), (99, [])],
)
async def test_get_trackstreaming_filters_without_changing_loaded_table(
    app: Application, track_id: int, expected_services: list[str]
):
    result = get_trackstreaming(app, track_id)

    assert [
        streaming_data.streaming_service for streaming_data in result
    ] == expected_services
    assert [streaming_data.streaming_track_url for streaming_data in result] == [
        (
            "https://open.spotify.com/track/spotify-track-1"
            if service == "spotify"
            else "https://music.apple.com/track/apple-track-2"
        )
        for service in expected_services
    ]
    assert get_mediascan_db_trackstreaming(app)["trackid"].tolist() == [1, 2]
    assert all(
        isinstance(streaming_data, TrackStreamingData) for streaming_data in result
    )


@pytest.mark.parametrize("endpoint", ["mediafiles", "trackstreaming"])
async def test_api_track_resources_returns_empty_for_unknown_track(
    app: Application, endpoint: str
):
    response = await TestClient(app).get(f"/api/{endpoint}?trackid=99")

    assert response.status == 200
    assert await response.json() == {endpoint: []}


async def test_api_mediafiles_filters_by_track_id_only(app: Application):
    response = await TestClient(app).get("/api/mediafiles?trackid=1")

    assert response.status == 200
    mediafiles = (await response.json())["mediafiles"]
    assert sorted(mediafiles, key=lambda mediafile: mediafile["id"]) == [
        {
            "id": 1,
            "album_path": None,
            "artist_path": None,
            "title": None,
            "artist": None,
            "albumartist": None,
            "album": None,
            "genre": None,
            "year": None,
            "artistid": None,
            "albumid": None,
            "trackid": 1,
            "path": "/data/Music/A/Artist One/Album [2000]/01 - Track 1.mp3",
            "size": 1024,
            "format": None,
            "duration": None,
        },
        {
            "id": 3,
            "album_path": None,
            "artist_path": None,
            "title": None,
            "artist": None,
            "albumartist": None,
            "album": None,
            "genre": None,
            "year": None,
            "artistid": None,
            "albumid": None,
            "trackid": 1,
            "path": "/data/Music/A/Artist One/Album [2000]/alternate.mp3",
            "size": 512,
            "format": None,
            "duration": None,
        },
    ]


@pytest.mark.parametrize("query", ["", "?trackid=nope"])
async def test_api_mediafiles_requires_integer_track_id(app: Application, query: str):
    response = await TestClient(app).get("/api/mediafiles" + query)

    assert response.status == 400


async def test_api_trackstreaming_filters_by_track_id_only(app: Application):
    assert get_mediascan_db_trackstreaming(app)["trackid"].tolist() == [1, 2]

    response = await TestClient(app).get("/api/trackstreaming?trackid=1")

    assert response.status == 200
    assert (await response.json())["trackstreaming"] == [
        {
            "track_id": 1,
            "streaming_service": "spotify",
            "streaming_track_id": "spotify-track-1",
            "streaming_track_url": "https://open.spotify.com/track/spotify-track-1",
        }
    ]


@pytest.mark.parametrize("query", ["", "?trackid=nope"])
async def test_api_trackstreaming_requires_integer_track_id(
    app: Application, query: str
):
    response = await TestClient(app).get("/api/trackstreaming" + query)

    assert response.status == 400


@pytest.mark.parametrize(
    "query, count",
    [
        ("explicitCover=true", 1),
        ("explicitCover=TRUE", 1),
        ("explicitCover=1", 1),
        ("explicitCover=false", 0),
        ("explicitCover=FALSE", 0),
        ("explicitCover=0", 0),
        ("hascover=true", 1),
        ("hascover=TRUE", 1),
        ("hascover=1", 1),
        ("hascover=false", 0),
        ("hascover=FALSE", 0),
        ("hascover=0", 0),
        ("hascover=true&explicitCover=true&genre=Rock", 1),
        ("hascover=true&explicitCover=false", 0),
        ("album[]=album%20metadata%20name&year[]=2001", 1),
        ("album=Album", 1),
        ("album=metadata", 1),
        ("album=Missing", 0),
        ("year=2000", 0),
        ("minYear=2001&maxYear=2001", 1),
        ("minYear=2002", 0),
        ("maxYear=2000", 0),
        ("artist=Artist%20One&albumartist=Artist%20One&genre=Rock&title=Track%201", 1),
        ("countryCode=US&regionCode=US-AL&city=Huntsville&languageCode=en", 1),
        ("genre=Rock", 1),
        ("genre=Jazz", 0),
        ("artist=Nobody", 0),
        ("artist=one&artist=nobody", 1),
        ("countryCode=CA", 0),
        ("artist=Nobody&genre=Rock&minYear=2000", 0),
        ("explicitCover=true&genre=Rock&year=2001", 1),
        ("explicitCover=false&genre=Rock", 0),
    ],
)
async def test_api_albums_filtered(app: Application, query: str, count: int):
    resp = await TestClient(app).get("/api/albums?" + query)
    assert resp.status == 200
    assert len((await resp.json())["albums"]) == count


async def test_api_albums_filter_by_album_genre_not_track_genre(app: Application):
    get_mediascan_db_albums(app)["genre"] = "Jazz"

    client = TestClient(app)
    jazz_response = await client.get("/api/albums?genre=Jazz")
    rock_response = await client.get("/api/albums?genre=Rock")

    assert len((await jazz_response.json())["albums"]) == 1
    assert (await rock_response.json())["albums"] == []


@pytest.mark.parametrize("value", ["yes", "2", "", "not-a-bool"])
async def test_api_albums_invalid_explicit_cover(app: Application, value: str):
    resp = await TestClient(app).get("/api/albums?explicitCover=" + value)
    assert resp.status == 400


async def test_api_albums_bare_explicit_cover(app: Application):
    resp = await TestClient(app).get("/api/albums?explicitCover")
    assert resp.status == 400


@pytest.mark.parametrize("value", ["yes", "2", "", "not-a-bool"])
async def test_api_albums_invalid_hascover(app: Application, value: str):
    resp = await TestClient(app).get("/api/albums?hascover=" + value)
    assert resp.status == 400


async def test_api_albums_bare_hascover(app: Application):
    resp = await TestClient(app).get("/api/albums?hascover")
    assert resp.status == 400


async def test_api_albums_null_hascover(app: Application):
    get_mediascan_db_albums(app)["hascover"] = None
    client = TestClient(app)
    assert len((await (await client.get("/api/albums")).json())["albums"]) == 1
    for value in ("true", "false"):
        response = await client.get("/api/albums?hascover=" + value)
        assert response.status == 200
        assert (await response.json())["albums"] == []


async def test_api_albums_without_hascover_column(db_file: Path):
    with sqlite3.connect(db_file) as conn:
        conn.execute("ALTER TABLE album DROP COLUMN hascover")
    application = create_app(
        MediatunesServiceConfig(
            mediascan_database_file_path=f"sqlite:///{db_file}",
            server_config=ServerConfig(url_prefix="/api"),
        )
    )
    await application.start()
    response = await TestClient(application).get("/api/albums")
    assert response.status == 200
    assert len((await response.json())["albums"]) == 1


@pytest.mark.parametrize(
    "query",
    [
        "",
        "?artist=Artist%20One&album=Album&year=2000",
        "?albumartist[]=Artist%20One&album[]=album&minYear=1999&maxYear=2000",
        "?countryCode=US&genre=Rock",
    ],
)
async def test_api_album(app: Application, query: str):
    resp = await TestClient(app).get("/api/album" + query)
    assert resp.status == 200
    assert await resp.json() == {
        "album": {
            "id": 1,
            "path": "/data/Music/A/Artist One/Album [2000]",
            "name": "Album Metadata Name",
            "year": 2001,
            "explicitCover": True,
        }
    }


@pytest.mark.parametrize(
    "query",
    ["?album=Missing", "?artist=Nobody", "?year=2001", "?genre=Jazz", "?minYear=2002"],
)
async def test_api_album_not_found(app: Application, query: str):
    resp = await TestClient(app).get("/api/album" + query)
    assert resp.status == 404


async def test_api_album_matches_id_not_name(db_file: Path):
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            "INSERT INTO artist (path, name, countrycode, regioncode, city, languagecode) "
            "VALUES ('/data/Music/B/Artist Two', 'Artist Two', 'US', 'US-AL', 'Huntsville', 'en')"
        )
        conn.execute(
            "INSERT INTO track (path, albumid, artistid, title, artist, albumartist, album, genre, year) "
            "VALUES ('/data/Music/B/Artist Two/Album [2000]/01.mp3', "
            "2, 2, "
            "'Other Track', 'Artist Two', 'Artist Two', 'Album', 'Rock', '2000')"
        )
        conn.execute(
            "INSERT INTO album (path, name, year, explicitcover, artistid) "
            "VALUES ('/data/Music/B/Artist Two/Album [2000]', 'Album Metadata Name', 2000, 0, 2)"
        )
    application = create_app(
        MediatunesServiceConfig(
            mediascan_database_file_path=f"sqlite:///{db_file}",
            server_config=ServerConfig(url_prefix="/api"),
        )
    )
    await application.start()
    resp = await TestClient(application).get(
        "/api/album?artist=Artist%20Two&album=Album"
    )
    assert resp.status == 200
    assert await resp.json() == {
        "album": {
            "id": 2,
            "path": "/data/Music/B/Artist Two/Album [2000]",
            "name": "Album Metadata Name",
            "year": 2000,
            "explicitCover": False,
        }
    }


@pytest.mark.parametrize("metadata", ["empty", "unmatched"])
async def test_api_album_without_metadata(db_file: Path, metadata: str):
    with sqlite3.connect(db_file) as conn:
        if metadata == "empty":
            conn.execute("DELETE FROM album")
        else:
            conn.execute("UPDATE album SET id = 99")
    application = create_app(
        MediatunesServiceConfig(
            mediascan_database_file_path=f"sqlite:///{db_file}",
            server_config=ServerConfig(url_prefix="/api"),
        )
    )
    await application.start()
    client = TestClient(application)
    assert (await client.get("/api/album?album=Album")).status == 404
    albums_response = await client.get("/api/albums")
    assert albums_response.status == 200
    albums = (await albums_response.json())["albums"]
    assert len(albums) == (1 if metadata == "unmatched" else 0)
    assert (await client.get("/api/artist?artist=Artist%20One")).status == 200


@pytest.fixture()
async def multi_album_app(db_file: Path) -> Application:
    with sqlite3.connect(db_file) as conn:
        # Duplicate names/years must not collapse distinct album paths.
        conn.execute(
            "INSERT INTO album (path, name, year, explicitcover, hascover, artistid) "
            "VALUES ('/data/Music/A/Artist One/Other [2000]', 'Album Metadata Name', 2001, 0, 0, 1)"
        )
        conn.execute(
            "INSERT INTO track (path, albumid, artistid, title, artist, albumartist, album, genre, year) "
            "VALUES ('/data/Music/A/Artist One/Other [2000]/01.mp3', "
            "2, 1, "
            "'Other Track', 'Artist One', '', 'Other', 'Jazz', '2000')"
        )
        conn.execute(
            "INSERT INTO track (path, albumid, artistid, title, artist, albumartist, album, genre, year) "
            "VALUES ('/data/Music/A/Artist One/Album [2000]/02.mp3', "
            "1, 1, "
            "'Second Track', 'Guest Artist', 'Artist One', 'Album', 'Jazz', '2000')"
        )
        conn.execute(
            "INSERT INTO album (path, name, year, explicitcover, hascover, artistid) "
            "VALUES ('/data/Music/A/Artist One/Standalone [1990]', 'Standalone', 1990, 0, 1, NULL)"
        )
    application = create_app(
        MediatunesServiceConfig(
            mediascan_database_file_path=f"sqlite:///{db_file}",
            server_config=ServerConfig(url_prefix="/api"),
        )
    )
    await application.start()
    return application


async def test_api_albums_distinct_paths_and_no_tracks(multi_album_app: Application):
    client = TestClient(multi_album_app)
    resp = await client.get("/api/albums?sort=year")
    assert resp.status == 200
    albums = (await resp.json())["albums"]
    assert [album["year"] for album in albums] == [2001, 2001, 1990]
    assert len({album["coverPath"] for album in albums}) == 3
    assert [album["explicitCover"] for album in albums] == [True, False, False]
    assert albums[0]["artist"] == albums[1]["artist"] == "Artist One"
    assert albums[2]["artist"] == ""
    resp = await client.get("/api/albums?explicitCover=false")
    assert resp.status == 200
    assert len((await resp.json())["albums"]) == 2
    resp = await client.get("/api/albums?artist=Guest%20Artist&genre=Rock")
    assert resp.status == 200
    assert (await resp.json())["albums"] == []


@pytest.mark.parametrize(
    "endpoint,key,identity",
    [
        ("albums", "albums", "coverPath"),
        ("tracks", "files", "id"),
        ("artists?sort=random", "artists", "name"),
    ],
)
async def test_api_seeded_pagination(
    multi_album_app: Application, endpoint: str, key: str, identity: str
):
    config = get_config(multi_album_app)
    config.max_results = 1
    config.max_results_album_covers = 1
    client = TestClient(multi_album_app)
    separator = "&" if "?" in endpoint else "?"
    response = await client.get(f"/api/{endpoint}")
    first = cast(dict[str, Any], await response.json())
    assert response.status == 200
    seed = first["pagination"]["seed"]
    assert seed and first["pagination"]["hasMore"]
    first_again_response = await client.get(f"/api/{endpoint}{separator}seed={seed}")
    first_again = cast(dict[str, Any], await first_again_response.json())
    assert first_again[key] == first[key]
    seen: list[Any] = []
    page = first
    offset = 0
    expected_total = 2 if key == "artists" else 3
    while True:
        assert page["pagination"]["seed"] == seed
        assert page["pagination"]["offset"] == offset
        assert page["pagination"]["total"] == expected_total
        seen.extend(item[identity] for item in page[key])
        if not page["pagination"]["hasMore"]:
            break
        offset += 1
        page_response = await client.get(
            f"/api/{endpoint}{separator}seed={seed}&offset={offset}"
        )
        page = cast(dict[str, Any], await page_response.json())
    assert len(seen) == len(set(seen))
    assert len(seen) == expected_total


@pytest.mark.parametrize(
    "endpoint,key,query,total",
    [
        ("albums", "albums", "explicitCover=false", 2),
        ("tracks", "files", "genre=Jazz", 2),
        ("artists", "artists", "sort=name", 2),
        ("tracks", "files", "artist=Missing", 0),
    ],
)
async def test_api_total_counts_filtered_results_before_offset(
    multi_album_app: Application, endpoint: str, key: str, query: str, total: int
):
    get_config(multi_album_app).max_results = 1
    get_config(multi_album_app).max_results_album_covers = 1
    response = await TestClient(multi_album_app).get(
        f"/api/{endpoint}?{query}&seed=example&offset=100"
    )
    data = await response.json()
    assert response.status == 200
    assert data[key] == []
    assert data["pagination"]["total"] == total
    assert data["pagination"]["hasMore"] is False


@pytest.mark.parametrize(
    "endpoint", ["albums", "tracks", "artists", "artist-geo/cities"]
)
@pytest.mark.parametrize("offset", ["-1", "abc", "9223372036854775808"])
async def test_api_rejects_invalid_pagination_offsets(
    app: Application, endpoint: str, offset: str
):
    response = await TestClient(app).get(f"/api/{endpoint}?offset={offset}")
    assert response.status == 400


async def test_api_geo_pagination_and_unlimited_results(db_file: Path):
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            "INSERT INTO artist (path, name, countrycode, regioncode, city, languagecode) "
            "VALUES ('/other', 'Other', 'US', 'US-AL', 'Mobile', 'en')"
        )
    application = create_app(
        MediatunesServiceConfig(
            mediascan_database_file_path=f"sqlite:///{db_file}",
            server_config=ServerConfig(url_prefix="/api"),
        )
    )
    await application.start()
    client = TestClient(application)
    get_config(application).max_results = 1
    first = await (await client.get("/api/artist-geo/cities")).json()
    assert first["pagination"]["hasMore"] is True
    assert first["pagination"]["total"] == 2
    seed = first["pagination"]["seed"]
    second = await (
        await client.get(f"/api/artist-geo/cities?seed={seed}&offset=1")
    ).json()
    assert second["pagination"]["seed"] == seed
    assert second["pagination"]["total"] == 2
    assert second["pagination"]["hasMore"] is False
    assert first["items"][0]["criteria"] != second["items"][0]["criteria"]
    get_config(application).max_results = 0
    unlimited = await (
        await client.get(f"/api/artist-geo/cities?seed={seed}&offset=1")
    ).json()
    assert len(unlimited["items"]) == 1
    assert unlimited["pagination"]["total"] == 2
    assert unlimited["pagination"]["hasMore"] is False


async def test_api_albums_hascover_filter_before_limit(multi_album_app: Application):
    get_config(multi_album_app).max_results_album_covers = 1
    client = TestClient(multi_album_app)
    response = await client.get("/api/albums?hascover=false&sort=year")
    assert response.status == 200
    albums = (await response.json())["albums"]
    assert len(albums) == 1
    assert "/Other [2000]/" in albums[0]["coverPath"]

    get_config(multi_album_app).max_results_album_covers = 0
    response = await client.get("/api/albums?hascover=true&explicitCover=false")
    assert [album["album"] for album in (await response.json())["albums"]] == [
        "Standalone"
    ]


@pytest.mark.parametrize("sort", ["artist", "album", "year", "random"])
async def test_api_albums_limit_and_sort(multi_album_app: Application, sort: str):
    config = get_config(multi_album_app)
    config.max_results_album_covers = 1
    resp = await TestClient(multi_album_app).get("/api/albums?sort=" + sort)
    assert resp.status == 200
    assert len((await resp.json())["albums"]) == 1


@pytest.mark.parametrize(
    "sort, field", [("artist", "artist"), ("album", "album"), ("year", "year")]
)
async def test_api_albums_sort_order(
    multi_album_app: Application, sort: str, field: str
):
    resp = await TestClient(multi_album_app).get("/api/albums?sort=" + sort)
    assert resp.status == 200
    values = [album[field] for album in (await resp.json())["albums"]]
    assert values == sorted(values, reverse=sort == "year")


async def test_api_albums_cover_root(app: Application):
    config = get_config(app)
    config.playback_methods.local.media_path = "/data/Music/"
    config.album_covers_path = "/covers/"
    resp = await TestClient(app).get("/api/albums")
    assert resp.status == 200
    assert (await resp.json())["albums"][0][
        "coverPath"
    ] == "/covers/A/Artist One/Album [2000]/cover.jpg"


@pytest.mark.parametrize(
    "value, status", [("true", 200), ("false", 404), ("0", 404), ("1", 200)]
)
async def test_api_album_explicit_cover(app: Application, value: str, status: int):
    resp = await TestClient(app).get("/api/album?explicitCover=" + value)
    assert resp.status == status


async def test_api_artists(app: Application):
    client = TestClient(app)
    resp = await client.get("/api/artists")
    assert resp.status == 200
    data = await resp.json()
    assert data["artists"] == [{"name": "Artist One", "count": 1}]


@pytest.mark.parametrize("limit, expected_count", [(1, 1), (0, 2), (-1, 2)])
async def test_api_artist_lists_respect_max_results(
    db_file: Path, limit: int, expected_count: int
):
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            "INSERT INTO artist (path, name, countrycode, regioncode, city, languagecode) "
            "VALUES ('/data/Music/B/Artist Two', 'Artist Two', 'CA', '', '', 'en')"
        )
        conn.execute(
            "INSERT INTO track (id, path, albumid, artistid, title, artist, albumartist, album, genre, year) "
            "VALUES (2, '/data/Music/B/Artist Two/Track.mp3', 1, 2, 'Track Two', "
            "'Artist Two', 'Artist Two', 'Album Two', 'Rock', '2000')"
        )
    application = create_app(
        MediatunesServiceConfig(
            mediascan_database_file_path=f"sqlite:///{db_file}",
            server_config=ServerConfig(url_prefix="/api"),
        )
    )
    await application.start()
    get_config(application).max_results = limit
    client = TestClient(application)

    artists_response = await client.get("/api/artists")
    assert artists_response.status == 200
    assert len((await artists_response.json())["artists"]) == expected_count

    wordcloud_response = await client.get("/api/wordcloud/artists")
    assert wordcloud_response.status == 200
    assert len((await wordcloud_response.json())["words"]) == expected_count

    geo_response = await client.get("/api/artist-geo/countries")
    assert geo_response.status == 200
    assert len((await geo_response.json())["items"]) == expected_count


async def test_api_artist(app: Application):
    client = TestClient(app)
    resp = await client.get("/api/artist?artist=Artist%20One")
    assert resp.status == 200
    data = await resp.json()
    assert data["artist"]["name"] == "Artist One"
    assert data["artist"]["countryCode"] == "US"


async def test_api_artist_not_found(app: Application):
    client = TestClient(app)
    resp = await client.get("/api/artist?artist=Nobody")
    assert resp.status == 404


async def test_api_genres(app: Application):
    client = TestClient(app)
    resp = await client.get("/api/genres")
    assert resp.status == 200
    data = await resp.json()
    assert data["genres"] == [{"genre": "Rock", "count": 1}]


async def test_api_artist_geo(app: Application):
    client = TestClient(app)
    resp = await client.get("/api/artist-geo/countries")
    assert resp.status == 200
    data = await resp.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["name"] == "Country"
    assert data["items"][0]["value"] == "United States"
    assert data["items"][0]["criteria"] == {"countryCode": "US"}
    assert data["items"][0]["count"] == 1

    resp = await client.get("/api/artist-geo/regions")
    assert resp.status == 200
    data = await resp.json()
    assert data["items"][0]["value"] == "Alabama"
    assert data["items"][0]["criteria"] == {"regionCode": "US-AL"}

    resp = await client.get("/api/artist-geo/cities")
    assert resp.status == 200
    data = await resp.json()
    assert data["items"][0]["value"] == "Huntsville (Alabama, United States)"
    assert data["items"][0]["criteria"]["city"] == "Huntsville"

    resp = await client.get("/api/artist-geo/bogus")
    assert resp.status == 404


async def test_language_map_and_artist_geo(db_file: Path):
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            "INSERT INTO artist (path, name, countrycode, regioncode, city, languagecode) "
            "VALUES ('/data/Music/Spanish', 'Spanish Artist', 'ES', '', '', 'es')"
        )
        conn.executemany(
            "INSERT INTO artist (path, name, countrycode, regioncode, city, languagecode) "
            "VALUES (?, ?, 'FR', '', '', 'fr')",
            [
                ("/data/Music/French One", "French Artist One"),
                ("/data/Music/French Two", "French Artist Two"),
            ],
        )

    config = MediatunesServiceConfig(
        mediascan_database_file_path=f"sqlite:///{db_file}",
        server_config=ServerConfig(url_prefix="/api", static_url_path="/static"),
    )
    application = create_app(config)
    await application.start()
    client = TestClient(application)

    resp = await client.get("/static/json_data/language_code_name_map.json")
    assert resp.status == 200
    assert resp.get_first_header(b"content-type") == b"application/json"
    languages = await resp.json()
    assert len(languages) == 183
    assert all(
        len(code) == 2
        and set(names) == {"name", "nameEn"}
        and all(isinstance(value, str) and value for value in names.values())
        for code, names in languages.items()
    )
    assert languages["en"] == {"name": "English", "nameEn": "English"}
    assert languages["es"] == {"name": "Español", "nameEn": "Spanish"}
    assert languages["ja"] == {"name": "日本語", "nameEn": "Japanese"}
    assert languages["gn"] == {"name": "Avañe'ẽ", "nameEn": "Guarani"}

    resp = await client.get("/api/artist-geo/languages")
    assert resp.status == 200
    items = (await resp.json())["items"]
    assert items[0] == {
        "name": "Language",
        "value": {"name": "Français", "nameEn": "French"},
        "criteria": {"languageCode": "fr"},
        "count": 2,
    }
    assert {item["criteria"]["languageCode"]: item for item in items} == {
        "en": {
            "name": "Language",
            "value": {"name": "English", "nameEn": "English"},
            "criteria": {"languageCode": "en"},
            "count": 1,
        },
        "es": {
            "name": "Language",
            "value": {"name": "Español", "nameEn": "Spanish"},
            "criteria": {"languageCode": "es"},
            "count": 1,
        },
        "fr": {
            "name": "Language",
            "value": {"name": "Français", "nameEn": "French"},
            "criteria": {"languageCode": "fr"},
            "count": 2,
        },
    }


async def test_api_wordcloud(app: Application):
    client = TestClient(app)
    resp = await client.get("/api/wordcloud/genres")
    assert resp.status == 200
    assert (await resp.json())["words"] == [{"text": "Rock"}]

    resp = await client.get("/api/wordcloud/artists")
    assert resp.status == 200
    assert (await resp.json())["words"] == [{"text": "Artist One"}]


async def test_api_random_track(app: Application):
    client = TestClient(app)
    resp = await client.get("/api/random-track")
    assert resp.status == 200
    data = await resp.json()
    assert data["title"] == "Track 1"
    assert data["artist"] == "Artist One"
    assert data["albumartist"] == "Artist One"
    assert "coverPath" in data

    resp = await client.get("/api/random-track?genre=Jazz")
    assert resp.status == 404


@pytest.mark.parametrize(
    ("query", "expected_titles"),
    [
        ("explicitCover=true", {"Track 1", "Second Track"}),
        ("explicitCover=false", {"Other Track"}),
        ("explicitCover=TRUE&genre=Jazz", {"Second Track"}),
        ("explicitCover=0&genre=Jazz", {"Other Track"}),
        ("explicitCover=false&genre=Rock", set[str]()),
        ("explicitCover=true&artist=Missing", set[str]()),
    ],
)
async def test_api_track_selection_explicit_cover(
    multi_album_app: Application,
    monkeypatch: pytest.MonkeyPatch,
    query: str,
    expected_titles: set[str],
):
    def choose_first(
        tracks: list[TrackDataWithAlbumAndArtistData],
    ) -> TrackDataWithAlbumAndArtistData:
        return tracks[0]

    monkeypatch.setattr("app.api.routes.random.choice", choose_first)
    client = TestClient(multi_album_app)
    response = await client.get("/api/tracks?" + query)
    assert response.status == 200
    assert {
        file["title"] for file in (await response.json())["files"]
    } == expected_titles

    response = await client.get("/api/random-track?" + query)
    assert response.status == (200 if expected_titles else 404)
    if expected_titles:
        assert (await response.json())["title"] in expected_titles


@pytest.mark.parametrize("explicit_cover", ["true", "false"])
@pytest.mark.parametrize("metadata", ["empty", "unmatched"])
async def test_api_random_track_explicit_cover_without_metadata(
    db_file: Path, explicit_cover: str, metadata: str
):
    with sqlite3.connect(db_file) as conn:
        if metadata == "empty":
            conn.execute("DELETE FROM album")
        else:
            conn.execute("UPDATE album SET id = 99")
    application = create_app(
        MediatunesServiceConfig(
            mediascan_database_file_path=f"sqlite:///{db_file}",
            server_config=ServerConfig(url_prefix="/api"),
        )
    )
    await application.start()
    client = TestClient(application)
    assert (
        await client.get("/api/random-track?explicitCover=" + explicit_cover)
    ).status == 404
    assert (await client.get("/api/random-track")).status == 200
