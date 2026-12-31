# Visual Pipeline: Paintings, Locked-Camera Loops & Framing

## 1. Reference-Guided 16:9 Paintings & Targeted Edits (`atelier painting`, `atelier edit`)

- Generates edge-to-edge full-bleed 16:9 artwork in **any art style** (oil impasto, watercolor, gouache, folk art, woodblock print, ink wash, storybook illustration, etc.).
- Accepts 0 to 4 `--ref` images (style references and/or downloaded transparent assets from `Atelier/Library/`); `--ref` images are automatically downscaled to max `1024px` JPEG/PNG so style swatches never transmit multi-megabyte raw payloads.
- Use `atelier edit --image ... --instructions "..." --out ...` for targeted Frame-0 cleanup (such as clearing mid-stride walkers or static fireworks) while preserving exact composition and brushwork.
- Strictly prohibits white borders, picture frames, text, and watermarks in the base painting.

## 2. Reusable Transparent Assets (`atelier extract-asset`)

- Either generates an isolated character, house, or prop on a `#00FF00` backdrop or takes an existing `--input` image.
- Runs 2x-downsampled border flood-fill chroma extraction + green despill (`atelier/assets.py`), keeping interior greens (pine trees, wreaths, emerald coats) intact and tightly cropping the RGBA output.
- Passing `--upload-library` uploads the transparent PNG to `Atelier/Library/<Category>/` and indexes it in `library/catalog.json`.

## 3. Locked-Camera Full-Resolution Living-Painting Loops (`atelier animate` / `atelier veo-loop`)

Every video generation prompt automatically prepends strict single-shot, tripod-lock guardrails:
- Single continuous unbroken shot, zero scene cuts, zero pan, zero zoom, zero tilt, zero dolly, and zero camera drift.
- Exact preservation of brushwork, paper/canvas grain, architecture, and color palette.
- Frozen architecture and ground surfaces with natural, calm living-painting motion (people, animals, vehicles, steam, chimney smoke, drifting weather, warm lights).

**True video models only & single full-length 1080p pass:**
- Low-res `720p` drafts are disabled (`--resolution` accepts `1080p` default or `4k`). Go straight to the single full-duration `1080p` raw output from the default `fal.ai` backend (`--backend kling`, 15s sweet spot, ~\$0.235/s → ~\$3.53; `--backend seedance`, `--backend omni`, and `--backend veo` remain available as alternatives).
- No procedural visual post-processing hacks (`atelier lock-background` and procedural star/snow compositors have been removed). Only raw video pixels from true video models are shipped, plus standard FFmpeg `-an` / `-c:v copy` muxing and optional `--slim-frame` when requested.
- **`--mode first-last` (default, 15s sweet spot):** Pins both the first frame and last frame to the approved 16:9 Frame-0 painting for a native seamless loop (or pass `--last-image` for `A → B` transitions).
  - **Continuous one-way walking loops:** Keep walking lanes clear in Frame 0 (bake only naturally stationary seated/window figures into the base painting; clear mid-stride walkers with `atelier edit` if needed), then direct 1–2 depth-separated one-way pass-through lanes that enter from off-screen and exit off-screen before the clip ends.
- **`--mode crossfade`:** Pins only the first frame, then runs `atelier.video.build_crossfade_loop` (FFmpeg `xfade=transition=fade`) to blend the tail smoothly into the head.

## 4. Mandatory Visual Inspection Gate (`atelier inspect-frames`)

Before muxing long-form exports or uploading to Google Drive, extract evenly-spaced frames (including start and end frames) and a `contact_sheet.png`:

```bash
atelier inspect-frames --input workspace/<ep>/loop.mp4 --out-dir workspace/<ep>/frames --count 6
```

Inspect `contact_sheet.png`, zoomed character crops, and individual first/last frames to confirm zero camera drift, zero wall vibration, zero morphing, and a clean loop seam. If any defect appears, stop immediately, check `workspace/<ep>/spend.json`, and diagnose before running another video roll.

## 5. Optional ~3% Slim Gilded Frame (`atelier apply-frame`)

- **Default:** Frameless full-bleed 16:9.
- **Optional:** `--slim-frame` (or `atelier apply-frame`) overlays a sleek ~3% antique gold beveled frame with an asymmetric inner gallery drop shadow once onto the short loop before stream-copy muxing.
