# Atelier — Chat-First Living Painting Pipeline

**Atelier** is a lean Python CLI toolkit for producing **10-minute, 1-hour, and 3-hour ambient "living painting" YouTube videos** (plus 9:16 YouTube Shorts, thumbnails, and SEO metadata) directly from chat—with zero web server or cloud hosting overhead.

## Pipeline Overview

1. **Reference-Guided 16:9 Painting Generation** (`atelier painting`): Generate full-bleed 16:9 artwork in **any art style** (oil impasto, watercolor, gouache, folk art, woodblock, storybook illustration, etc.), optionally matching 1–4 reference images or reusable library assets.
2. **Reusable Transparent Asset Library** (`atelier extract-asset`, `atelier library`): Extract clean transparent RGBA characters, houses, and props, store them in Google Drive `Atelier/Library/` (`Characters/`, `Houses/`, `Props/`, `Music/`), and index them in [`library/catalog.json`](library/catalog.json).
3. **Locked-Camera Living-Painting Loops** (`atelier veo-loop`, `atelier loop-smooth`, `atelier inspect-frames`): Animate the painting with a strictly locked-off static tripod camera using First-Frame = Last-Frame seamless loops or FFmpeg soft-crossfade loops, then extract sample frames and a contact sheet for visual verification.
4. **Optional ~3% Slim Gilded Frame** (`atelier apply-frame` or `atelier export --slim-frame`): Frameless full-bleed by default, with an optional sleek ~3% antique gilded border + gallery inner drop shadow.
5. **Mastered Vintage Jazz & Instant Export** (`atelier compose-music`, `atelier master-audio`, `atelier export`): Compose multi-track instrumental jazz, master to `-15 LUFS` 48 kHz stereo AAC with 4-second crossfades, stream-copy (`-c:v copy`) to 10m / 1h / 3h MP4 in seconds, export a 9:16 YouTube Short + thumbnail PNG + SEO metadata, and upload directly to Google Drive `Atelier/`.

## Quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .

atelier --help
.venv/bin/pytest -q
```

Requires `ffmpeg` / `ffprobe` and `gdrive` on `PATH`.

## Documentation

- [AGENTS.md](AGENTS.md) — Agent working guide (shared by `CLAUDE.md` and `GEMINI.md`)
- [docs/architecture.md](docs/architecture.md) — Chat-first architecture, CLI reference, and library catalog
- [docs/visual-engine.md](docs/visual-engine.md) — Reference-guided paintings, locked-camera loops, frame QA, and slim framing
- [docs/audio-pipeline.md](docs/audio-pipeline.md) — Multi-track jazz, `-15 LUFS` mastering, stream-copy muxing, and Shorts export
- [docs/status.md](docs/status.md) — Milestone status and roadmap
