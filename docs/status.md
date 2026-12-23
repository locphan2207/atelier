# Atelier — Project Status & Roadmap

## Current State (2026-12-23)

- **GitHub Repository:** `locphan2207/atelier` (private, `main` branch up to date) with `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, and the `team-lead` orchestrator skill copied cleanly in both `.claude/skills/team-lead/` and `.agents/skills/team-lead/`.
- **Google Cloud Project:** `atelier-living-art` (**Atelier**), billed (`My Billing Account`), Vertex AI (`aiplatform.googleapis.com`) and Cloud Run (`run.googleapis.com`) enabled. Default compute SA (`216561076891-compute@developer.gserviceaccount.com`) has `roles/cloudbuild.builds.builder` and `roles/aiplatform.user`.
- **Live Hosted Studio (Cloud Run):**
  - Service: `atelier-studio` in `us-east1` (4 vCPU, 4 GiB RAM, `--no-cpu-throttling`, 15 min timeout)
  - Custom URL: `https://atelier-living-art.cloud.run`
  - Default URL: `https://atelier-studio-216561076891.us-east1.run.app`
- **Atelier Web Studio & 2.5D Engine (v0.2):**
  - **1-Point Perspective `1/z` Endless Parade Engine (`engine/`):** Exact pinhole `1/z` perspective motion for vehicles and sidewalk walkers (zero crossfade dissolve, zero mid-street vanishing), 16-cluster twinkling Christmas tree + 4-point star glint, shining warm house/shopfront window glow, seamless chimney smoke, depth-sorted 3-plane snowfall, and optional ~3% Slim Gold Frame (frameless full-bleed by default).
  - **60 FPS Live Browser Studio (`web/`):** Real-time HTML5 `<canvas>` live preview (`web/src/LiveStageCanvas.tsx`) with synchronized jazz audio toggle, 3-mode stage (`Live Preview (60 FPS)` · `Edit Paths` · `Rendered Video` embedded MP4 player), transparent cutout thumbnails, instant auto-save (`POST /api/projects/{id}/save`), and `no-store` cache headers on `index.html`.
  - **Audio Mastering (`engine/audio_master.py`):** `-15 LUFS`, `48 kHz` stereo AAC (`-ar 48000`) with 4s crossfades, zero-re-encode 1h/3h stream-copy muxer (`-t`), and 9:16 vertical YouTube Short exporter.

## Prioritized Next Steps (Ready for `/team-lead`)

1. **Persistent Cloud Storage & Google Drive Export (High Priority for Cloud Run):**
   - Cloud Run's local filesystem is ephemeral (edits, uploaded/generated sprites, and rendered MP4s disappear when the container scales to zero, and 1h/3h 4K files can exceed container memory).
   - Add a **Google Cloud Storage (`gs://atelier-living-art-workspace`)** backend in `server/` to persist `project.json`, generated paintings/sprites/audio, and finished renders (with signed/direct download URLs), plus an optional **"Save to Google Drive"** button targeting the user's `Atelier` Drive folder.
   - Add **Cloud Run Jobs** (or dedicated high-memory render worker) for 1-hour / 3-hour 4K exports so long renders never time out or OOM.
2. **Moving People & Expanded Vehicle Fleet (Production Visual Polish):**
   - Generate style-matched impasto **sidewalk walker sprites** (strolling vintage couples, families, coats/scarves) and enable the sidewalk walker lanes with subtle stride bob + `1/z` scaling.
   - Generate additional vehicle variety (**vintage delivery vans, classic Parisian taxis, holiday buses, horse-drawn carriages**) so traffic feels rich and varied.
   - Tune **shining house/shopfront windows** (per-window golden masks + soft atmospheric bloom) and **Christmas tree lights / star glint** to look crisp on 65" 4K Smart TVs.
3. **Ship YouTube Release #1 (1-Hour Master + 9:16 Short):**
   - Generate ~15–20 unique instrumental vintage Christmas jazz tracks via Vertex AI, master into a seamless 1-hour `-15 LUFS` 48 kHz AAC soundtrack (plus subtle fireplace/winter wind SFX bed), render the 1-hour 1080p/4K MP4, 9:16 YouTube Short, thumbnail PNG, and YouTube SEO metadata.
4. **Channel Scale — Evergreen Year-Round Themes:**
   - Add reusable scene presets & weather engines beyond Christmas: **Rainy Parisian Jazz Café** (falling rain streaks + wet cobblestone reflections), **Autumn Vermont Bookshop** (drifting maple leaves), **Spring Kyoto Canal** (drifting sakura petals), and **Snowy Alpine Cabin**.
