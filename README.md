# Atelier — Living Oil Painting Studio

**Atelier** is a production studio and rendering engine for creating **1–3 hour 1080p/4K ambient "living oil painting" YouTube videos** (plus 9:16 YouTube Shorts)—built to eliminate AI-video physics glitches, mid-street disappearing vehicles, and jarring crossfade seams.

## Core Capabilities
- **1-Point Perspective `1/z` Endless Parade Engine:** Multiple vehicle types (vintage trolleys, 1950s sedans, delivery vans, holiday buses, horse-drawn carriages) emerge tiny from the distant vanishing-point mist, grow naturally larger in true pinhole perspective as they approach, cast perspective-scaled ground shadows & golden headlight glow on the snow, and exit cleanly off the foreground edge—**zero crossfade dissolve, zero collisions, zero disappearing mid-street**.
- **Sidewalk Walkers:** Style-matched painterly strolling couples & families gliding along left/right sidewalk vanishing rays with subtle walking cadence and perspective scaling.
- **Shining Lights & Living Atmosphere:** 16-cluster independent Christmas tree fairy-light twinkle + star glint, warm glowing house/shop windows and pulsing streetlamp halos, curling chimney smoke, and depth-sorted 3-plane falling snow (behind & in front of vehicles and walkers).
- **Optional Slim Gilded Frame:** Full-bleed frameless mode by default, or toggle on a sleek ~3% antique gilded frame with inner gallery drop shadow.
- **1-Hour / 3-Hour Audio Mastering & Fast Export:** Loudness normalization (`-15 LUFS`), smooth 4-second equal-power crossfades, zero-re-encode FFmpeg `-c:v copy` muxing to 1–3 hours in minutes, plus automatic 9:16 YouTube Short and thumbnail export.
- **Interactive Web Studio:** Drag vanishing-point & lane rays directly on the painting, manage vehicle & walker fleets, tune lights and snow, inspect live composited preview frames, and launch background renders.

## Quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cd web && npm install && npm run build && cd ..
uvicorn server.app:app --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000` in your browser. Requires `ffmpeg` / `ffprobe` on `PATH`.

## Documentation
- [AGENTS.md](AGENTS.md) — Agent working guide (shared by `CLAUDE.md` and `GEMINI.md`)
- [docs/architecture.md](docs/architecture.md) — Full system architecture & API contract
- [docs/visual-engine.md](docs/visual-engine.md) — `1/z` perspective math, chroma-keying, lighting, and snow
- [docs/audio-pipeline.md](docs/audio-pipeline.md) — Soundtrack mastering, 1h/3h muxing, and Shorts export
- [docs/status.md](docs/status.md) — Validated demos & production roadmap
