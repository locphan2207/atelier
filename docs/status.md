# Atelier — Project Status & Roadmap

## Verified Foundation (2026-12-22)

- **Google Cloud Project:** `atelier-living-art` (**Atelier**) created, billing linked, Vertex AI (`aiplatform.googleapis.com`) enabled.
- **GitHub Repository:** `locphan2207/atelier` (private) initialized with `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, and the `team-lead` skill.
- **Visual Engine Validation:**
  - Verified that naive AI Image-to-Video crossfade loops cause vehicles to dissolve mid-street or collide/reverse on intersecting lanes.
  - Validated the **1-Point Perspective `1/z` Endless Parade Engine** (`Atelier_EndlessParade_1080p.mp4` in Google Drive `"Atelier"` folder): 5 crimson trolleys + 6 steep-front vintage 1950s cars streaming seamlessly from the distant vanishing-point mist, growing naturally larger as they approach, and exiting cleanly off the bottom edge with zero crossfade dissolve.
- **Atelier Web Studio MVP (v0.1):**
  - FastAPI backend (`server/app.py`) + modular Python/FFmpeg 2.5D engine (`engine/`) + React/Vite/TypeScript interactive calibration & render Studio UI (`web/`).

## Next Milestones (Production Video #1 & Beyond)

1. **Expand Vehicle & Walker Fleet Library:** Add vintage delivery vans, classic taxis, holiday buses, horse-drawn carriages, and multi-frame painterly sidewalk walker sprites (`engine/perspective_renderer.py` already supports arbitrary vehicle + sidewalk walker lanes).
2. **Brighter Shining House & Tree Lights:** Tune per-window golden candlelight bloom + crisp Christmas tree star-glint presets for 65" 4K Smart TV viewing.
3. **Full 1-Hour Video #1 Release:** Generate ~20 unique 3-minute instrumental vintage jazz tracks via Vertex AI audio generation, master to `-15 LUFS`, and render the first 1-hour 4K MP4 + 9:16 YouTube Short.
4. **Evergreen Year-Round Themes:** Add rainy Parisian jazz café, autumn Vermont bookshop, spring Kyoto canal, and snowy alpine cabin templates + weather presets (rain, autumn leaves, petals).
