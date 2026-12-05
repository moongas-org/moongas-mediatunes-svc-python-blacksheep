<img src="https://raw.githubusercontent.com/moongas-org/moongas-mediatunes-web-vue/refs/heads/main/client/public/moongas.svg" width="128" height="128">

## Moongas mediatunes API Service (Python+BlackSheep implementation)

> 🚧 **Status: Work in Progress (WIP)**  
> This project is currently under active development. Features, APIs, and documentation are subject to change.

---

## Overview

**Python+BlackSheep API service for Moongas hybrid media collections—backend for the Moongas `mediatunes` web application**

### A component of the `moongas` ecosystem of media library tools

- [moongas-collection-demo](https://github.com/moongas-org/moongas-collection-demo) [![CI](https://github.com/moongas-org/moongas-collection-demo/actions/workflows/ci.yml/badge.svg)](https://github.com/moongas-org/moongas-collection-demo/actions/workflows/ci.yml) - Example Moongas media collection (metadata only)
- [moongas-mediatunes-web-vue](https://github.com/moongas-org/moongas-mediatunes-web-vue) [![CI](https://github.com/moongas-org/moongas-mediatunes-web-vue/actions/workflows/ci.yml/badge.svg)](https://github.com/moongas-org/moongas-mediatunes-web-vue/actions/workflows/ci.yml) - A Deno-tooled TypeScript/Vue SPA for Moongas hybrid media collections, pairing with the separate moongas-mediatunes-svc-python-blacksheep backend to seemlessly blend offline and streaming playback
- [moongas-mediatunes-svc-python-blacksheep](https://github.com/moongas-org/moongas-mediatunes-svc-python-blacksheep) [![CI](https://github.com/moongas-org/moongas-mediatunes-svc-python-blacksheep/actions/workflows/ci.yml/badge.svg)](https://github.com/moongas-org/moongas-mediatunes-svc-python-blacksheep/actions/workflows/ci.yml) - Python+BlackSheep implementation of API service for Moongas hybrid media collections—backend for Moongas mediatunes web application (moongas-mediatunes-web-vue)
- [moongas-mediatunes-svc-java-javalin](https://github.com/moongas-org/moongas-mediatunes-svc-java-javalin) [![CI](https://github.com/moongas-org/moongas-mediatunes-svc-python-blacksheep/actions/workflows/ci.yml/badge.svg)](https://github.com/moongas-org/moongas-mediatunes-svc-java-javalin/actions/workflows/ci.yml) - Java+Javalin implementation of API service for Moongas hybrid media collections—backend for Moongas mediatunes web application (moongas-mediatunes-web-vue)
- [moongas-mediascan-go](https://github.com/moongas-org/moongas-mediascan-go) [![CI](https://github.com/moongas-org/moongas-mediascan-go/actions/workflows/ci.yml/badge.svg)](https://github.com/moongas-org/moongas-mediascan-go/actions/workflows/ci.yml) - Golang module to scan media collections and Moongas Yaml metatadata, outputs Moongas database
- [moongas-mediascan-python](https://github.com/moongas-org/moongas-mediascan-python) [![CI](https://github.com/moongas-org/moongas-mediascan-python/actions/workflows/ci.yml/badge.svg)](https://github.com/moongas-org/moongas-mediascan-python/actions/workflows/ci.yml) - Python library with data classes for loading Moongas mediascan databases and Yaml metadata files
- [moongas-mediascripts-python](https://github.com/moongas-org/moongas-mediascripts-python) [![CI](https://github.com/moongas-org/moongas-mediascripts-python/actions/workflows/ci.yml/badge.svg)](https://github.com/moongas-org/moongas-mediascripts-python/actions/workflows/ci.yml) - Python scripts for working with Moongas media collections.
- [moongas-mediatest-python-pytest](https://github.com/moongas-org/moongas-mediatest-python-pytest) [![CI](https://github.com/moongas-org/moongas-mediatest-python-pytest/actions/workflows/ci.yml/badge.svg)](https://github.com/moongas-org/moongas-mediatest-python-pytest/actions/workflows/ci.yml) - Python tool for enforcing media collection rules (implemented with `pytest`)

```mermaid
graph TD;
    A[Start] --- B(Choose Frontend and Backend);
    B --- C{Choose Backend};
    C ---|Python| D[mediatunes-svc-python-blacksheep];
    C ---|Java| E[mediatunes-svc-java-javalin];
    B --- F{Choose Frontend};
    F ---|Deno+Vue| G[mediatunes-web-vue];
    F ---|TBD| H[tbd];
    D ---|has dependency| I[mediascan-python];
    I ---|loads| J[mediascan.db];
    J ---|generates| K[mediascan-go];
    E ---|loads| J[mediascan.db];
    J ---|validates| L[mediatest-python-pytest];
    J ---|reads readonly| M[mediascripts-python];
```

## Running

```sh
python run.py mediatunes-config.yml
```

## (API) Live Demos
- [Live Demo (hosted on moongas-org.com)](https://moongas-org.com/mediatunes/api)
- [Live Demo (hosted on moongas.org)](https://moongas.org/mediatunes/api)

### (API) albums - filtered by year range

[moongas-org.com/mediatunes/api/albums?minYear=1990&maxYear=2004](https://moongas-org.com/mediatunes/api/albums?minYear=1990&maxYear=2004)

## Screenshots

[Screenshots](./doc/screenshots/README.md)

## Web frontend

The web UI single-page application (Vue 3 + TypeScript, built with Vite) has moved to a separate repo. It consumes this backend's JSON API (`app/api/` — `/api/config`, `/api/albums`, `/api/album`, `/api/tracks`, `/api/artists`, `/api/artist`, `/api/genres`, `/api/artist-geo/<kind>`, `/api/wordcloud/*`, `/api/random-track`) and the media files via `/getfile/*`.

The bundled JSON maps are served under `serverConfig.staticUrlPath` when it is set.
With `/static` as the prefix, `GET /static/json_data/language_code_name_map.json`
returns language codes mapped to objects with a native `name` and an English `nameEn`,
for example `"ja": {"name": "日本語", "nameEn": "Japanese"}`. This replaces
the previous string-valued map. The `/api/artist-geo/languages` endpoint also
returns this object in each item's `value` instead of an English string; the
other artist-geo endpoints retain string values. Native names are based on the
[iso-639-1 dataset](https://github.com/meikidd/iso-639-1); its license is included
in `app/static/json_data/iso-639-1-LICENSE.txt`.

### Media streaming and seeking

`GET /getfile/<path>` advertises `Accept-Ranges: bytes` and supports single
HTTP byte ranges, including open-ended (`bytes=100000-`) and suffix
(`bytes=-1000`) ranges. For example, `Range: bytes=100000-100999` returns
HTTP 206 with `Content-Range: bytes 100000-100999/TOTAL_FILE_SIZE`,
`Content-Length: 1000`, and only those bytes. Ranges extending past the end
are clipped to the file size; unsatisfiable ranges return HTTP 416 with
`Content-Range: bytes */TOTAL_FILE_SIZE`.

Requests without a range return the complete file with HTTP 200 and its
`Content-Length`. Malformed ranges, unsupported range units, and multipart
ranges are ignored and return the complete file. Requests with `If-Range`
also return the complete file because this route does not emit validators.
`HEAD` returns full-file headers without a body and ignores `Range`.
Media path checks and the JPG-to-WebP cover fallback apply as before.

### Album metadata

`GET /api/album?artist=Artist%20One&album=Album&year=2000` returns metadata
from the scanner's `album` table:

```json
{"album": {"id": 1, "path": "/data/Music/A/Artist One/Album [2000]", "name": "Album", "year": 2000, "explicitCover": false}}
```

Like `/api/artist`, this returns the first match, or HTTP 404 if none is found.
It accepts the existing track filters (including `artist`, `albumartist`, `album`,
`year`, and geographic filters), then matches `track.albumid` to `album.id`.
The returned name, year, and explicit-cover flag come from album metadata, which
can differ from track tags.

`GET /api/albums` lists albums from the `album` table, preserving the
`artist`, `album`, `year`, and `coverPath` response fields. The album name and
year (including `album`, `year`, `minYear`, and `maxYear` filters) now use album
metadata rather than track tags. The associated artist supplies the artist and
geographic filters; track-only filters such as `albumartist`, `title`, and
`genre` do not apply to this endpoint. Each album path appears once, including
albums without tracks; artist display comes from the album's artist relationship
and is empty when that relationship is missing.
Cover paths come from the album directory and respect the configured cover root.
Sorting and the album-cover result limit continue to apply.

`GET /api/albums` accepts `hascover=true` or `hascover=false` to filter by the
album table's `hascover` flag. Values `1` and `0` are also accepted, and
`true`/`false` are case-insensitive. Omitting the filter includes either value;
invalid or empty values return HTTP 400. Albums with a null flag match neither
value. The filter combines with other album filters before sorting and limiting.
Older databases without `hascover` remain usable without this filter; rescan
the library with a scanner that supplies the column to use it.

`GET /api/tracks` applies `maxResults` after filtering and sorting, including
requests filtered by artist or album. Zero or negative values mean unlimited
results, as with `maxResultsAlbumCovers`. This limit does not restrict the
candidates used by `/api/random-track`.

`GET /api/albums`, `/api/tracks`, `/api/artists`, and `/api/artist-geo/{kind}`
accept a non-negative `offset` and a `seed` of up to 128 characters. Their
responses include `pagination` with `seed`, `offset`, `limit`, `hasMore`, and
the filtered `total` before paging.
When no seed is supplied, the server generates one. Pass it back unchanged with
the next offset to retain the same ordering. Random album and track ordering,
and `sort=random` for artists, use a deterministic SHA-256 SQLite function on
the item ID and seed. Other sort modes retain their existing ordering. Filtering
and sorting happen before the configured limit; a non-positive limit is unlimited.
The order is stable while the loaded library and filters remain unchanged.

The `/api/tracks` response also includes an `album` field. When every matching
track (before the `maxResults` limit) references the same album ID, it
contains that album's metadata in the same shape as `/api/album`
(`id`, `path`, `name`, `year`, `explicitCover`); otherwise it is `null`. At most
one album is looked up per request, so the tracks page does not need a separate
`/api/album` call to decide whether to show cover art.
Each file object also exposes the track table's `hasspotify`, `hasmedia`,
`haslyricstxt`, and `haslyricslrc` booleans.

`GET /api/tracks`, `/api/album`, and `/api/random-track` accept
`hasspotify`, `hasmedia`, `haslyricstxt`, and `haslyricslrc` with `true` or `false`
to filter by Spotify availability, local media, plain-text lyrics, and LRC lyrics,
respectively. Values `1` and `0` are also accepted (case-insensitive); omitting the
argument includes either value, and invalid or empty values return HTTP 400.
The filter combines with other track filters and is applied before `maxResults`
or random selection. Multiple flags must all match.
For example: `/api/tracks?hasmedia=true&haslyricslrc=true&genre=Rock`.

The `/api/albums`, `/api/album`, `/api/tracks`, and `/api/random-track` endpoints
accept `explicitCover=true` or
`explicitCover=false`, also accepting `1` and `0` (case-insensitive).
Omitting the argument includes either value; invalid values return HTTP 400.
For example: `/api/albums?explicitCover=false&minYear=1990`.
Track selection matches `track.albumid` to `album.id` and applies
this filter before selecting a random track. With an explicit-cover filter,
tracks without matching album metadata are excluded; without the filter, their
existing behavior is unchanged. No matching random-track candidates returns HTTP 404.

The service requires `mediascan>=1.2.9` and ID-based relationships:
`track.artistid` references `artist.id`, and `track.albumid` references `album.id`.
When an `album` table is present, `album.artistid` references `artist.id`.
The joined data is loaded through `mediascan.utils.db.mediascan_db_loader`;
paths are display/cover data, not join keys. Databases without these ID columns
must be regenerated with the current scanner.

Databases with ID columns but without an `album` table remain supported; `/api/album` returns
404 and `/api/albums` returns an empty list until the library is rescanned with
a current scanner. The `/api` prefix is configurable via `serverConfig.urlPrefix`.

String list filters (`artist`, `albumartist`, `album`, `title`, `genre`, `year`,
`countryCode`, `regionCode`, `city`, and `languageCode`) match case-insensitive
substrings. Repeating a filter matches any of its values, so
`artist=wu-tang&artist=dr.+dre` matches the artist "Wu-Tang Clan". For an exact
year, use the same `minYear` and `maxYear` value.

## Features

- Simple minimalist web interface
- Perfect for a party jukebox hosted on your home WiFi network
- Multiple playback options (configurable):
    1. Play local media files in the browser (using HTML5 `<audio>` tag)
    2. "Play" by opening YouTube search for _"(artist) (album) (title) video"_ (configurable)
        - Great for finding music videos of your favorite music
        - Great for creating YouTube playlists of music videos meeting certain filter criteria (e.g. 80s New Wave music videos for your 80s party)
        - IMHO mediatunes + YouTube premium (no ads) is better than YouTube Music or Spotify
    3. (Default) Display both options
- Album art displayed at a beautiful `1000x1000px` resolution
    - (bandwidth optimized by converting to `.webp` at 80% quality if hosted by yours truly)
- Continuous shuffle playback with filtering options
- Fast (tested with a library of 20,000+ music files)
- Versatile filtering and sorting via a common set of intuitive url parameters
- Comprehensive browsing options—browse by _artist_, _album_, _genre_, _year_, _year range_, and more
- _Name That Tune_—plays a song without displaying the info, but offering hints, challenging the user to name the artist/tune
- Direct download of music files via hyperlinks
- Accessible from mobile devices (tested in Chrome on Android)


## Limitations

- Doesn't work with some `.m4a` files
    - Error: html5 audio element can't decode
- Requires that your music library be scanned with [moongas-mediascan-golang](https://github.com/moongas-org/moongas-mediascan-golang)
    - `moongas-mediascan-golang/cmd/mediascan-db` scans your music library and outputs a `mediascan.db` file
    - This must be repeated to update the music library (e.g. add new files)
    - Album art may be extracted (and converted to .webp) using the mediascan copy covers script
    - I cannot share my music files, of course, as they are copyrighted, but I can share my mediascan database with over 20,000+ tracks, allowing you to browse my extensive and painstakingly organized music library (with accurate tags, genre and year) and _play_ any track by opening a YouTube search for it. 
- Requires that music library be organized with the directory and file structure that Moongas expects
    - For example:
        - Artist folders containing album folders with `cover.jpg` (or `cover.webp`) files
        - Music filenames do not contain prohibited characters such as `+`
    - You can enforce these requirements by testing your music library with [moongas-mediatest-python-pytest](https://github.com/moongas-org/moongas-mediatest-python-pytest)

## Coming soon

- Play entire albums
- Playlists
- Back button to go back to previous track(s) in player
- Sort by modified time

## Dependencies

- [moongas-mediascan-golang](https://github.com/moongas-org/moongas-mediascan-golang) A simple and fast Go (golang) command-line utility to recursively scan a directory for media files, extract metadata (including ID3v2 tags from both MP3 and M4A files), and save the output in an sqlite3 database e.g. [mediascan.db](https://github.com/moongas-org/mediascan/blob/main/out/mediascan.db)
- [moongas-mediascan-python](https://github.com/moongas-org/moongas-mediascan-python) Python library with data classes for working with the database output by `mediascan.go`

## Installation

### Install moongas-org/moongas-mediascan-python from GitHub source 
- Install the Moongas `mediascan` python package
```bash
uv venv
uv pip install git+https://github.com/moongas-org/moongas-mediascan-python.git
```
- Modify the mediascan config (`mediascan-config.yml`) values (`mediadirs` etc.) as needed
- Run the `mediascan-db` command (requires [go](https://go.dev/doc/install))
```bash
cd moongas-mediascan-golang
go run cmd/mediascan-db/main.go mediascan-config.yml ../mediascan.db
```

### Install moongas-org/moongas-mediatunes-svc-python-blacksheep from GitHub source 
- Clone the repo
```bash
git clone git@github.com:moongas-org/moongas-mediatunes-svc-python-blacksheep.git
cd moongas-mediatunes-svc-python-blacksheep
uv sync
```
- For development and CI dependencies, run `uv sync --locked --extra dev`.
- After changing the project version or dependencies in `pyproject.toml`, run `uv lock`
  and commit the updated `uv.lock` alongside it. CI uses `--locked` and rejects stale lockfiles.
- Configure `mediaPath`, etc. in the [`mediatunes-config.yml`](./mediatunes-config.yml)
- Run mediatunes-svc
```bash
uv run mediatunes-svc mediatunes-config.yml
```

### Automatically start and run as a SystemD service

A systemd unit is provided:

- [`mediatunes-svc.service`](./mediatunes-svc.service) — the BlackSheep backend (JSON API + media files)

To set it up:

- Customize the .service file as required
- Run `uv sync` in the project directory to create the virtual environment and install dependencies
- Update [`mediatunes-svc.service`](./mediatunes-svc.service) to point to your virtual environment
- Copy the `.service` file into the systemd system folder to install it as a systemd service
```bash
sudo cp mediatunes-svc.service /etc/systemd/system/
cd /etc/systemd/system
sudo chmod 644 mediatunes-svc.service
```
- Enable the service with `systemctl enable`: 
```bash
$ sudo systemctl enable mediatunes-svc.service
Created symlink /etc/systemd/system/multi-user.target.wants/mediatunes-svc.service → /etc/systemd/system/mediatunes-svc.service.
```
- Start the service
```bash
systemctl start mediatunes-svc.service
```
- Use `systemctl status` to verify that mediatunes-svc is running
```bash
$ systemctl status mediatunes-svc
● mediatunes-svc.service - mediatunes-svc
     Loaded: loaded (/etc/systemd/system/mediatunes-svc.service; enabled; preset: enabled)
     Active: active (running) since Mon 2026-09-07 10:25:00 CDT; 2s ago
   Main PID: 24056 (python)
      Tasks: 8 (limit: 38397)
     Memory: 181.9M (peak: 182.1M)
        CPU: 1.812s
     CGroup: /system.slice/mediatunes-svc.service
             └─24056 /home/user/Git/moongas-org/moongas/.venv/bin/python run.py ../mediatunes-config.yml

Sep 07 10:25:00 host systemd[1]: Started mediatunes-svc.service - mediatunes-svc.
Sep 07 10:25:02 host python[24056]: Loading configuration from file ../mediatunes-config.yml
Sep 07 10:25:02 host python[24056]: INFO:     Started server process [24056]
Sep 07 10:25:02 host python[24056]: INFO:     Waiting for application startup.
Sep 07 10:25:02 host python[24056]: INFO:     Application startup complete.
Sep 07 10:25:02 host python[24056]: INFO:     Uvicorn running on http://0.0.0.0:5000 (Press CTRL+C to quit)
```
- If you make changes to a unit file, use the `systemctl daemon-reload` command to force systemd to reload it
```bash
systemctl daemon-reload
systemctl restart mediatunes-svc
```
- Once you have it set up to run as a service, re-scanning your library is as easy as this:
```bash
cd moongas-mediascan-go
go run cmd/scan-to-db/main.go mediascan-conf.yml ../mediascan.db
sudo systemctl restart mediatunes-svc
journalctl -b -f -u mediatunes-svc
```
- Use `-u` to specify the unit by name (`mediatunes-svc`)
- Use `-f` to follow the log so you can watch the server startup
- Use `-b` to only show output since last boot (avoids showing old output)

### Recommended directory structure for moongas

Recommendations:
- Create a `moongas` root directory and then clone the various components (such as `moongas-py-mediatunes-svc-python-blacksheep`) inside it
- Put the active config files (`mediatunes-config.yml`, `mediascan-config.yml`) in this root directory. 
- Don't use the subproject default config files _in-place_, copy them to `moongas` root dir
- Run commands such that output files (i.e. `mediascan.db`) reside in `moongas` root directory

```bash
user@host:~/Git/moongas-org/moongas$ tree -L 1
.
├── moongas-collection-demo
├── moongas-collection-local
├── moongas-mediascan-go
├── moongas-mediascan-python
├── moongas-mediatest-python-pytest
├── moongas-mediatunes-svc-java-javalin
├── moongas-mediatunes-svc-python-blacksheep
└── moongas-mediatunes-web-vue
```
