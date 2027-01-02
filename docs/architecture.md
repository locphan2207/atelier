# Atelier Architecture (Option 2: Chat-First Pipeline)

Atelier runs locally (or in a remote agent workspace) as a lean Python CLI backed by Vertex AI (paintings, edits, isolated assets), `fal.ai` (locked-camera full-resolution living-painting loops), FFmpeg, and Google Drive. There is no web UI, backend server, Cloud Run service, or GCS workspace bucket to maintain.

## Directory Layout

```text
atelier/
  atelier/
    __init__.py      # Package version
    __main__.py      # `python -m atelier` entry point
    config.py        # Environment defaults, duration presets (10m/1h/3h), Drive root ID
    spend.py         # Automatic per-episode spend ledger (`workspace/<slug>/spend.json`)
    fal.py           # fal.ai Queue API video loop client (default locked-camera 1080p backend)
    vertex.py        # Vertex AI client (paintings, targeted edits, isolated assets, alt video)
    assets.py        # Border-flood-fill chroma extraction to cropped transparent RGBA PNG
    video.py         # Crossfade loops, ~3% slim frame overlay, frame QA, optional thumbnails
    thumbnail.py     # Editorial magazine-cover & travel-poster thumbnails (20 bundled OFL font presets)
    assets/fonts/    # Bundled SIL OFL-1.1 designer display fonts for `atelier thumbnail`
    audio.py         # -15 LUFS 48 kHz AAC mastering, instant -c:v copy muxing
    catalog.py       # library/catalog.json Pydantic schema & Drive download/register helpers
    drive.py         # Google Drive CLI (`gdrive`) upload/download/list/update/subfolder wrapper
    seo.py           # YouTube SEO metadata generator (enforces zero model names)
    youtube.py       # YouTube Data API client: OAuth refresh, resumable uploads, processing wait
    cli.py           # argparse CLI exposing all pipeline commands
  infra/
    setup.sh         # Idempotent GCP monthly Cloud Billing budget alert setup
  library/
    catalog.json     # Indexed reusable assets backed by Google Drive Atelier/Library/
  tests/
    test_atelier.py  # Unit + real FFmpeg integration tests
    test_thumbnail.py # Editorial thumbnail typography, presets, export & Drive pickup tests
    test_youtube.py  # Mocked YouTube upload client + CLI tests
  docs/              # Pipeline documentation
  workspace/         # Gitignored local episode working directory + spend.json
```

## Google Drive Layout (`Atelier/`)

- `Atelier/` (`1n-LaixohyLugnPA4MMIGi3Pn0ZKXdKWl`) — Final episode folders and preview clips.
- `Atelier/Library/` (`1cyHVezmHq5Pk-jJJi-HTfCmGdSpS3joo`)
  - `Characters/` (`13WmJ9-3PvAj2eyGXyNV-rzjLUlijsonM`)
  - `Houses/` (`1zTSa37_9H6lVnIThYkRhEoiJSYJGmNdo`)
  - `Props/` (`1Rugx4KMXrIsmvWcqzWtpj5XGisnesOS8`)
  - `Music/` (`1oUW8TfSToKl8fwzJhgL5KKzleU7vRXbR`)

Every asset uploaded to `Atelier/Library/` is indexed in `library/catalog.json` with its `id`, `category`, `name`, `filename`, `style`, `tags`, `prompt`, `drive_file_id`, and `drive_url`.

## YouTube Publishing (`atelier-publisher`)

Two modes, both Private by default, both writing a `youtube.json` receipt into the Drive episode folder:

- **Browser mode (default):** a local session drives the owner's already-signed-in Chrome through YouTube Studio (works with the Brand Account channel; the computer must stay awake until the upload reaches 100%). Steps live in `.agents/skills/atelier-publisher/SKILL.md`.
- **API mode:** no browser, for when YouTube OAuth credentials are set (a Brand Account channel needs an OAuth app Google has reviewed for long-lived logins):

1. `atelier youtube-check` confirms the OAuth credentials (`YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`) and prints the channel.
2. `atelier youtube-upload --drive-folder "<Episode Name>"` picks `metadata.json` and the largest `.mp4` in the folder, re-runs the clean-copy checks, and uploads with the resumable protocol (64 MiB chunks, exponential backoff, session saved in `workspace/youtube/<slug>/upload_session.json` so a restart resumes).
3. A `youtube.json` receipt (video ID, links, privacy, processing status) is written to the Drive folder right after upload, then updated once YouTube finishes processing. An existing receipt blocks re-uploads unless `--force` is passed.

Defaults: **Private**, category Music (`10`), not made for kids, English. `--publish-at` schedules a private video to go public; `--playlist-id` and `--thumbnail` are optional.
