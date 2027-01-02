---
name: atelier-painter
description: 'Role skill (Stage 1) for creating native 4K 16:9 base paintings scaled for 75"-85" Smart TVs (any visual style: handmade gouache, oil impasto, folk art, anime, cartoon, realistic, 3D) and reusable transparent library assets in locphan2207/atelier. Use when planning a scene concept, picking a visual style, matching a reference swatch, generating or refining base artwork, or extracting reusable characters/houses/props.'
---
# Atelier Painter — Base Painting & Visual Craft (Role 1)

Create a soulful, 100% original **native 4K** 16:9 base painting (`workspace/<slug>/scene.png`, default `--size 4K` → `~5504×3072` / 16.9 MP)—and optional transparent library assets—in `/home/antigravity/locphan2207/atelier`, painted at **75"–85" (~6-foot / 185×105 cm) physical wall-canvas scale** so brushwork and surface grain look like a real framed painting on big living-room TVs.

- **Input:** Episode concept, optional reference image or video URL, optional reusable assets from `Atelier/Library/`.
- **Output:** Owner-approved native 4K `workspace/<slug>/scene.png` (ready to hand off to `atelier-animator`).

## 1. Creative Intake (Ask Only What's Missing)

If **no reference image or reference video URL** is attached and the visual style or key episode specs are unspecified, ask in one quick turn (using `ask_question` or a short list) before proposing paid generation. Never ask about details the owner already gave.

- **Visual style — House Style Menu** *(all painterly styles must look genuinely handmade on real physical media at ~6-foot / 75"–85" canvas scale—never smooth iPad/Procreate digital fills, never CAD symmetry)*:
  1. **Hand-Painted Picture-Book Gouache & Acrylic (Loose Human Brushwork)** *(owner favorite)* — Expressive, tactile, imperfectly hand-painted French/vintage storybook illustration on heavy cold-pressed watercolor paper or gessoed wood panel, scaled to a ~6-foot (75"–85") physical canvas so strokes feel authentic rather than oversized poster smears. Visible bristle texture, uneven opaque gouache/acrylic layers with underpainting peeking through, dry-brush highlights, charmingly wobbly hand-drawn rooflines/windows/balconies/shutters (never ruler-straight or symmetrical), playful brush-dabbed trees/garlands, and tiny loose whimsical painted figures with joyful human soul.
  2. **Storybook Oil Impasto (Dark Nocturne or Pastel)** — Chalky-matte oil/acrylic brushwork on raw gessoed linen canvas scaled to a ~6-foot wall painting: thousands of fine-to-medium bristle strokes with crisp palette-knife impasto ridges reserved for foreground snow/water texture, lamp halos, and edge catch-lights (never giant smeared putty blobs, no dark ink outlines or CAD-straight ruler lines). Works in **moody dark nocturnal tones** (hand-painted organic architectural wobble, broken color on linen weave, deep charcoal-indigo sky + warm candlelit amber glow) or **bright pastel overcast daylight** (e.g., blush pink + sage green); supports flat 2D street-frieze elevation or gentle stage-set depth.
  3. **Nordic Folk-Art Gouache Diorama (Loose Hand-Painted)** — Velvety matte gouache / soft acrylic on tactile cotton paper/board with softly mottled, hand-brushed color-blocked facades (gentle hand-painted wobble, no sterile computer-neat grids) and soft misty gradients in the hills. Minimal brushwork line accents (hand-brushed window muntins and twiggy branches only). Layered 2D diorama perspective: flat frontal elevation of narrow townhouses between a wide foreground and layered misty hills + dark pines; stylized naive folk silhouette figures in muted red, mustard, and teal coats.
  4. **Vintage Storybook Gouache (Folk-Art Night)** — Soft hazy brushwork on aged matte cotton paper/canvas with feathered paint edges, organic hand-drawn wobble, and no crisp digital ink outlines; flat 2D Advent-calendar elevation, deep charcoal-pine night sky, and warm candlelit amber window bloom.
  5. **Handmade Naive Gouache on Cotton-Rag Paper (Folk-Editorial Cutaway)** — Overhead studio scan of a real physical handmade naive folk-art gouache painting executed manually with worn bristle and tiny pointed sable brushes (`#00–#2`) on heavy, rough, fibrous handmade cotton-rag paper, scaled as a ~6-foot (75"–85") physical artwork. Location- and season-agnostic (works for any city, town, canal, or season—Paris, New York, Tokyo, Amsterdam, London, winter/autumn/spring/summer). **Flattened, charmingly naive 2D theatrical frontal elevation** (never rigid symmetrical 1-point 3D vanishing-point corridors): crooked, leaning, mismatched pastel facades in dusty vintage muted pigments (blush rose, coral-peach, faded ochre, cream, muted sage, terracotta, dusty periwinkle) opening off-center down a narrow side street toward a moody atmospheric backdrop/skyline under a scumbled dry-brushed sky. Raw fibrous cotton-rag paper tooth, dry-brush skips, blotchy uneven matte paint layers, and soft feathered paint edges run **uniformly across EVERY surface**—sky, walls, windows, street, and warm chalky off-white ground/snow (never sterile `#FFFFFF` digital white, never sharp cutout edges, never black comic outlines). Irregular hand-measured glowing butter-yellow cutaway windows filled with tiny naive 4–5-stroke brush-dabbed life vignettes.
  6. **Custom style / Reference image or video URL** — Any other style (anime, cartoon, realistic/cinematic, watercolor, 3D, woodblock, etc.), or extract exact visual DNA from an attached image or video link.
