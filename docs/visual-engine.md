# Visual Pipeline: Paintings, Locked-Camera Loops & Framing

## 1. Reference-Guided 16:9 Paintings (`atelier painting`)

- Generates edge-to-edge full-bleed 16:9 artwork in **any art style** (oil impasto, watercolor, gouache, folk art, woodblock print, ink wash, storybook illustration, etc.).
- Accepts 0 to 4 `--ref` images (style references and/or downloaded transparent assets from `Atelier/Library/`).
- Strictly prohibits white borders, picture frames, text, and watermarks in the base painting.

## 2. Reusable Transparent Assets (`atelier extract-asset`)

- Either generates an isolated character, house, or prop on a `#00FF00` backdrop or takes an existing `--input` image.
- Runs 2x-downsampled border flood-fill chroma extraction + green despill (`atelier/assets.py`), keeping interior greens (pine trees, wreaths, emerald coats) intact and tightly cropping the RGBA output.
- Passing `--upload-library` uploads the transparent PNG to `Atelier/Library/<Category>/` and indexes it in `library/catalog.json`.

## 3. Locked-Camera Living-Painting Loops (`atelier veo-loop`)

Every video generation prompt automatically prepends strict tripod-lock guardrails:
- Zero pan, zero zoom, zero tilt, zero dolly, zero camera shake.
- Exact preservation of brushwork, architecture, and painterly texture.
- Subtle, calm ambient living-painting motion only (drifting snow, gentle ripples, rising chimney smoke, warm flickering windows, soft swaying foliage).

Two seamless loop modes are supported:
- **`--mode first-last` (default):** Pins both the first frame and last frame to the approved 16:9 painting for a native seamless loop.
- **`--mode crossfade`:** Pins only the first frame, then runs `atelier.video.build_crossfade_loop` (FFmpeg `xfade=transition=fade`) to blend the tail smoothly into the head.

## 4. Mandatory Visual Inspection Gate (`atelier inspect-frames`)

Before muxing long-form exports or uploading to Google Drive, extract evenly-spaced frames (including start and end frames) and a `contact_sheet.png`:

```bash
atelier inspect-frames --input workspace/<ep>/loop.mp4 --out-dir workspace/<ep>/frames --count 6
```

Inspect `contact_sheet.png` (and individual first/last frames) to confirm zero camera drift, zero morphing, and a clean loop seam.

## 5. Optional ~3% Slim Gilded Frame (`atelier apply-frame`)

- **Default:** Frameless full-bleed 16:9.
- **Optional:** `--slim-frame` (or `atelier apply-frame`) overlays a sleek ~3% antique gold beveled frame with an asymmetric inner gallery drop shadow once onto the short loop before stream-copy muxing.
