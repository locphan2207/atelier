# Atelier Architecture (Option 2: Chat-First Pipeline)

Atelier runs locally (or in a remote agent workspace) as a lean Python CLI backed by Vertex AI (paintings, assets, music), `fal.ai` (locked-camera living-painting loops), FFmpeg, and Google Drive. There is no web UI, backend server, Cloud Run service, or GCS workspace bucket to maintain.

## Directory Layout

```text
atelier/
  atelier/
    __init__.py      # Package version
    __main__.py      # `python -m atelier` entry point
    config.py        # Environment defaults, duration presets (10m/1h/3h), Drive root ID
    fal.py           # fal.ai Queue API video loop client (default locked-camera animation backend)
    vertex.py        # Vertex AI client (paintings, isolated assets, alternate video backends, jazz)
    assets.py        # Border-flood-fill chroma extraction to cropped transparent RGBA PNG
    video.py         # Clean-plate background lock-off, crossfade loops, ~3% slim frame overlay, frame QA, thumbnails
    audio.py         # -15 LUFS 48 kHz AAC mastering, instant -c:v copy muxing, 9:16 Shorts export
    catalog.py       # library/catalog.json Pydantic schema & Drive download/register helpers
    drive.py         # Google Drive CLI (`gdrive`) upload/download/subfolder wrapper
    seo.py           # YouTube SEO metadata generator (enforces zero model names)
    cli.py           # argparse CLI exposing all pipeline commands
  library/
    catalog.json     # Indexed reusable assets backed by Google Drive Atelier/Library/
  tests/
    test_atelier.py  # Unit + real FFmpeg integration tests
  docs/              # Pipeline documentation
  workspace/         # Gitignored local episode working directory
```

## Google Drive Layout (`Atelier/`)

- `Atelier/` (`1n-LaixohyLugnPA4MMIGi3Pn0ZKXdKWl`) — Final episode folders and preview clips.
- `Atelier/Library/` (`1cyHVezmHq5Pk-jJJi-HTfCmGdSpS3joo`)
  - `Characters/` (`13WmJ9-3PvAj2eyGXyNV-rzjLUlijsonM`)
  - `Houses/` (`1zTSa37_9H6lVnIThYkRhEoiJSYJGmNdo`)
  - `Props/` (`1Rugx4KMXrIsmvWcqzWtpj5XGisnesOS8`)
  - `Music/` (`1oUW8TfSToKl8fwzJhgL5KKzleU7vRXbR`)

Every asset uploaded to `Atelier/Library/` is indexed in `library/catalog.json` with its `id`, `category`, `name`, `filename`, `style`, `tags`, `prompt`, `drive_file_id`, and `drive_url`.