- **Scene & ambient motion intent:** Setting, season, time of day, weather, and subtle motion ideas (rain, snow, steam, flickering lamps, swaying trees, ripples, plus whether people/vehicles should walk/pass through continuously).
- **Soundtrack & duration:** Target duration (`10m`, `1h`, or `3h`) and any preferred Google Drive music folder/mood.
- **Framing:** Full-bleed frameless 16:9 (default) or ~3% slim gilded frame.

## 2. Check Reusable Library First

Check existing characters, houses, props, and material swatches before generating new visual assets:
```bash
atelier library list
atelier library download --id <asset_id> --out-dir workspace/<slug>/refs
```

## 3. Craft, Physical Scale & Reference-Matching Rules

1. **Physical 75"–85" (~6-foot / 185×105 cm) wall-canvas scale & realistic varied brush/pen sizing (core resolution & brushstroke rule):**
   - Always generate base paintings at **native `4K`** (`--size 4K` default → `~5504×3072`) and treat the 16:9 artwork as a **~6-foot-wide (75"–85" diagonal) physical painting** so brush marks, pen lines, and paper/canvas texture feel physically real on 65", 75", 85", and 98" TVs rather than magnified picture-book blobs.
   - **Natural brush-size variation (NEVER one uniform stroke size everywhere):** A real painter on a ~6-foot canvas naturally switches between broader, medium, and tiny brushes across the same piece—do **not** lock every stroke to a single width. The rule is simply that **every brush/pen size must make physical sense at 75"–85" screen scale**:
     - *Opaque Gouache / Acrylic / Folk Art:* Broader worn bristle/flat brushes for open skies, hills, and snow sweeps (`#6`–`#12`, ~12–25 mm on a 6-foot canvas), medium brushes (`#2`–`#6`, ~6–12 mm) for walls, foliage clusters, and roofs, and tiny pointed sable brushes (`#00`–`#2`, ~2–4 mm) for bricks, cornices, mullions, twigs, and tiny figures—never blown-up smears that look like a small 8×10" page magnified 6×.
     - *Oil Impasto:* Varied `#2`–`#12` hog-bristle strokes across the 6-foot linen canvas (broader in sky/slopes, medium in trees/chalets, `#00`–`#2` sable in micro-details), reserving crisp, realistically scaled palette-knife ridges strictly for edge highlights (snow crests, lamp halos, foliage rims)—never huge frosting-like putty blobs.
     - *Watercolor / Ink Wash:* Large-format archival sheet / folding-screen (*byōbu*) scale—varied broad atmospheric washes alongside fine pigment granulation and crisp wet-on-dry edges rather than magnified postcard blooms.
     - *Pen, Ink, Woodblock, or Line-Based Styles (when linework is requested):* Varied physical nib/brush weights (`0.2–0.8 mm` crow-quill / fineliner / sumi brush relative to a 6-foot sheet—heavier for foreground accents, finer for distant details) so linework stays physically natural rather than bloating into chunky felt-tip marker outlines on an 85" screen.
     - *Sweet-spot lower bound (never microscopic hairlines):* Keep brushwork clearly tactile—never shrink marks down to invisible 1 px dust that disappears into a flat digital look from 8–10 ft on a 65" TV or shimmers under 4K video compression.
   - **Realistic wall scale NEVER means smooth, digital, or straight:** Do **NOT** use softening words like *"delicate"*, *"clean"*, *"smooth"*, or *"finely proportioned"* to achieve 75"–85" scale—they push the model straight into slick iPad/Procreate digital fills and ruler-straight CAD symmetry. Keep 100% raw freehand crookedness, dry-brush skips, uneven pigment opacity, and tactile brush/paper grain, just painted with physically realistic varied brushes/nibs across the full canvas.
   - **NEVER write `"framed gallery painting"` or `"hung on a wall"` in `--style`:** That causes the model to paint a literal white plaster gallery wall border and drop shadow around the artwork. Describe only the **edge-to-edge full-bleed painted surface across a 6-foot-wide (185×105 cm) physical canvas/paper**.
