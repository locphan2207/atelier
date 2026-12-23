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
    B --> D["2.5D Perspective Engine (engine/perspective_renderer.py)"]
    B --> E["Audio Master & Muxer (engine/audio_master.py)"]
    C --> F["Local Workspace (workspace/<project_id>/)"]
    D --> F
    E --> F
    F --> G["Outputs: 1h/3h 1080p/4K MP4 + 9:16 Short + Thumbnail + SEO JSON"]
```

---

## 2. Core Components

### A. Scene Schema (`engine/scene_schema.py`)
Every video project is stored as a versioned `project.json` file under `workspace/<project_id>/`:
- `canvas`: output resolution (`1080p` or `4k`), `fps` (default `24`), loop `duration_sec` (default `20.0`).
- `background`: path to empty-road master oil painting.
- `lanes`: list of 1-point perspective lanes (e.g. `tram_rail`, `car_lane`, `left_sidewalk`, `right_sidewalk`), each defining:
  - `vp` `(x, y)` normalized `[0..1]` vanishing point and `bottom` `(x, y)` foreground exit point,
  - `z_min`, `z_span`, `count`, `slots_per_loop` (exact integer so every loop is 100% periodic),
  - `height_at_bottom` (calibrated reference height at `u = 1.0`),
  - `sprites`: list of vehicle or walker sprite definitions (path, horizontal flip, windshield despill flag, gait bob amplitude for walkers, headlight offset).
- `lights`:
  - `tree_box` `(x0, y0, x1, y1)` + `tree_clusters` (default `16`) + `tree_twinkle_intensity` + `star_glint_intensity`,
  - `window_glow_intensity` + `lamp_halo_intensity` (shining house & shopfront lights, excluding vehicle road corridor).
- `chimneys`: list of `(x, y, rise_height, intensity)` smoke emitters.
- `snow`: enabled flag, `density` multiplier, `style` (`storybook` or `soft`), depth-sorted behind & in front of vehicles/walkers.
- `frame`: `enabled` (default `false` — frameless full-bleed), optional `frame_path` (~3% slim gilded frame) and `shadow_strength`.
- `audio`: list of music track paths (or generated Lyria tracks), target loudness (`-15.0 LUFS`), `crossfade_sec` (`4.0`), optional ambient SFX bed path + gain (`-24 dB`), and target release duration (`20s`, `600s`, `3600s`, `10800s`).

### B. Visual Rendering Engine (`engine/`)
- `engine/chroma.py`: Fast 2×-downsampled border flood-fill chroma-key extraction + edge despill + optional cozy cabin glass tinting so dark emerald/forest-green vehicles and wreaths stay 100% intact with zero green halo.
- `engine/atmosphere.py`: Independent 16-cluster Christmas tree bulb sparkle + 4-point star glint, 4-zone warm golden house-window & streetlamp halo shimmer, periodic curling chimney smoke, and depth-sorted 3-plane snow (`render_behind` / `render_front`).
- `engine/perspective_renderer.py`: Painter's-algorithm depth-sorted `1/z` vehicle & sidewalk-walker compositor with perspective-scaled contact shadows, warm headlight snow projections, subtle distant twilight haze, optional slim gilded frame with inner gallery drop shadow, single-frame fast preview mode, and raw RGB24 pipe into FFmpeg H.264.

### C. Audio Mastering & Release Builder (`engine/audio_master.py`)
- Concatenates 15–45 unique instrumental tracks using smooth equal-power crossfades (`acrossfade=d=4:c1=tri:c2=tri`), normalizes to `-15 LUFS` (`loudnorm`), optionally mixes a subtle ambient bed (fireplace/winter breeze), and encodes `48 kHz` stereo AAC (`192 kbps`).
- Stream-copies the encoded 20s master visual loop (`-stream_loop -1 -c:v copy`) to 1 hour (`3600s`) or 3 hours (`10800s`) in under 2 minutes with zero video re-encoding.
- Exports a **9:16 vertical YouTube Short** (`1080×1920`, slow cinematic pan across the boulevard + 20s music highlight) and a crisp **Thumbnail PNG**.

### D. FastAPI Server (`server/app.py`) & Web Studio (`web/`)
REST API endpoints:
- `GET /api/health` — environment & FFmpeg/GCP readiness check
- `GET /api/projects` / `POST /api/projects` — list or create projects
- `GET /api/projects/{id}` / `PUT /api/projects/{id}` — load or update scene config
- `POST /api/projects/{id}/upload/{kind}` — upload background, vehicle/walker sprite, frame, or audio track
- `GET /api/projects/{id}/preview-frame?t=0.15` — renders and returns a live composited PNG frame from the 2.5D engine
- `POST /api/projects/{id}/render` — starts an async background render (`preview_20s`, `full_1h`, `full_3h`, `short_9x16`)
- `GET /api/jobs/{job_id}` — polls render/generation job status and output artifact paths
- `POST /api/projects/{id}/generate/{target}` — invokes Vertex AI (`atelier-living-art`) to generate an empty-road painting, a new vehicle/walker sprite, or vintage jazz tracks

---

## 3. Cloud & Storage Boundary
- **Google Cloud Project:** `atelier-living-art` (`aiplatform.googleapis.com` enabled).
- **Local / Container Disk:** `workspace/` holds working assets and rendered MP4s (strictly gitignored).
- **Google Drive (`Atelier` folder):** Delivery destination for rendered previews and 1h/3h YouTube release packages.
