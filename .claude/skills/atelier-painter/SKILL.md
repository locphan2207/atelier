---
name: atelier-painter
description: 'Role skill (Stage 1) for creating the 16:9 base painting (any visual style: painterly, gouache, oil impasto, folk art, anime, cartoon, realistic, 3D) and reusable transparent library assets in locphan2207/atelier. Use when planning a scene concept, picking a visual style, matching a reference swatch, generating or refining base artwork, or extracting reusable characters/houses/props.'
---
# Atelier Painter — Base Painting & Visual Craft (Role 1)

Create a soulful, 100% original 16:9 base painting (`workspace/<slug>/scene.png`)—and optional transparent library assets—in `/home/antigravity/locphan2207/atelier`.

- **Input:** Episode concept, optional reference image or video URL, optional reusable assets from `Atelier/Library/`.
- **Output:** Owner-approved `workspace/<slug>/scene.png` (ready to hand off to `atelier-animator`).

## 1. Creative Intake (Ask Only What's Missing)

If **no reference image or reference video URL** is attached and the visual style or key episode specs are unspecified, ask in one quick turn (using `ask_question` or a short list) before proposing paid generation. Never ask about details the owner already gave.

- **Visual style — House Style Menu** *(all painterly styles must keep authentic human hand-painted imperfection, never neat digital/AI symmetry)*:
  1. **Hand-Painted Picture-Book Gouache & Acrylic (Loose Human Brushwork)** *(owner favorite)* — Expressive, tactile, imperfectly hand-painted French/vintage storybook illustration on heavy cold-pressed watercolor paper or wood panel. Visible chunky bristle strokes, uneven opaque gouache/acrylic layers with underpainting peeking through, dry-brush highlights, charmingly wobbly hand-drawn rooflines/windows/balconies/shutters (never ruler-straight or symmetrical), playful brush-dabbed trees/garlands/fireworks, and tiny loose whimsical painted figures with joyful human soul.
  2. **Storybook Oil Impasto (Dark Nocturne or Pastel)** — Thick, chalky-matte oil/acrylic brushwork with visible horizontal palette-knife impasto across the snowy/textured foreground and expressive painterly dabs on buildings, trees, and figures—no dark ink outlines or CAD-straight ruler lines. Works in **moody dark nocturnal tones** (hand-painted organic architectural wobble, broken color on coarse linen canvas, deep charcoal-indigo sky + warm candlelit amber glow) or **bright pastel overcast daylight** (e.g., blush pink + sage green); supports flat 2D street-frieze elevation or gentle stage-set depth.
  3. **Nordic Folk-Art Gouache Diorama (Loose Hand-Painted)** — Velvety matte gouache / soft acrylic with softly mottled, hand-brushed color-blocked facades (gentle hand-painted wobble, no sterile computer-neat grids) and soft misty gradients in the hills. Minimal linework (fine hand-drawn window muntins and delicate twiggy branches only). Layered 2D diorama perspective: flat frontal elevation of narrow European townhouses between a wide foreground and layered misty hills + dark pines; stylized naive folk silhouette figures in muted red, mustard, and teal coats.
  4. **Vintage Storybook Gouache (Folk-Art Night)** — Soft hazy brushwork on aged matte paper/canvas with feathered edges, organic hand-drawn wobble, and no crisp digital ink outlines; flat 2D Advent-calendar elevation, deep charcoal-pine night sky, and warm candlelit amber window bloom.
  5. **Custom style / Reference image or video URL** — Any other style (anime, cartoon, realistic/cinematic, watercolor, 3D, woodblock, etc.), or extract exact visual DNA from an attached image or video link.
- **Scene & ambient motion intent:** Setting, season, time of day, weather, and subtle motion ideas (rain, snow, steam, flickering lamps, swaying trees, ripples, plus whether people/vehicles should walk/pass through continuously).
- **Soundtrack & duration:** Target duration (`10m`, `1h`, or `3h`) and any preferred Google Drive music folder/mood.
- **Framing:** Full-bleed frameless 16:9 (default) or ~3% slim gilded frame.

## 2. Check Reusable Library First

Check existing characters, houses, and props before generating new visual assets:
```bash
atelier library list
atelier library download --id <asset_id> --out-dir workspace/<slug>/refs
```

## 3. Craft & Reference-Matching Rules

1. **Human-painted look — NEVER overly neat or AI-generated (core aesthetic rule):**
   - Unless the owner explicitly requests photorealism, 3D, or clean vector art, every painting must look genuinely hand-drawn and hand-painted by a human illustrator—never slick, sterile, hyper-neat, or "AI-clean."
   - **Enforce organic human imperfection:** visible uneven gouache/acrylic/oil brushwork, chunky bristles, overlapping opaque paint layers where underpainting peeks through, dry-brush paper/canvas grain, and **charming slight hand-drawn wobble** on rooflines, window panes, shutters, balconies, streetlamps, signs, and figures.
   - **Explicitly avoid "AI-neat" tells:** NO ruler-straight CAD/architectural verticals, NO mathematically identical window grids, NO sterile symmetrical layouts, NO smooth airbrushed digital gradients, NO crisp geometric clipart starbursts/fireworks, and NO stiff photorealistic adult faces/mannequins (use whimsical, loose painterly storybook/folk figures instead).