2. **True physical handmade materiality — NEVER digital/Procreate or AI-neat (core aesthetic rule):**
   - Unless the owner explicitly requests photorealism, 3D, or clean vector art, every painting must look like an **overhead studio scan of a real physical handmade painting** executed manually by a human artist—never slick, sterile, digital iPad/Procreate, or "AI-clean."
   - **Uniform physical substrate across EVERY surface:** Explicitly specify the real physical medium and substrate (e.g., heavy rough fibrous handmade cotton-rag paper, raw gessoed linen canvas) and make sure the paper tooth/weave, dry-brush skips, blotchy matte pigment opacity, and soft feathered paint edges run **uniformly through the sky, foreground walls, windows, street, AND ground/snow** (use warm chalky off-white/pale-ice-blue gouache over toothy paper—never sterile `#FFFFFF` digital white and never crisp digital cutouts pasted over a textured sky).
   - **Match the true physical medium (never mix pen-and-ink watercolor with opaque gouache/acrylic):** For paint-only opaque gouache/acrylic styles, **avoid** words like *"ink"*, *"pen"*, *"colored-pencil"*, *"linework"*, *"sketchy"*, *"watercolor"*, or *"editorial illustration"*—they trigger a black-pen-outlined coloring-book or *ligne claire* comic look. Describe pure paint-over-paint strokes made with worn bristle and tiny pointed sable brushes (`#00–#2`).
   - **Enforce organic human imperfection & naive flatness:** Charming crooked hand-painted wobble on leaning building edges, uneven rooflines, non-identical hand-measured windows, wobbly mullions, casual hand-brushed awnings/railings/water towers. For storybook/folk cityscapes, prefer **flattened naive 2D frontal elevation** (with an off-center side lane) over rigid symmetrical 1-point 3D vanishing-point corridors and mathematically parallel mechanical grids.
   - **Explicitly avoid "AI-neat" tells:** NO ruler-straight CAD verticals, NO mathematically identical window grids, NO mirror-image street symmetry, NO smooth airbrushed digital gradients, NO crisp geometric clipart starbursts, and NO stiff photorealistic faces/stock-vector silhouettes (use loose quirky 4–5-stroke brush-dabbed folk figures instead).
