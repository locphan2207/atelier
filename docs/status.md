# Atelier — Project Status & Roadmap

## Current State (2026-12-23)

- **GitHub Repository:** `locphan2207/atelier` (private, `main` branch up to date) with `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, and the `team-lead` orchestrator skill copied cleanly in both `.claude/skills/team-lead/` and `.agents/skills/team-lead/`.
- **Google Cloud Project:** `atelier-living-art` (**Atelier**), billed (`My Billing Account`), Vertex AI (`aiplatform.googleapis.com`), Cloud Run (`run.googleapis.com`), and Cloud Storage enabled. Default compute SA (`216561076891-compute@developer.gserviceaccount.com`) has `roles/cloudbuild.builds.builder` and `roles/aiplatform.user`.
- **Live Hosted Studio (Cloud Run):**
  - Service: `atelier-studio` in `us-east1` (4 vCPU, 4 GiB RAM, `--no-cpu-throttling`, 15 min timeout)
  - Custom URL: `https://atelier-living-art.cloud.run`
  - Default URL: `https://atelier-studio-216561076891.us-east1.run.app`
- **Atelier Web Studio & 2.5D Engine (v0.3):**
  - **1-Point Perspective `1/z` Endless Parade Engine (`engine/`):** Exact pinhole `1/z` perspective motion for vehicles and sidewalk walkers (zero crossfade dissolve, zero mid-street vanishing), 16-cluster twinkling Christmas tree + 4-point star glint, shining warm house/shopfront window glow, seamless chimney smoke, depth-sorted 3-plane snowfall, and optional ~3% Slim Gold Frame (frameless full-bleed by default).
  - **Sidewalk Walkers & Expanded Vehicle Fleet (Shipped & Live — PR #1):** Enabled sidewalk walker lanes with stride bob + `1/z` scaling, expanded vintage vehicle presets (holiday delivery van, classic Parisian taxi, festive vintage bus, horse-drawn carriage, strolling couples & solo walkers), and tuned golden house-window & Christmas tree lights.
  - **Persistent GCS Storage & Dedicated Render Worker (Implemented — PR #2 + Render Worker PR):**
    - `server/storage.py` (`WorkspaceStore`): write-through GCS persistence (`gs://atelier-living-art-workspace`) for `project.json`, uploaded/generated assets, finished renders, and `jobs/*.json`, with V4 signed URL redirects (`?download=1`) for finished render downloads.
    - `server/render_worker.py`: standalone render worker (`python -m server.render_worker --job-id <id>`) and Cloud Run Jobs v2 REST dispatcher (`RENDER_EXECUTOR=local|cloud_run_job`) routing `release_10m`, `release_1h`, and `release_3h` to the dedicated `atelier-render-worker` Cloud Run Job (ready for Cloud Run deployment & job provisioning).
  - **60 FPS Live Browser Studio (`web/`):** Real-time HTML5 `<canvas>` live preview (`web/src/LiveStageCanvas.tsx`) with synchronized jazz audio toggle, 3-mode stage (`Live Preview (60 FPS)` · `Edit Paths` · `Rendered Video` embedded MP4 player), transparent cutout thumbnails, instant auto-save (`POST /api/projects/{id}/save`), direct download buttons (`MP4`, `Thumbnail`, `SEO JSON`), Cloud Worker / Local status badges, and `no-store` cache headers on `index.html`.
  - **Audio Mastering (`engine/audio_master.py`):** `-15 LUFS`, `48 kHz` stereo AAC (`-ar 48000`) with 4s crossfades, zero-re-encode 10m/1h/3h stream-copy muxer (`-t`), and 9:16 vertical YouTube Short exporter.

## Prioritized Next Steps

1. **Deploy GCS Persistence & Cloud Run Render Worker (`atelier-render-worker`):**
   - Provision `gs://atelier-living-art-workspace`, IAM permissions (`roles/storage.objectAdmin`, `roles/iam.serviceAccountTokenCreator`, `roles/run.invoker`), deploy updated `atelier-studio` with `STORAGE_BACKEND=gcs` & `RENDER_EXECUTOR=cloud_run_job`, and create the `atelier-render-worker` Cloud Run Job (`us-east1`, 4 vCPU, 8 GiB RAM, 3600s timeout, `max-retries=0`).
   - Follow-up PR: add optional **"Save to Google Drive"** button targeting the owner's `Atelier` Drive folder.
2. **Ship YouTube Release #1 (1-Hour Master + 9:16 Short):**
   - Generate ~15–20 unique instrumental vintage Christmas jazz tracks via Vertex AI, master into a seamless 1-hour `-15 LUFS` 48 kHz AAC soundtrack (plus subtle fireplace/winter wind SFX bed), render the 1-hour 1080p/4K MP4, 9:16 YouTube Short, thumbnail PNG, and YouTube SEO metadata.
3. **Channel Scale — Evergreen Year-Round Themes:**
   - Add reusable scene presets & weather engines beyond Christmas: **Rainy Parisian Jazz Café** (falling rain streaks + wet cobblestone reflections), **Autumn Vermont Bookshop** (drifting maple leaves), **Spring Kyoto Canal** (drifting sakura petals), and **Snowy Alpine Cabin**.
