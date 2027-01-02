# Visual Pipeline: Paintings, Locked-Camera Loops & Framing

## 1. Reference-Guided Native `4K` 16:9 Paintings & Targeted Edits (`atelier painting`, `atelier edit`)

- Generates edge-to-edge full-bleed **native `4K`** (`--size 4K` default → `~5504×3072` / 16.9 MP; `1K` and `2K` remain optional) 16:9 artwork in **any art style** (handmade gouache on cotton-rag paper, oil impasto, watercolor, folk art, woodblock print, ink wash, storybook illustration, etc.), scaled as a **~6-foot (75"–85") physical wall canvas** so brushwork and substrate tooth look realistic on large Smart TVs.
- Accepts 0 to 4 `--ref` images (strictly abstract pure-material swatches and/or downloaded transparent assets from `Atelier/Library/`); `--ref` images are automatically downscaled to max `1024px` JPEG/PNG so style swatches never transmit multi-megabyte raw payloads.
- Use `atelier edit --size 4K --image ... --instructions "..." --out ...` for targeted Frame-0 cleanup (preserving up to `4096px` source input and outputting native `4K`) while preserving exact composition, physical paper/canvas grain, and brushwork.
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

**True video models only & two-stage `1080p` proof → `4K` final workflow:**
- Low-res `720p` drafts are disabled (`--resolution` accepts `1080p` or `4k`).
- **Stage 2a (`1080p` motion proof):** Run a full-duration `15s` pass at `1080p` (`--backend kling --resolution 1080p`, ~\$0.235/s → ~\$3.53) to validate Frame 0, locked camera, lanes, and pacing before committing `4K` spend.
- **Stage 2b (`4K` final master):** Once the owner approves the `1080p` proof (or chooses to skip straight to `4K`), run `--resolution 4k` (~\$0.549/s → ~\$8.24 for 15s) using the proven 4K Frame 0 + motion prompt, run full frame inspection on the `4K` clip, and export in native `4K`. (`--backend seedance`, `--backend omni`, and `--backend veo` remain available as alternatives.)
- No procedural visual post-processing hacks (`atelier lock-background` and procedural star/snow compositors have been removed). Only raw video pixels from true video models are shipped, plus standard FFmpeg `-an` / `-c:v copy` / `xfade` muxing and optional `--slim-frame` when requested.
- **`--mode first-last` (default for clear skies/pass-through/fireworks, 15s sweet spot):** Pins both the first frame and last frame to the approved 16:9 Frame-0 painting for a native seamless loop (or pass `--last-image` for `A → B` transitions).
  - **Continuous one-way walking loops:** Keep walking lanes clear in Frame 0 (bake only naturally stationary seated/window figures into the base painting; clear mid-stride walkers with `atelier edit` if needed), then direct 1–2 depth-separated one-way pass-through lanes that enter from off-screen and exit off-screen before the clip ends.
- **`--mode crossfade` (required for active full-frame snow/rain):** Pins only the first frame (keeping painted snow/rain intact in `scene.png`), then runs `atelier.video.build_crossfade_loop` (FFmpeg `xfade=transition=fade`) to blend the tail smoothly into the head.

## 4. Mandatory Visual Inspection Gate (`atelier inspect-frames`)

Before muxing long-form exports or uploading to Google Drive, extract evenly-spaced frames (including start and end frames) and a `contact_sheet.png`:

```bash
atelier inspect-frames --input workspace/<ep>/loop.mp4 --out-dir workspace/<ep>/frames --count 6
```

Inspect `contact_sheet.png`, zoomed character crops, and individual first/last frames to confirm zero camera drift, zero wall vibration, zero morphing, and a clean loop seam. If any defect appears, stop immediately, check `workspace/<ep>/spend.json`, and diagnose before running another video roll.

## 5. Optional ~3% Slim Gilded Frame (`atelier apply-frame`)

- **Default:** Frameless full-bleed 16:9.
- **Optional:** `--slim-frame` (or `atelier apply-frame`) overlays a sleek ~3% antique gold beveled frame with an asymmetric inner gallery drop shadow once onto the short loop before stream-copy muxing.
