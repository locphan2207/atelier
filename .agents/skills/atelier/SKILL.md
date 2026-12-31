---
name: atelier
description: 'End-to-end chat-first workflow for producing 10m/1h/3h ambient living-scene YouTube episodes (any visual style: anime, cartoon, realistic, painterly, 3D, etc.), SEO metadata, and reusable library assets in locphan2207/atelier. Use when creating a new ambient episode, generating reference-matched 16:9 artwork/scenes, animating locked-camera seamless video loops, extracting reusable transparent assets, mastering -15 LUFS soundtracks, or uploading episodes to Google Drive Atelier/.'
---
# Atelier — Ambient Living Scene Production Workflow

Follow this exact chat-first workflow inside `/home/antigravity/locphan2207/atelier` for every episode—supporting **any visual style** (anime, cartoon, realistic/cinematic, oil painting, watercolor, gouache, 3D, woodblock, etc.).

## Hard Guardrails

1. **Clarify style & specs before generating:** If the owner does not provide a reference image or reference video (or leaves key creative choices unspecified), **always ask which visual style they want** from the House Style Menu below (or invite a reference image/video URL) along with any missing episode specs—using `ask_question` or a short list—before proposing paid generation. Never ask about details the owner already specified.
2. **Always ask before paid AI generation spend (with automatic ledger & hard 1-attempt video stop rule):**
   - Before calling `atelier painting` (~\$0.04/image), `atelier edit` (~\$0.04/image), `atelier extract-asset --prompt` (~\$0.04/image), or `atelier animate` (`atelier veo-loop`), state the exact number of paid API calls **and estimated cost** (Kling 4.0 at 1080p: ~\$0.235/s → **~\$3.53/15s** sweet spot, ~\$4.70/20s, ~\$7.05/30s; Seedance 2.6 Flash at 1080p: ~\$0.41/s; Omni 1.2 Flash: ~\$0.10/s) and wait for the owner's go-ahead.
   - Every paid CLI call automatically logs timestamp, model, parameters, and estimated USD cost into `workspace/<slug>/spend.json` and prints cumulative episode spend.
   - **No low-res or short-clip video drafts:** Never run `720p` (`720p` is disabled in the CLI) or short-clip test drafts—re-rolling at 1080p afterward costs more and 720p hides fine painted detail. Go straight to the single full-duration `1080p` raw pass after Frame 0 passes every check below.
   - **Hard 1-attempt stop rule:** If a video roll has *any* defect, **stop immediately**, read `workspace/<slug>/spend.json`, report cumulative episode spend, and diagnose the defect with the owner. **Never auto-retry video generation.**
3. **True video models only — zero procedural visual hacks:**
   - Ship only raw visual pixels from true video models (`--backend kling` default, or `seedance` / `omni` / `veo`) plus standard FFmpeg `-an` / `-c:v copy` stream muxing and optional `--slim-frame` when explicitly requested.
   - Never apply Python/OpenCV/FFmpeg visual post-processing hacks (no background lock-off masking, no procedural twinkling-star overlays, no procedural composited snowfall layers).
4. **Hard-block AI music generation:**
   - **Never propose, plan, or run AI music generation.** `atelier compose-music` and Vertex AI music generation are permanently removed. All soundtracks must come strictly from the owner's hand-picked music files stored in Google Drive.
5. **Human-painted look — NEVER overly neat or AI-generated (core aesthetic rule):**
   - Unless the owner explicitly requests photorealism, 3D, or clean vector art, **every painting must look genuinely hand-drawn and hand-painted by a human illustrator** — NEVER slick, sterile, hyper-neat, or "AI-clean."
   - **Always enforce organic human imperfection:** visible uneven gouache/acrylic/oil brushwork, chunky bristles, overlapping opaque paint layers where underpainting peeks through, dry-brush paper/canvas grain, and **charming slight hand-drawn wobble** on rooflines, window panes, shutters, balconies, streetlamps, signs, and figures.
   - **Explicitly avoid "AI-neat" tells:** NO ruler-straight CAD/architectural verticals, NO mathematically identical window grids, NO sterile symmetrical layouts, NO smooth airbrushed digital gradients, NO crisp geometric clipart starbursts/fireworks, and NO stiff photorealistic adult faces/mannequins (use whimsical, loose painterly storybook/folk figures instead).
   - **Reference-style transfer without layout cloning:** When matching a creator's painting feel from a reference image/video, pass a **small pure-brushwork texture swatch crop** (or translate the texture into `--style`) rather than cloning their whole building/crowd composition. (`atelier/vertex.py` automatically caps `--ref` uploads at `1024px` JPEG/PNG so swatches stay compact.)
