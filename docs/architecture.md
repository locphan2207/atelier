# Atelier Studio — System Architecture & Specification

## 1. Design Philosophy

Most viral ambient TV art YouTube videos rely on short 5–16 second AI Image-to-Video clips looped with crude 1–3 second crossfade dissolves, static lights, and flat 2D snow overlays. That causes vehicles and people to ghost, dissolve mid-street, or collide when AI video models lose object permanence.

**Atelier** solves this with a **deterministic 2.5D Layered Living Painting Engine** paired with **Vertex AI generative asset creation**:
- Generative image models create what they excel at: **museum-grade thick impasto oil/gouache paintings** (with clean empty roads/sidewalks) and **style-matched isolated vehicle & pedestrian cutouts**.
- Our deterministic Python + NumPy + Pillow + FFmpeg engine handles **100% of motion physics, perspective scaling, contact shadows, headlight projections, shining house/tree lights, chimney smoke, depth-sorted snow, optional slim framing, and mathematically seamless looping**.

```mermaid
flowchart LR
    A["Atelier Web Studio (React + Vite)"] --> B["FastAPI Control Server (server/app.py)"]
    B --> C["Vertex AI Asset Generator (engine/vertex_client.py)"]
    B --> W["Render Worker (server/render_worker.py / Cloud Run Job)"]
    W --> D["2.5D Perspective Engine (engine/perspective_renderer.py)"]
    W --> E["Audio Master & Muxer (engine/audio_master.py)"]
    B --> S["WorkspaceStore (server/storage.py: Local Disk or GCS)"]
    C --> S
    W --> S
    S --> G["Outputs: 20s / 10m / 1h / 3h MP4 + 9:16 Short + Thumbnail + SEO JSON"]
```

---

## 2. Core Components

### A. Scene Schema (`engine/scene_schema.py`)
Every video project is stored as a flat versioned `project.json` under `projects/<project_id>/project.json` (in GCS) or `workspace/<project_id>/project.json` (locally):
- `id`, `title`, `description`: project metadata.
- `resolution` (`"1080p"` or `"4k"`), `fps` (default `24`), `loop_duration_sec` (default `20.0`).
- `background_path`: relative path to the empty-road master oil painting (e.g. `assets/bg_empty.png`).
- `lanes`: list of 1-point perspective lanes (e.g. `tram_rail`, `car_lane`, `left_sidewalk`, `right_sidewalk`), each defining:
  - `vp` `(x, y)` normalized `[0..1]` vanishing point and `bottom` `(x, y)` foreground exit point,
  - `z_min`, `z_span`, `count`, `slots_per_loop` (exact integer so every loop is 100% periodic),
  - `height_at_bottom_norm` (calibrated reference height at `u = 1.0`), `walk_bob_amp`, `walk_steps_per_loop`,
  - `sprites`: list of vehicle or walker sprite definitions (`id`, `label`, `path`, `flip_x`, `despill_windshield`, `green_thresh`, `has_headlights`, `headlight_offset_x`, `headlight_offset_y`).
- `lights`:
  - `tree_enabled`, `tree_box` `(x0, y0, x1, y1)`, `star_point` `(x, y)`, `tree_clusters` (default `16`), `tree_twinkle_intensity`, `star_glint_intensity`,
  - `window_glow_enabled`, `window_glow_intensity` (shining house & shopfront lights, excluding the vehicle road corridor).
- `chimneys`: list of `(x, y, rise_norm, intensity)` smoke emitters.
- `snow`: `enabled`, `density` multiplier, `style` (`storybook` or `soft`), depth-sorted behind & in front of vehicles/walkers.
- `frame`: `enabled` (default `false` — frameless full-bleed), optional `path` (~3% slim gilded frame), and `shadow_strength`.
- `audio`: `tracks` (list of music track paths), `target_lufs` (`-15.0`), `crossfade_sec` (`4.0`), optional `ambient_sfx` bed path + `ambient_gain_db` (`-24.0`).

### B. Visual Rendering Engine (`engine/`)
- `engine/chroma.py`: Fast 2×-downsampled border flood-fill chroma-key extraction + edge despill + optional cozy cabin glass tinting so dark emerald/forest-green vehicles and wreaths stay 100% intact with zero green halo.
- `engine/atmosphere.py`: Independent 16-cluster Christmas tree bulb sparkle + 4-point star glint, warm golden house-window & streetlamp halo shimmer, periodic curling chimney smoke, and depth-sorted 3-plane snow (`render_behind` / `render_front`).
- `engine/perspective_renderer.py`: Painter's-algorithm depth-sorted `1/z` vehicle & sidewalk-walker compositor with perspective-scaled contact shadows, warm headlight snow projections, subtle distant twilight haze, optional slim gilded frame with inner gallery drop shadow, single-frame fast preview mode, and raw RGB24 pipe into FFmpeg H.264.