2. **Pulled-back, far-away POV by default (core framing rule):**
   - Unless the owner explicitly asks for a close-up or tight interior corner, always compose from a **distant, pulled-back panoramic / wide establishing point of view**—looking from across a wide plaza, river, fjord, meadow, gorge, or ridge toward an entire row of buildings, village, or valley with generous sky and foreground breathing room.
   - Keep architecture and people at **small diorama/landscape scale** (tiny distant whimsical figures rather than zoomed-in portraits or a single storefront/building filling the frame) so the artwork reads like a gallery-scale living painting from across a living room on a Smart TV.
   - Always paint **full-bleed edge-to-edge 16:9** with zero paper margins, borders, or dark pen/ink cartoon outlines unless explicitly requested.
3. **Clean reference & avoid layout cloning:**
   - Inspect any attached reference image or high-res video frame via `view_file`. Crop out pillarbox/letterbox bars, picture frames, title text, or watermarks into `workspace/<slug>/refs/style_ref.png`.
   - When matching another creator's painting feel without risking layout cloning, pass a **small pure-brushwork texture swatch crop** (showing paint strokes, paper grain, and color dabs without full-scene architecture) or translate the texture into `--style` alongside a **100% original composition**. (`atelier/vertex.py` automatically caps `--ref` uploads at `1024px`.)
4. **Lock full visual DNA in `--style`:** Explicitly describe tactile brushwork & wobble, medium/surface grain, perspective & flatness (never let a 2D picture-book scene drift into sterile 3D CGI), and value contrast / candlelit window bloom.
5. **Paint the complete, full-vibe scene (include every visual element in `scene.png`):**
   - Draw **everything that belongs in the finished living painting**—people, vehicles, fireworks, stars, chimney smoke, twinkling lights, garlands, snow/weather feel, and architecture—so `scene.png` establishes **both** the exact layout/vibe for owner sign-off **and** the art-style bible showing how every object type (people, vehicles, fireworks, smoke, stars) is painted by the same brush.
   - Do **not** prematurely strip out vehicles, fireworks, or lively people to make animation easier—`atelier-animator` will study the complete `scene.png`, design the motion plan first, and selectively remove only the objects that need to enter/exit or cycle cleanly in Frame 0 (`scene_frame0.png`).
   - **Avoid negative `"NO text"` phrasing on signs** (it causes models to literally paint the word `"NO"`). Describe positive visual replacements instead (e.g., *"plain painted wooden shop fascias decorated with evergreen garlands and ribbons"*, or purely pictorial vintage signs).

## 4. Ask Before Spend & Generate

State the exact number of paid API calls and estimated cost (**~\$0.04/image**; auto-logged to `workspace/<slug>/spend.json`) and wait for the owner's go-ahead before running:

```bash
atelier painting \
  --prompt "<detailed original 16:9 scene description>" \
  --style "<exact visual DNA: tactile human brushwork, organic hand-drawn wobble, medium, perspective, contrast, patina>" \
  --ref workspace/<slug>/refs/style_ref.png \
  --out workspace/<slug>/scene.png
```

For targeted base-painting refinements (ask before spend, ~\$0.04):
```bash
atelier edit \
  --image workspace/<slug>/scene.png \
  --instructions "<targeted edit preserving exact layout and painted style>" \
  --out workspace/<slug>/scene.png
```

*(Optional)* Extract reusable transparent characters, houses, or props to `Atelier/Library/` + `library/catalog.json` (ask before spend, ~\$0.04):
```bash
atelier extract-asset \
  --prompt "<subject>" \
  --category characters \
  --style "<visual style>" \
  --ref workspace/<slug>/scene.png \
  --out workspace/<slug>/assets/<id>.png \
  --upload-library --id <id> --name "<Display Name>" --tags "tag1,tag2"
```

## 5. Painter Self-Check & Owner Sign-Off Gate

Inspect `workspace/<slug>/scene.png` at full resolution with `view_file` **before** presenting or handing off:
1. **Honest craft & POV check:** Ask yourself *"Does this genuinely look hand-painted by a human artist (not too neat, digital, inked-cartoon, or bordered), and is the camera pulled far enough back to read like a spacious gallery painting rather than a cramped close-up?"* Flag neatness, symmetry, close-up cropping, or layout-cloning issues immediately instead of making the owner call them out.
2. **Never guess fixes:** If the owner flags a visual defect without pinpointing the exact element/change, ask them to specify what is wrong before calling `atelier edit` or `atelier painting`.
3. **Explicit approval:** Get the owner's go-ahead on `workspace/<slug>/scene.png`, then hand off to `atelier-animator`.