6. **Visual inspection gate & never guess defect fixes:**
   - After generating or editing a base 16:9 scene or extracted asset, inspect it with `view_file` and confirm with the owner before animating. **Self-check human craft first:** ask *"Does this genuinely look hand-painted by a human artist, or too neat / ruler-straight / digital / AI-looking?"* — flag any neatness/cloning issues immediately instead of making the owner call them out.
   - If the owner flags a visual defect without pinpointing the exact element/change (e.g., *"that roof looks wrong"*), **ask them to specify what is wrong before editing or re-exporting**—never guess the fix blindly.
   - After generating a video loop, run `atelier inspect-frames` and inspect `contact_sheet.png` **plus all middle frames (`frame_02`..`frame_05`), zoomed walker/detail timeline strips, and first/last frames at full resolution** via `view_file`. Never deliver uninspected video.
7. **Framing:** Full-bleed **frameless 16:9** by default. Only apply the ~3% slim gilded frame (`--slim-frame`) when requested, and preview the framed thumbnail before committing to a full 1h upload; never use thick baroque frames.
8. **Never cut the music at the end of the video:** Always let the final song play all the way to its natural ending, then stop the video when the soundtrack finishes (never hard-trim mid-song at an exact `1h`/`3h` mark).
9. **No Shorts or screenshot thumbnails:** The owner does **not** make 9:16 YouTube Shorts for this ambient TV art content—never suggest, plan, or generate Shorts, and never generate plain screenshot-copy thumbnails (both are disabled by default in `atelier export`). Only create a custom-designed thumbnail if the owner explicitly asks for one.
10. **No model names in published outputs:** Never include AI model names in YouTube titles, descriptions, tags, commit messages, or PR descriptions.
11. **Never commit media binaries or secrets to git:** Keep all working renders and `spend.json` in `workspace/<episode-slug>/` (gitignored). Only commit `library/catalog.json` updates or code/doc changes.

## Step-by-Step Production Flow

### 0. Creative Intake & Setup Check
If **no reference image or reference video URL** is attached and the visual style or episode specs are open, **always ask which visual style to use** (plus only the remaining missing specs) in one quick turn:
- **Visual style (required when no reference image/video is given):** Offer the **House Style Menu** below or ask if they want to attach a reference image / share a reference video URL (all painterly styles must keep **authentic human hand-painted imperfection**—never neat digital/AI symmetry):
  1. **Hand-Painted Picture-Book Gouache & Acrylic (Loose Human Brushwork)** *(owner favorite)* — Expressive, tactile, imperfectly hand-painted French/vintage storybook illustration on heavy cold-pressed watercolor paper or wood panel. Visible chunky bristle strokes, uneven opaque gouache/acrylic layers with underpainting peeking through, dry-brush highlights, charmingly wobbly hand-drawn rooflines/windows/balconies/shutters (never ruler-straight or symmetrical), playful brush-dabbed trees/garlands/fireworks, and tiny loose whimsical painted figures with joyful human soul.
  2. **Storybook Oil Impasto (Dark Nocturne or Pastel)** — Thick, chalky-matte oil/acrylic brushwork with visible horizontal palette-knife impasto across the snowy/textured foreground and expressive painterly dabs on buildings, trees, and figures—no dark ink outlines or CAD-straight ruler lines. Works in either **moody dark nocturnal tones** (hand-painted organic slight architectural wobble, broken color on coarse linen canvas, deep charcoal-indigo sky + warm candlelit amber glow) or **bright pastel overcast daylight** (e.g., blush pink + sage green); supports strictly flat 2D street-frieze elevation or gentle stage-set depth.
  3. **Nordic Folk-Art Gouache Diorama (Loose Hand-Painted)** — Velvety matte gouache / soft acrylic with softly mottled, hand-brushed color-blocked facades (avoid sterile computer-neat grids; keep gentle hand-painted wobble and matte brush texture) and soft misty gradients in the hills. Minimal linework (no heavy black outlines; fine hand-drawn window muntins and delicate twiggy branches only). **Layered 2D diorama perspective:** flat frontal elevation of narrow European townhouses stacked between a wide open foreground and layered misty hills + dark pines. Stylized naive folk silhouette figures in muted red, mustard, and teal coats.
  4. **Vintage Storybook Gouache (Folk-Art Night)** — Soft hazy brushwork on aged matte paper/canvas with feathered edges, organic hand-drawn wobble, and no crisp digital ink outlines; flat 2D Advent-calendar elevation, deep charcoal-pine night sky, and warm candlelit amber window bloom.
  5. **Custom style / Reference image or video URL** — Any other style, or extract exact visual DNA from an attached image or video link.