3. **Pulled-back, far-away POV by default (core framing rule):**
   - Unless the owner explicitly asks for a close-up or tight interior corner, always compose from a **distant, pulled-back panoramic / wide establishing point of view**—looking across a wide square, boulevard, river, fjord, meadow, gorge, or ridge toward an entire row of 6–9 varied buildings, village, or valley with generous sky and foreground breathing room.
   - Keep architecture and people at **small diorama/landscape scale** (tiny distant whimsical figures rather than zoomed-in 4-building portraits) so the artwork reads like a spacious wall painting from across a living room on a Smart TV.
   - Always paint **full-bleed edge-to-edge 16:9** with zero paper margins, borders, or picture frames.
4. **Pure-material `--ref` swatches & anti-cloning hygiene:**
   - Pure text prompts alone often drift back toward smooth digital iPad/Procreate priors. When matching a reference artwork's physical material, crop **1–3 tiny, strictly abstract pure-material swatches** (showing ONLY paper fiber grain, dry-brush sky pigment, or blank mottled wall/brick brushwork) and pass them via `--ref` alongside a **100% original composition** (`atelier/vertex.py` caps `--ref` uploads at `1024px`).
   - **Strict swatch hygiene (zero cloning / zero bias):** NEVER include recognizable window figures/poses, street-corner landmarks/layouts, or seasonal holiday objects (like a Christmas tree or wreath) inside reusable style swatches—models will directly clone recognizable poses, street corners, or holiday trees into unrelated scenes. Always visually inspect every swatch via `view_file` before passing it.
5. **Paint the complete, full-vibe scene & avoid text triggers:**
   - Draw **everything that belongs in the finished living painting**—people, vehicles, fireworks, stars, chimney smoke, twinkling lights, weather feel, and architecture—so `scene.png` locks **both** layout/vibe for owner sign-off **and** the art-style bible for `atelier-animator` (do not prematurely strip out moving objects).
   - **Never use negative `"NO text"` phrasing or unnecessary commercial shop nouns (`"bakery"`, `"patisserie"`, `"bookshop"`) when you want text-free storefronts:** Negative `"NO text"` can cause literal `"NO"` text, and shop-type nouns trigger garbled shopfront glass lettering. Describe purely visual storefronts instead (e.g., *"plain painted wooden shop fascias with warm glowing window displays of golden pastries, colorful stacked books, or potted greenery"*).

## 4. Ask Before Spend & Generate (`--size 4K` + `--inspect-dir` Default)

`atelier painting --size 4K` automatically appends a 6-foot (75"–85") physical brush/stroke scale guardrail inside `atelier/vertex.py`—pair it with your style-specific brush/nib sizes in `--style` and always pass `--inspect-dir` so four 100% native-pixel `15"×11"` 85"-TV patches are generated immediately for zero-cost QA.

State the exact number of paid API calls, target size (`4K` default), and estimated cost (**~\$0.15/image at `4K`**, ~\$0.10 at `2K`, ~\$0.07 at `1K`; auto-logged to `workspace/<slug>/spend.json`) and wait for the owner's go-ahead before running:

```bash
atelier painting \
  --size 4K \
  --prompt "<detailed original pulled-back 16:9 scene description>" \
  --style "<overhead studio scan of exact physical medium & substrate, explicit brush/nib sizes for a 6-foot 75-85 inch canvas, uniform paper/canvas tooth across every surface, crooked freehand wobble, palette, lighting>" \
  --ref workspace/<slug>/refs/swatch_paper_sky.png \
  --ref workspace/<slug>/refs/swatch_paint_wall.png \
  --out workspace/<slug>/scene.png \
  --inspect-dir workspace/<slug>/paint_qa
```

