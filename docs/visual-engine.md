# Visual Pipeline: Paintings, Locked-Camera Loops & Framing

## 1. Reference-Guided 16:9 Paintings (`atelier painting`)

- Generates edge-to-edge full-bleed 16:9 artwork in **any art style** (oil impasto, watercolor, gouache, folk art, woodblock print, ink wash, storybook illustration, etc.).
- Accepts 0 to 4 `--ref` images (style references and/or downloaded transparent assets from `Atelier/Library/`).
- Strictly prohibits white borders, picture frames, text, and watermarks in the base painting.

## 2. Reusable Transparent Assets (`atelier extract-asset`)

- Either generates an isolated character, house, or prop on a `#00FF00` backdrop or takes an existing `--input` image.
- Runs 2x-downsampled border flood-fill chroma extraction + green despill (`atelier/assets.py`), keeping interior greens (pine trees, wreaths, emerald coats) intact and tightly cropping the RGBA output.
- Passing `--upload-library` uploads the transparent PNG to `Atelier/Library/<Category>/` and indexes it in `library/catalog.json`.

## 3. Locked-Camera Living-Painting Loops (`atelier animate` / `atelier veo-loop`)

Every video generation prompt automatically prepends strict single-shot, tripod-lock guardrails:
- Single continuous unbroken shot, zero scene cuts, zero pan, zero zoom, zero tilt, zero dolly, and zero camera drift.
- Exact preservation of brushwork, paper/canvas grain, architecture, and color palette.
- Frozen architecture and ground surfaces with natural, calm living-painting motion (people, animals, vehicles, steam, chimney smoke, drifting weather, warm lights).

Two seamless loop modes are supported on the default Vertex AI Interactions video backend (~\$0.10/s at 1080p; `--backend veo` remains available as a legacy fallback):
- **`--mode first-last` (default, 3–10s):** Pins both the first frame and last frame to the approved 16:9 painting for a native seamless loop (or pass `--last-image` for `A → B` transitions).
- **`--mode crossfade` (3–15s):** Pins only the first frame, then runs `atelier.video.build_crossfade_loop` (FFmpeg `xfade=transition=fade`) to blend the tail smoothly into the head.

### Automatic Static Clean-Plate Lock-Off (`atelier lock-background`)

Enabled by default on `atelier animate` (opt out with `--no-lock-background`), and also callable standalone via `atelier lock-background`:
1. **Quarter-res ECC affine alignment** removes per-frame micro-pan, micro-zoom, and upsampler horizontal shake.
2. **Per-frame exposure normalization** eliminates single-frame brightness/color flicker dips.
3. **Frequency-matched crisp clean plate** combines the uncompressed original painting's high-frequency brushwork with the video's low-frequency tone.
4. **Low-frequency motion-energy mask** cancels static wall/window shimmer while keeping animated characters, thin details (such as leashes), vehicles, steam, and rising smoke smoothly composited over the rock-solid background.

## 4. Mandatory Visual Inspection Gate (`atelier inspect-frames`)

Before muxing long-form exports or uploading to Google Drive, extract evenly-spaced frames (including start and end frames) and a `contact_sheet.png` (and pass `--mask-debug` to inspect active motion regions):

```bash
atelier inspect-frames --input workspace/<ep>/loop.mp4 --out-dir workspace/<ep>/frames --count 6
```

Inspect `contact_sheet.png`, zoomed character crops, and individual first/last frames to confirm zero camera drift, zero wall vibration, zero morphing, and a clean loop seam.

## 5. Optional ~3% Slim Gilded Frame (`atelier apply-frame`)

- **Default:** Frameless full-bleed 16:9.
- **Optional:** `--slim-frame` (or `atelier apply-frame`) overlays a sleek ~3% antique gold beveled frame with an asymmetric inner gallery drop shadow once onto the short loop before stream-copy muxing.