- **Scene & ambient motion:** setting, time of day, weather, and subtle motion elements (rain, snow, steam, flickering lamps, swaying trees, ripples, plus whether people/vehicles should walk/pass through continuously).
- **Soundtrack & duration:** which hand-picked music files/folder in Google Drive to use + target duration (`10m`, `1h`, or `3h`).
- **Framing:** frameless full-bleed (default) or ~3% slim gilded frame.

Ensure `.venv`, `ffmpeg`, and `FAL_RAW_KEY` (for `fal.ai` video generation—stored as a raw env var so `Authorization: Key <id:secret>` passes cleanly; never print/log it) are available:
```bash
source .venv/bin/activate
atelier --help
```

### 1. Check Reusable Library First
Check existing characters, houses, props, and curated music tracks before generating new visual assets:
```bash
atelier library list
```
Download any reusable asset into `workspace/<slug>/refs/` with:
```bash
atelier library download --id <asset_id> --out-dir workspace/<slug>/refs
```

### 2. Generate Reference-Matched Full-Bleed 16:9 Scene (Ask Before Spend)
Supports **any visual style** (anime, cartoon, realistic photography/cinematography, oil painting, watercolor, 3D, etc.), defaulting to **authentically human-painted craft** (loose brushwork, visible paint texture, slight organic hand-drawn wobble, zero slick AI neatness) for all painterly/storybook episodes.