### C. Audio Mastering & Release Builder (`engine/audio_master.py`)
- Concatenates 1–N unique instrumental tracks using smooth equal-power crossfades (`acrossfade=d=4:c1=tri:c2=tri`), normalizes to `-15 LUFS` (`loudnorm`), optionally mixes a subtle ambient bed (fireplace/winter breeze), and encodes `48 kHz` stereo AAC (`-ar 48000`, `192 kbps`).
- Stream-copies the encoded 20s master visual loop (`-stream_loop -1 -c:v copy` with explicit `-t`) to 10 minutes (`600s`), 1 hour (`3600s`), or 3 hours (`10800s`) with zero video re-encoding.
- Exports a **9:16 vertical YouTube Short** (`1080×1920`, slow cinematic pan across the boulevard + 18s music highlight) and a crisp **Thumbnail PNG**.

### D. Persistence & Dedicated Render Worker (`server/storage.py`, `server/render_worker.py`)
- `server/storage.py` (`WorkspaceStore`): Unified local/GCS persistence (`STORAGE_BACKEND=local|gcs`, `GCS_BUCKET=atelier-living-art-workspace`). Persists `projects/<id>/project.json`, `projects/<id>/<rel_path>`, and `jobs/<job_id>.json`. Hydrates assets on cache miss, evicts large local renders in GCS mode, and generates **V4 signed URLs** (`302` redirect, with `Content-Disposition: attachment` when `?download=1`) for `renders/*`.
- `server/render_worker.py`: Standalone render pipeline (`execute_render_job(store, job_id)`) and CLI entrypoint (`python -m server.render_worker --job-id <id>`, or `ATELIER_JOB_ID` env var). In GCS mode, runs inside an isolated `/tmp/atelier-job-<id>/` scratch directory and cleans up after uploading outputs.
- **Render Executor Dispatch (`RENDER_EXECUTOR=local|cloud_run_job`):**
  - Short renders (`preview_20s`, `short_9x16`) or `RENDER_EXECUTOR=local` run in a background thread inside `server/app.py`.
  - Long-form exports (`release_10m`, `release_1h`, `release_3h`) with `RENDER_EXECUTOR=cloud_run_job` dispatch to the dedicated Cloud Run Job (`atelier-render-worker`, `us-east1`, 4 vCPU, 8 GiB RAM, 3600s timeout, `max-retries=0`) via the Cloud Run Jobs v2 REST API.

### E. FastAPI Server (`server/app.py`) & Web Studio (`web/`)
REST API endpoints:
- `GET /api/health` — environment, FFmpeg/GCP, storage backend, and render executor readiness check
- `GET /api/projects` / `POST /api/projects` — list or create projects
- `GET /api/projects/{id}` / `PUT /api/projects/{id}` / `POST /api/projects/{id}/save` — load or update scene config
- `GET /api/projects/{id}/asset?path=<rel_path>[&download=1]` — serves project assets or returns a `302` V4 signed URL redirect for `renders/*` in GCS mode
- `POST /api/projects/{id}/upload/{kind}` — upload background, vehicle/walker sprite, frame, or audio track
- `GET /api/projects/{id}/preview-frame?t=0.15` — renders and returns a live composited PNG frame from the 2.5D engine
- `POST /api/projects/{id}/render` — queues a render (`preview_20s`, `release_10m`, `release_1h`, `release_3h`, `short_9x16`) on local worker or Cloud Run Job
- `GET /api/projects/{id}/jobs` / `GET /api/jobs/{job_id}` — lists or polls persisted render/generation jobs and output artifact paths
- `POST /api/projects/{id}/generate/{target}` — invokes Vertex AI (`atelier-living-art`) to generate an empty-road painting, a new vehicle/walker sprite, or vintage jazz tracks

---

## 3. Cloud & Storage Boundary
- **Google Cloud Project:** `atelier-living-art` (`aiplatform.googleapis.com`, `run.googleapis.com`, `storage.googleapis.com` enabled).
- **Cloud Storage Bucket:** `gs://atelier-living-art-workspace` stores durable `projects/*/project.json`, uploaded/generated assets, finished renders, and `jobs/*.json` when `STORAGE_BACKEND=gcs`.
- **Cloud Run Services & Jobs:** `atelier-studio` (Web Studio + API) and `atelier-render-worker` (high-memory Cloud Run Job for 10m / 1h / 3h exports).
- **Local Disk:** `workspace/` holds local development assets and renders (strictly gitignored).
- **Google Drive (`Atelier` folder):** Planned delivery destination for sharing finished 1h/3h YouTube release packages.