For targeted base-painting refinements (preserves up to `4096px` input & outputs `4K` by default; ask before spend, **~\$0.15 at `4K`**):
```bash
atelier edit \
  --size 4K \
  --image workspace/<slug>/scene.png \
  --instructions "<targeted edit preserving exact layout, physical paper tooth, and painted style>" \
  --out workspace/<slug>/scene.png \
  --inspect-dir workspace/<slug>/paint_qa
```

- **Upgrading an older 1K painting with oversized strokes to `4K` while keeping its exact layout locked:** Do **NOT** pass crisp giant-stroke pixels straight into `atelier edit` (it will just 4K-sharpen the existing giant slabs). First dissolve the oversized stroke ridges with a soft `GaussianBlur(radius=5.5)` underpainting (`workspace/<slug>/refs/layout_guide.png`), verify via `view_file` that the tiny figures and architecture remain clearly positioned while big slabs are smoothed out, and then run `atelier edit --size 4K --image workspace/<slug>/refs/layout_guide.png` instructing it to repaint the softened underpainting into crisp `#2`–`#8` hog-bristle / `#00`–`#2` sable brushwork on raw canvas/paper.

*(Optional)* Extract reusable transparent characters, houses, or props to `Atelier/Library/` + `library/catalog.json` (ask before spend, ~\$0.04–\$0.07):
```bash
atelier extract-asset \
  --prompt "<subject>" \
  --category characters \
  --style "<visual style>" \
  --ref workspace/<slug>/scene.png \
  --out workspace/<slug>/assets/<id>.png \
  --upload-library --id <id> --name "<Display Name>" --tags "tag1,tag2"
```

## 5. Mandatory Hard Gate: `atelier inspect-painting` (`100%` 85"-TV Crops) & Owner Sign-Off

**Never present a base painting to the owner without inspecting both the full painting AND its 100% native-pixel crops.** If `--inspect-dir` wasn't passed during generation, run the zero-cost QA command first:
```bash
atelier inspect-painting --image workspace/<slug>/scene.png --out-dir workspace/<slug>/paint_qa
```
Then inspect **all** of the following via `view_file`:
- `workspace/<slug>/scene.png` (full 16:9 composition)
- `workspace/<slug>/paint_qa/painting_100pct_sheet.jpg` + individual `crop_01_sky_upper.png` .. `crop_04_foreground.png` (`1200×900` native pixels ≈ a real **`15"×11"` physical patch** standing 3–4 ft from an 85" TV)

Verify **every** criterion honestly before presenting or handing off:
1. **True `4K` resolution:** Output reports `OK (>=4K)` (e.g. `5504×3072`, never silently downgraded to `1K`).
2. **Big-screen physical brush/pen stroke size (HARD CHECK):** Looking at each `1200×900` crop as a real **`15"×11"` patch** on an 85" TV, do all the varied brush and pen/nib sizes (broader strokes for open skies/drifts, medium for forms, fine for micro-details) make physical sense at 6-foot scale—rather than looking like a tiny sketch magnified 6× into giant frosting globs or chunky felt-tip marker lines?
3. **True physical handmade materiality:** Does every surface—sky, walls, foliage, AND warm chalky ground/snow—show authentic physical paper/linen tooth, dry-brush skips, and soft painted edges rather than smooth digital iPad/Procreate fills, a black-pen coloring book, or crisp cutouts?
4. **Framing & hygiene:** Pulled-back panoramic POV, 100% full-bleed edge-to-edge (zero white wall border), asymmetric/crooked (zero rigid 3D CAD symmetry), zero cloned poses, and zero garbled storefront text.
- Flag any defect honestly right away instead of making the owner call it out.
- **Never guess fixes:** If the owner flags a visual defect without pinpointing the exact element/change, ask them to specify what is wrong before calling `atelier edit` or `atelier painting`.
- **Explicit approval:** Get the owner's go-ahead on `workspace/<slug>/scene.png`, then hand off to `atelier-animator`.