When the owner attaches a reference image or shares a reference video URL (inspect a high-res thumbnail/frame visually first), **always follow these reference-matching rules before generating**:
1. **Clean the reference first (and avoid layout cloning):** Inspect the image with `view_file` and crop out any screenshot pillarbox/letterbox bars, picture frames, title text, or watermarks into `workspace/<slug>/refs/style_ref.png`. When matching another creator's painting feel without risking layout cloning, prefer cropping a **small pure-brushwork texture swatch** (showing paint strokes, paper grain, and color dabs without full-scene architecture) or relying on detailed `--style` brushwork descriptors alongside a brand-new layout.
2. **Lock human-painted craft & visual DNA in `--style`:** Don't rely on generic style labels alone. Explicitly specify:
   - **Tactile hand-painted imperfection (anti-AI-neatness):** visible brush bristles, uneven opaque gouache/acrylic/oil layers, rough cold-pressed paper or linen canvas grain, charming organic hand-drawn wobble in rooflines, window frames, shutters, and figures, and loose ragged brush-dabbed foliage/fireworks—explicitly avoiding ruler-straight CAD lines, uniform computer-neat window grids, smooth digital airbrushed gradients, and stiff photorealistic faces.
   - **Perspective & flatness** (e.g., playful hand-painted picture-book perspective or flat 2D straight-on elevation—never let a charming hand-painted illustration drift into sterile modern 3D CGI).
   - **Value contrast & lighting bloom** (e.g., deep hand-brushed charcoal-navy or pine-teal night sky vs. washed-out grey mist; warm amber candlelit window glow blooming organically into surrounding paint).
   - **Clean base image for animation (optimize for Try-#1 hit rate):**
     - **Keep walkways & plazas clear in Frame 0 (`Start = End`):** Bake only **naturally stationary people** into the base painting (seated cafe/bistro diners, window-gazers, people reading on a bench, or distant stationary crowd clusters). **Never bake mid-stride walkers into Frame 0** when you want continuous one-way street life—otherwise pinning `Start = End` traps them in a robotic "ping-pong" patrol loop.
     - **Remove static fireworks & transient sky bursts from Frame 0 (`Start = End`):** If a concept painting includes big fireworks or transient sky bursts, clear them out of Frame 0 (leaving a rich, clean starry dark sky) via `atelier edit` before animating—otherwise `Start = End` either freezes the painted blasts stiff or awkwardly reconstructs the same pixel explosion at `t=end`.
     - Keep **resting** snow/rain wetness on roofs, ledges, trees, and ground, but **do NOT paint static mid-air white snow dots** across the sky, buildings, and water (the video model freezes painted mid-air dots in place).
     - **Do NOT paint oversized crisp 8-point starburst icons** in the sky—keep a deep dark night sky with tiny delicate hand-dabbed pinpoint stars only.
     - **Staggered pre-existing chimney smoke:** Paint soft, translucent curling smoke wisps *already rising* at varied shapes/heights from only **3–4 chimneys** (leaving all other chimneys clear). Never start with zero smoke on every chimney, or `first-last` forces all chimneys to puff out simultaneously and vanish together.
3. **Keep the composition 100% original:** Use the reference strictly for visual style, brushwork, patina, lighting, and atmosphere—design a **fresh layout and architectural/subject arrangement** so we never copy another creator's scene.
4. **Avoid negative `"NO text"` phrasing on signs:** Writing `"NO text"` in image prompts often causes the model to literally paint the word `"NO"` on signs. Instead, describe **positive visual replacements** (e.g., *"plain painted wooden shop fascias decorated with evergreen garlands and ribbons"*, or purely pictorial vintage illustrated signs).

```bash
atelier painting \
  --prompt "<detailed original scene description>" \
  --style "<exact visual DNA: tactile human brushwork, organic hand-drawn wobble, medium, perspective, contrast, patina>" \
  --ref workspace/<slug>/refs/style_ref.png \
  --out workspace/<slug>/scene.png
```

If Frame 0 needs a targeted fix (e.g., clearing a mid-stride walker, removing static fireworks, or adjusting chimney smoke) before animating, use `atelier edit` (ask before spend; automatically logs ~\$0.04 to `workspace/<slug>/spend.json`):
```bash
atelier edit \
  --image workspace/<slug>/scene.png \
  --instructions "<targeted edit preserving exact layout and painted style>" \
  --out workspace/<slug>/scene_frame0.png
```

*(Optional)* Extract reusable transparent characters, houses, or props and save them to Google Drive `Atelier/Library/` + `library/catalog.json`:
```bash
atelier extract-asset \
  --prompt "<subject>" \
  --category characters \
  --style "<visual style>" \
  --ref workspace/<slug>/scene.png \
  --out workspace/<slug>/assets/<id>.png \
  --upload-library --id <id> --name "<Display Name>" --tags "tag1,tag2"
```

#### Mandatory Pre-Animate Frame-0 Inspection Gate (MUST PASS BEFORE `atelier animate`)
Inspect the exact final Frame-0 PNG at full resolution with `view_file` and verify **every single item below** before proposing or running `atelier animate` (never burn a \$3.53 video roll on a flawed Frame 0):
- [ ] **No mid-stride walkers** on walkways/plazas where one-way pass-through traffic will move (only stationary seated/window/bench figures).
- [ ] **No static fireworks or transient sky bursts** baked into the sky.
- [ ] **No static mid-air snow dots** and **no oversized 8-point clipart starbursts** in the air/sky (resting snow on roofs/ground only; delicate tiny pinpoint stars).
- [ ] **Genuine human hand-painted craft** — organic brushwork and slight hand-drawn wobble; zero ruler-straight CAD/AI lines, uniform computer-neat window grids, sterile symmetry, or smooth digital airbrushed gradients.
- [ ] **Staggered pre-existing chimney smoke** (when chimneys are present: translucent wisps already rising at varied shapes/heights from 3–4 chimneys, never zero smoke across all chimneys).
- [ ] **100% original layout** and **explicit owner approval** of this exact Frame-0 image.

If any item fails, fix Frame 0 first (`atelier edit` or `atelier painting`, ~\$0.04) and re-inspect before ever spending on video.

### 3. Generate Locked-Camera Seamless Loop (Single Full-Length 1080p Pass — Ask Before Spend)
Go straight to a **single full-duration `1080p` raw video pass** from a true video model (`--backend kling`, default `15s`, ~\$3.53) — never run 720p or short-clip drafts, and never apply procedural visual post-processing hacks:
1. **Default video engine — Kling 4.0 via `fal.ai` (`atelier animate --backend kling`, default; `atelier veo-loop` kept as alias):**
   - **Why Kling 4.0 is the default:** Delivers rock-solid raw background stability (`~0.23–0.25 MAD` on static facades and cobblestones), preserves crisp 1-pixel thin details (like a dog leash), handles depth occlusion cleanly (walkers passing behind streetlamps), and supports **full-length `Start = End` loops at 1080p (`\$0.235/s`) or 4K (`\$0.549/s`)** with raw visual pixels ready to ship.
   - **Continuous One-Way Walking Loop (recommended sweet spot: 15s at 1080p, ~\$3.53):**
     - Start from the approved, Frame-0-verified clear-walkway base painting (stationary cafe/bistro/window figures baked in; walking lanes empty at `t=0` and `t=15s`).
     - Direct **1–2 cleanly separated depth lanes** for one-way pass-through traffic—for example, a **foreground lane** (left → right, e.g., a woman walking her dog on a leash) and a **mid-ground storefront lane** (right → left, e.g., a strolling couple passing behind streetlamps).
     - Have walkers enter smoothly from off-screen after `t=0.5s` and exit completely off-screen before `t=14.5s`, while seated/stationary characters make tiny natural gestures (sipping tea, nodding, slight warmth).
   - **Vehicle & occlusion discipline:** Never overlap a foreground vehicle directly over a sidewalk walker in the same zone. On flat-elevation streets, prefer clean left → right drive-throughs; save turning vehicles for scenes with real street-corner depth.
   - **Embedded audio note:** Kling 4.0 outputs an embedded audio track—strip with `-an` when building silent preview loops (`atelier export` / `mux_long_form` automatically maps `-map 0:v:0 -map 1:a:0` to replace it cleanly with the mastered soundtrack).
   - **Secondary backends (only when specifically chosen with the owner):**
     - `--backend seedance` (Seedance 2.6 Flash via `fal.ai`, 1080p, ~\$0.41/s).
     - `--backend omni` (Vertex AI Interactions, 3–10s first-last / 3–15s crossfade, 1080p, ~\$0.10/s, raw output only).
     - `--backend veo` (legacy Vertex fallback, 1080p, ~\$0.40/s).
2. **Layer realistic "living painting" motion across every element:**
   - Combine **gentle human/pet life** (unhurried one-way pass-through walkers, subtle seated gestures) with **lights & warmth** (twinkling stars, sparkling string/tree lights, soft candlelit window/streetlamp flicker), **atmosphere** (lazy translucent chimney smoke rising at staggered independent speeds, steady drifting leaves/snow/rain), and **water** (calm mirror-like horizontal light shimmer)—not just weather alone.
3. **Use strictly positive-only motion phrasing & real-world physics:**
   - Never name unwanted artifacts in the prompt (writing *"zero circular ripple rings"* or *"never oversized blobs"* causes the video model to render literal bull's-eye rings and giant blobs; writing *"snowflakes"* can trigger giant 6-pointed clipart `❄️` icons).
   - Describe physically accurate positive motion instead (e.g., *"fine, tiny pinpoint snow dust drifting slowly downward"*, *"calm, glassy dark water with softly shimmering horizontal golden reflections"*—snow melts silently on water and never splashes like rocks).

```bash
# Single full-duration 1080p Kling 4.0 raw loop (Start = End, ~$3.53; logs to workspace/<slug>/spend.json):
atelier animate \
  --image workspace/<slug>/scene_frame0.png \
  --motion "<positive-only continuous living-painting motion prompt with 1-2 separated one-way walking lanes>" \
  --backend kling \
  --mode first-last \
  --duration 15 \
  --resolution 1080p \
  --out workspace/<slug>/loop.mp4 \
  --inspect-dir workspace/<slug>/frames
```

4. **Bitrate check before 1h/3h export (standard FFmpeg only):** Raw 15s Kling 4.0 1080p clips run ~8–11 Mbps (~3.6–4.8 GB/hr via `-c:v copy`). Check disk space (`df -h`); if you need a smaller 3h file size, do one clean standard H.264 re-encode (`-an -c:v libx264 -crf 18 -maxrate 7.5M -bufsize 15M`) before stream-copy muxing.

**Full-frame visual quality gate, 1-attempt stop rule & multi-cycle Drive preview:**
- Visually inspect `workspace/<slug>/frames/contact_sheet.png`, **zoomed walker/plaza timeline strips across 12–16 frames** (checking every crossing walker, thin details like leashes, and lamp occlusion), and full-res start/middle/end frames via `view_file` (never rely on contact-sheet thumbnails alone). Verify: `0px` locked tripod camera, rock-solid static facades, zero disappearing/merging limbs or ghosting, clean off-screen entries/exits, and a seamless loop seam (`Start ≈ End`).
- **Hard 1-attempt stop rule:** If inspection reveals *any* defect (camera drift, frozen artifact, morphing limb, broken seam, jitter), **STOP immediately**—do NOT auto-retry. Show the owner the exact frame(s) with the defect, report cumulative episode spend from `workspace/<slug>/spend.json`, and diagnose whether to adjust Frame 0, refine the motion prompt, or switch strategy before approving another paid roll.
- Once inspection passes, upload a **2-to-3-cycle silent preview clip** (e.g., 2×15s = 30s via `ffmpeg -y -stream_loop 1 -i loop.mp4 -an -c:v copy preview_30s.mp4`) to Google Drive (`atelier drive upload --file ... --subfolder "<Episode Folder Name>"`) and bookmark the link so the owner can watch the real seamless loop transition live before the 1-hour/3-hour export.

### 4. Curate & Master Hand-Picked Soundtrack from Google Drive (No AI Music)
**Strictly no AI music generation.** All episode soundtracks come exclusively from the owner's hand-picked music files stored in Google Drive (`.wav`, `.mp3`, `.m4a`, `.flac`).
1. Locate the owner's hand-picked music folder or files in Google Drive (check `atelier library list --category music` or search Drive with `gdrive readonly list` / `gdrive readonly search`) and download them into `workspace/<slug>/music/`:
```bash
# From cataloged library music:
atelier library download --id <music_asset_id> --out-dir workspace/<slug>/music

# Or directly from a Drive file ID provided/selected by the owner:
gdrive readonly download <drive_file_id> --out workspace/<slug>/music/<track_name>.mp3
```
2. Confirm the track selection/order with the owner if multiple options exist, then master to `-15 LUFS`, 48 kHz stereo 192k AAC with 4-second equal-power crossfades. By default, `atelier master-audio` plays whole tracks to reach at least `--duration` and **always lets the last song finish naturally** (never cut mid-song; do not pass `--exact-duration`):
```bash
atelier master-audio \
  --tracks workspace/<slug>/music/<approved_tracks...> \
  --out workspace/<slug>/master_1h.m4a \
  --duration 1h \
  --crossfade 4.0 \
  --lufs -15.0
```

### 5. Instant Stream-Copy Export & Google Drive Delivery
Assembles `10m` / `1h` / `3h` MP4 via `-c:v copy -c:a copy` (`3h` is ideal for all-evening Smart TV playback and costs \$0 extra) plus clean SEO metadata (`metadata.json` + `metadata.txt`), and uploads to Google Drive `Atelier/<Episode Name>/`. When `--audio` is provided, `atelier export` automatically loops the video until the full mastered soundtrack ends (`-shortest`) so **the video stops right after the last song finishes** (never pass `--exact-duration`). **9:16 Shorts and screenshot-copy thumbnails are disabled by default**—do not pass `--with-short` or `--with-thumbnail` unless the owner explicitly asks:
```bash
atelier export \
  --loop workspace/<slug>/loop.mp4 \
  --audio workspace/<slug>/master_1h.m4a \
  --out-dir workspace/<slug>/export \
  --title "<Episode Title>" \
  --summary "<Scene description with zero model names or technical jargon>" \
  --duration 1h \
  --tags "ambient scene,cozy ambience,ambient tv" \
  --upload-drive \
  --drive-subfolder "<Episode Folder Name>"
```
Add `--slim-frame` only if the owner requested the ~3% slim gilded frame overlay (full-bleed frameless is default). Share/bookmark the returned Google Drive links and report the final cumulative episode spend from `workspace/<slug>/spend.json`.

**Smart TV-First YouTube Packaging (Title, Description & Tags):**
- **Title formula:** Front-load the high-volume Smart TV search phrase + an evocative storybook scene/place name + 1 subtle emoji + mood/music style (e.g., `Christmas TV Art | A Snowy Christmas by the Canal 🎄 Vintage TV Art & Christmas Jazz`).
- **Description formula:** Lead with 2–3 warm, nostalgic storybook sentences painting the scene, add a *"Transform your television into..."* hook plus a `📺 PUT IT ON YOUR TV WHILE YOU` 5-bullet lifestyle checklist, keep **zero technical audio/video jargon** (no `-15 LUFS`, `48 kHz`, `1080p`, or AI model names in public copy), and close with **3 focused hashtags** (e.g., `#ChristmasTVArt #ChristmasJazz #ChristmasVillage`).
