# Atelier: Living Oil Painting Studio

Generates 1080p/4K seamless ambient "living painting" videos (1–3 hours + 9:16 YouTube Shorts) for a cozy ambient TV art YouTube channel—combining painterly oil-on-canvas artwork, mathematically seamless 1-point perspective multi-vehicle parades & sidewalk walkers, twinkling Christmas tree and glowing house lights, chimney smoke, depth-sorted snow, optional slim gilded frames, and loudness-normalized vintage jazz soundtracks.

## Who it's for, and how to work with them

- The owner is building a high-craft ambient TV art YouTube channel and cares deeply about visual authenticity (thick painterly oil/gouache brushwork, real perspective physics, zero "AI slop" morphing or vehicles disappearing mid-street).
- Keep answers short and in plain words; state assumptions up front, and ask instead of guessing on creative direction or paid generation spend.
- Never invent numbers (view projections, budgets, channel metrics) about the owner.
- Do the work rather than describe it, visually inspect rendered frames before claiming visual quality, and run tests before claiming code works.
- A session running as Team Lead (`/team-lead`) follows `.claude/skills/team-lead/SKILL.md` and re-reads it after any context summary.

## Hard rules

- **No generated media or secrets in git** (enforced by `.gitignore`): never commit `.mp4`, `.wav`, `.mp3`, `.m4a`, `workspace/`, `renders/`, `out/`, or `.env*`. Large videos and project media live in the owner's Google Drive folder `"Atelier"`. The repo stays private.
- **Visual quality gate:** Never force naive `Start == End` AI video on crowded intersecting streets (causes cars merging/reversing). Use the 1-point perspective `1/z` layered engine for multi-vehicle parades and walkers, and visually verify sample frames before handing renders to the owner.
- **Optional framing:** Always support both **frameless (full-bleed)** and **slim gilded frame (~3% border)** modes; never hard-code thick baroque borders.
- **No model names in anything published** (commit messages, PR descriptions, public YouTube descriptions, or team-lead reports). No personal details of the owner in requests to outside services.
- **Git authorship:** Commits are authored as `Loc Phan <locphan2207@gmail.com>`, with no `Co-Authored-By` or `Claude-Session` lines in commit messages or PR descriptions.

## Running it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
(cd web && npm install && npm run build)
uvicorn server.app:app --host 0.0.0.0 --port 8000
```

Or run the test suite:

```bash
.venv/bin/pytest -q
```

System dependency: `ffmpeg` / `ffprobe` on `PATH`.

## Environment notes

- Google Cloud project: `atelier-living-art` (display name: **Atelier**, billing enabled, Vertex AI `aiplatform.googleapis.com` enabled, default region `us-central1` / `global` for generative endpoints).
- Google Drive workspace folder: `"Atelier"` (used to share rendered preview clips and final 1-hour+ exports for TV/phone playback).
- Local workspace & renders live under `workspace/` (gitignored), configurable via `ATELIER_WORKSPACE`.
- Copy `.env.example` to `.env` for local overrides (`GCP_PROJECT_ID`, `GCP_LOCATION`, `ATELIER_WORKSPACE`).

## Reference docs

- [docs/architecture.md](docs/architecture.md) — full system architecture, Web Studio design, and API contract.
- [docs/visual-engine.md](docs/visual-engine.md) — 1-point perspective `1/z` math, multi-vehicle parades, sidewalk walkers, shining lights, snow, and optional slim framing.
- [docs/audio-pipeline.md](docs/audio-pipeline.md) — 1-hour / 3-hour music generation, `-15 LUFS` mastering, equal-power crossfades, and 9:16 Shorts export.
- [docs/status.md](docs/status.md) — current milestone status, validated demos, and open roadmap items.
