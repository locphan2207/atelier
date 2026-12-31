# Atelier — Chat-First Living Painting Pipeline

**Atelier** is a lean Python CLI toolkit for producing **10-minute, 1-hour, and 3-hour ambient "living painting" YouTube videos** (plus SEO metadata) directly from chat—with automatic per-episode spend tracking (`workspace/<slug>/spend.json`) and zero web server or cloud hosting overhead.

## Pipeline Overview

1. **Reference-Guided 16:9 Painting & Targeted Edits** (`atelier painting`, `atelier edit`): Generate full-bleed 16:9 artwork in **any art style**, optionally matching 1–4 downscaled reference images or reusable library assets, and clean up Frame 0 with targeted edits before animating.
2. **Reusable Transparent Asset Library** (`atelier extract-asset`, `atelier library`): Extract clean transparent RGBA characters, houses, and props, store them in Google Drive `Atelier/Library/` (`Characters/`, `Houses/`, `Props/`, `Music/`), and index them in [`library/catalog.json`](library/catalog.json).
3. **Locked-Camera Full-Resolution Living-Painting Loops** (`atelier animate`, `atelier inspect-frames`): Generate single-pass full-length `1080p` raw loops from true video models with a strictly locked-off static tripod camera, then extract sample frames and a contact sheet for visual verification.
4. **Optional ~3% Slim Gilded Frame** (`atelier apply-frame` or `atelier export --slim-frame`): Frameless full-bleed by default, with an optional sleek ~3% antique gilded border + gallery inner drop shadow.
5. **Curated Drive Music & Instant Export** (`atelier master-audio`, `atelier export`): Master hand-picked music files from Google Drive to `-15 LUFS` 48 kHz stereo AAC with 4-second crossfades and natural song endings, stream-copy (`-c:v copy`) to 10m / 1h / 3h MP4 in seconds, write SEO metadata, and upload directly to Google Drive `Atelier/`.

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
