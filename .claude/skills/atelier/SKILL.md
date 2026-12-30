---
name: atelier
description: 'End-to-end chat-first workflow for producing 10m/1h/3h ambient living-scene YouTube episodes (any visual style: anime, cartoon, realistic, painterly, 3D, etc.), SEO metadata, and reusable library assets in locphan2207/atelier. Use when creating a new ambient episode, generating reference-matched 16:9 artwork/scenes, animating locked-camera seamless video loops, extracting reusable transparent assets, mastering -15 LUFS soundtracks, or uploading episodes to Google Drive Atelier/.'
---
# Atelier — Ambient Living Scene Production Workflow

Follow this exact chat-first workflow inside `/home/antigravity/locphan2207/atelier` for every episode—supporting **any visual style** (anime, cartoon, realistic/cinematic, oil painting, watercolor, gouache, 3D, woodblock, etc.).

## Hard Guardrails

1. **Clarify style & specs before generating:** If the owner does not provide a reference image or reference video (or leaves key creative choices unspecified), **always ask which visual style they want** from the House Style Menu below (or invite a reference image/video URL) along with any missing episode specs—using `ask_question` or a short list—before proposing paid generation. Never ask about details the owner already specified.
2. **Always ask before paid Vertex AI generation spend (with realistic cost & limits):** Before calling `atelier painting`, `atelier extract-asset --prompt`, `atelier animate` (`atelier veo-loop`), or `atelier compose-music`, state the exact number of paid API calls **and estimated cost** (e.g., ~\$0.63 per 6s / ~\$0.83 per 8s / ~\$1.04 per 10s 1080p video clip, ~\$0.06 per 30s music clip) and wait for the owner's go-ahead. If a video retry fails, report cumulative spend and pause to discuss realistic options instead of burning repeated retries.
3. **Visual inspection gate & never guess defect fixes:**
   - After generating a base 16:9 scene or extracted asset, inspect it with `view_file` and confirm with the owner before animating.
   - If the owner flags a visual defect without pinpointing the exact element/change (e.g., *"that roof looks wrong"*), **ask them to specify what is wrong before editing or re-exporting**—never guess the fix blindly.
   - After generating a video loop, run `atelier inspect-frames` and inspect `contact_sheet.png` **plus all middle frames (`frame_02`..`frame_05`) and first/last frames at full resolution** via `view_file`. Never deliver uninspected video.
4. **Framing:** Full-bleed **frameless 16:9** by default. Only apply the ~3% slim gilded frame (`--slim-frame`) when requested, and preview the framed thumbnail before committing to a full 1h upload; never use thick baroque frames.
5. **Never cut the music at the end of the video:** Always let the final song play all the way to its natural ending, then stop the video when the soundtrack finishes (never hard-trim mid-song at an exact `1h`/`3h` mark).
6. **No Shorts or screenshot thumbnails:** The owner does **not** make 9:16 YouTube Shorts for this ambient TV art content—never suggest, plan, or generate Shorts, and never generate plain screenshot-copy thumbnails (both are disabled by default in `atelier export`). Only create a custom-designed thumbnail if the owner explicitly asks for one.
7. **No model names in published outputs:** Never include AI model names in YouTube titles, descriptions, tags, commit messages, or PR descriptions.
8. **Never commit media binaries or secrets to git:** Keep all working renders in `workspace/<episode-slug>/` (gitignored). Only commit `library/catalog.json` updates or code/doc changes.

## Step-by-Step Production Flow

### 0. Creative Intake & Setup Check
If **no reference image or reference video URL** is attached and the visual style or episode specs are open, **always ask which visual style to use** (plus only the remaining missing specs) in one quick turn:
- **Visual style (required when no reference image/video is given):** Offer the **House Style Menu** below or ask if they want to attach a reference image / share a reference video URL:
  1. **Storybook Oil Impasto (Dark Nocturne or Pastel)** — Thick, chalky-matte oil/acrylic brushwork with visible horizontal palette-knife impasto across the snowy/textured foreground and expressive painterly dabs on buildings, trees, and figures—no dark ink outlines or CAD-straight ruler lines. Works in either **moody dark nocturnal tones** (hand-painted organic slight architectural wobble, broken color on coarse linen canvas, deep charcoal-indigo sky + warm candlelit amber glow) or **bright pastel overcast daylight** (e.g., blush pink + sage green); supports strictly flat 2D street-frieze elevation or gentle stage-set depth.
  2. **Nordic Folk-Art Gouache Diorama** — Smooth, velvety matte gouache / soft acrylic with flat, slightly mottled color-blocked facades and soft misty gradients in the hills—no thick impasto or heavy canvas brushwork. Minimal linework (no heavy black outlines; fine window muntins and delicate twiggy branches only). **Layered 2D diorama perspective:** dead-flat frontal elevation of narrow European/Dutch bell-gable townhouses standing shoulder-to-shoulder across the center, stacked between a wide open foreground (e.g., snowy plaza or icy rink) and layered misty hillside cottages + tall dark pine silhouettes receding into a foggy valley. Stylized naive folk silhouette figures (simple dark coats with muted red, mustard, and teal accents and faint ground/ice reflections; keep animated figures in 2–4 spacious zones for clean loops). Cool pine/teal twilight contrasting warm folk facades, glowing amber windows, swooping string lights, and twinkling hillside tree lights.
  3. **Vintage Storybook Gouache (Folk-Art Night)** — Soft hazy brushwork on aged matte paper/canvas with feathered edges and no crisp digital ink outlines; flat 2D Advent-calendar elevation, deep charcoal-pine night sky, and warm candlelit amber window bloom.
  4. **Custom style / Reference image or video URL** — Any other style, or extract exact visual DNA from an attached image or video link.
- **Scene & ambient motion:** setting, time of day, weather, and subtle motion elements (rain, snow, steam, flickering lamps, swaying trees, ripples).
- **Soundtrack & duration:** music style (vintage jazz, lo-fi, acoustic, ambient, or quiet ambient sound only) + target duration (`10m`, `1h`, or `3h`).
- **Framing:** frameless full-bleed (default) or ~3% slim gilded frame.

Ensure `.venv` and `ffmpeg` are available:
```bash
source .venv/bin/activate
atelier --help
```

### 1. Check Reusable Library First
Check existing characters, houses, props, and music tracks before generating new ones:
```bash
atelier library list
```
Download any reusable asset into `workspace/<slug>/refs/` with:
```bash
atelier library download --id <asset_id> --out-dir workspace/<slug>/refs
```

### 2. Generate Reference-Matched Full-Bleed 16:9 Scene (Ask Before Spend)
Supports **any visual style** (anime, cartoon, realistic photography/cinematography, oil painting, watercolor, 3D, etc.).

When the owner attaches a reference image or shares a reference video URL (inspect a high-res thumbnail/frame visually first), **always follow these reference-matching rules before generating**:
1. **Clean the reference first:** Inspect the image with `view_file` and crop out any screenshot pillarbox/letterbox bars or watermarks into `workspace/<slug>/refs/style_ref.png` before passing `--ref`.
2. **Lock the reference's exact visual DNA in `--style`:** Don't rely on generic style labels alone. Explicitly match and describe:
   - **Perspective & flatness** (e.g., flat 2D straight-on Advent-calendar / folk-art elevation vs. 3D vanishing-point depth—never let a flat vintage illustration drift into crisp modern 3D perspective).
   - **Surface & edge softness** (e.g., soft hazy brushwork, aged matte paper/canvas grain, feathered edges—explicitly forbid crisp modern digital ink outlines or vector-like sharpness when matching an old drawing/painting).
   - **Value contrast & lighting bloom** (e.g., very dark charcoal-pine night sky vs. washed-out grey mist; warm amber window glow blooming into cream-tinted snow rather than stark pure white).
   - **Clean base image for animation (avoid baking static motion into the still):**
     - Keep **resting** snow/rain wetness on roofs, ledges, trees, and ground, but **do NOT paint heavy static mid-air white snow dots** across the sky, buildings, and water (the video model freezes painted mid-air dots in place).
     - **Do NOT paint oversized crisp 8-point starburst icons** in the sky—keep a deep dark night sky with tiny delicate pinpoint stars only.
     - **Staggered pre-existing chimney smoke:** Paint soft, translucent curling smoke wisps *already rising* at varied shapes/heights from only **3–4 chimneys** (leaving all other chimneys clear). Never start with zero smoke on every chimney, or `first-last` forces all chimneys to puff out simultaneously around `t=2–4s` and vanish together by `t=8s`.
     - **Spacious, non-overlapping people zones (when animating walkers):** Keep moving people/pets in **2–4 cleanly separated open zones** with wide empty walkways between them—avoid packing 15+ tiny figures shoulder-to-shoulder, which causes walkers to collide, merge, or disappear.
3. **Keep the composition 100% original:** Use the reference strictly for visual style, patina, lighting, and atmosphere—design a **fresh layout and architectural/subject arrangement** so we never copy another creator's scene.
4. **Avoid negative `"NO text"` phrasing on signs:** Writing `"NO text"` in image prompts often causes the model to literally paint the word `"NO"` on signs. Instead, describe **positive visual replacements** (e.g., *"plain painted wooden shop fascias decorated with evergreen garlands and ribbons"*).

```bash
atelier painting \
  --prompt "<detailed original scene description>" \
  --style "<exact visual DNA: medium, perspective flatness, edge softness, contrast, patina>" \
  --ref workspace/<slug>/refs/style_ref.png \
  --out workspace/<slug>/scene.png
```
Visually inspect `workspace/<slug>/scene.png` via `view_file` (comparing side-by-side against `style_ref.png` for patina, contrast, clean air/stars, staggered smoke, and originality) and get the owner's approval before animating.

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

### 3. Generate Locked-Camera Seamless Loop (Ask Before Spend)
Design every loop so it feels **genuinely continuous and alive** while keeping static architecture 100% rock-solid:
1. **Choose the right loop architecture (`atelier animate`, ~\$0.10/s at 1080p — `atelier veo-loop` is kept as an alias):**
   - **Single 6s–10s `--mode first-last` (~\$0.63 for 6s, ~\$0.83 for 8s, ~\$1.04 for 10s):** Best for cyclical living-painting actions (nodding, gesturing, pets wagging tails, coffee steam, rising chimney smoke, passing leaves) pinned cleanly from Frame A back to Frame A.
   - **2×8s or 2×10s `A → B → A` (~15.6s–19.6s loop, ~\$1.66–\$2.08 + ~\$0.04 keyframe edit):** Use when the owner wants **genuinely walking people or moving/turning vehicles** across the scene:
     - Create **Keyframe B** from **Keyframe A** (`edit_painting` + pixel-aligned compositing if needed) keeping **0px architectural shift** and **exact identical person/vehicle counts**, relocating only **2–4 clearly separated non-overlapping groups** across wide open walkways/roads. Always zoom-inspect Keyframe B vs. Keyframe A before spending on video so no stray figure is accidentally added.
     - Run **both** Clip 1 (`--image keyframe_A.png --last-image keyframe_B.png --mode first-last`) and Clip 2 (`--image keyframe_B.png --last-image keyframe_A.png --mode first-last`) from **crisp original 1080p PNGs**—never re-feed decoded video frames from an open-ended Clip 1 into a second AI video pass.
     - Stitch Clip 1 + Clip 2 with a tiny `0.20s` micro-dissolve at Seam B and Seam A for a seamless loop.
   - **Automatic Static Clean-Plate Lock-Off (enabled by default, \$0):** `atelier animate` automatically runs `lock_static_background` (`atelier lock-background`) right after generation—performing quarter-res ECC affine alignment, per-frame exposure normalization, frequency-matched crisp clean-plate locking to `--image`, and a low-frequency motion-energy mask so static houses, roofs, windows, and cobblestones stay **rock-solid with zero upsampler vibration** while characters, thin details (e.g. leashes), vehicles, steam, and smoke stay smoothly animated. Pass `--mask-debug workspace/<slug>/mask_debug.png` to inspect the active motion islands.
2. **Layer realistic "living painting" motion across every element:**
   - Animate **lights & warmth** (twinkling stars, sparkling fairy/tree lights, gently breathing star toppers, soft candlelit window/streetlamp flicker), **atmosphere** (lazy translucent chimney smoke rising at staggered independent speeds, steady drifting snow/rain), **timepieces** (subtle clock-hand motion), and **water** (calm mirror-like horizontal light shimmer)—not just weather alone.
3. **Use strictly positive-only motion phrasing & real-world physics:**
   - Never name unwanted artifacts in the prompt (writing *"zero circular ripple rings"* or *"never oversized blobs"* causes the video model to render literal bull's-eye rings and giant blobs; writing *"snowflakes"* can trigger giant 6-pointed clipart `❄️` icons).
   - Describe physically accurate positive motion instead (e.g., *"fine, tiny pinpoint snow dust drifting slowly downward"*, *"calm, glassy dark water with softly shimmering horizontal golden reflections"*—snow melts silently on water and never splashes like rocks).

```bash
# Single 6s-10s loop (auto-locks static background to scene.png by default):
atelier animate \
  --image workspace/<slug>/scene.png \
  --motion "<positive-only continuous living-painting motion prompt>" \
  --mode first-last \
  --duration 8 \
  --resolution 1080p \
  --mask-debug workspace/<slug>/frames/mask_debug.png \
  --out workspace/<slug>/loop.mp4 \
  --inspect-dir workspace/<slug>/frames

# Or 2x8s/10s A -> B -> A walking/vehicle loop (run Clip 1 A->B and Clip 2 B->A in parallel):
atelier animate --image keyframe_A_1080p.png --last-image keyframe_B_1080p.png --mode first-last --duration 8 --resolution 1080p --motion "..." --out clip1_ab.mp4
atelier animate --image keyframe_B_1080p.png --last-image keyframe_A_1080p.png --mode first-last --duration 8 --resolution 1080p --motion "..." --out clip2_ba.mp4

# Standalone background lock-off on any raw clip ($0):
atelier lock-background --input raw.mp4 --ref scene.png --out locked.mp4 --mask-debug mask_debug.png
```

4. **Zero-cost polish passes (apply before preview/export whenever AI video leaves static stars or pulsing weather):**
   - **Twinkling sky stars (\$0):** AI video models frequently leave tiny painted stars static. Compute the temporal median of the locked-camera loop, mask strictly to the dark sky (top-edge flood-fill + erosion away from rooflines/towers/chimneys), detect every static painted star dot, and modulate each star asynchronously using exact integer harmonic cycles over the loop frame count (dimming down into the sky on off-beats and sparkling up with warm ivory/gold glow + delicate 4-point storybook diamond glints on ~20–26 well-spaced hero stars).
   - **Steady continuous snowfall (\$0):** Pinning `first-last` on clean keyframes often causes AI snowfall to pulse (`dry → heavy burst → dry`). Check per-second transient bright-pixel density; if it pulses, gently suppress 1–2 frame neutral-white burst blobs via a circular 5-tap temporal median (`t-4, t-2, t, t+2, t+4`, excluding warm lights/windows/smoke/people) and composite a seamless 3-depth painterly snowfall layer with exact integer vertical wrap cycles (`s = (m * t/T + phase) % 1.0`, resetting gentle diagonal wind drift off-screen) so snowfall stays 100% steady with zero seam discontinuity.
   - **Target crisp YouTube/Drive bitrate on the master loop:** `atelier lock-background` encodes at `-crf 19 -maxrate 7.5M -bufsize 15M` (~4–8 Mbps) so 1-hour `-c:v copy` exports land cleanly around ~2–3.3 GB instead of 14+ GB.

**Full-frame visual quality gate & multi-cycle Drive preview:**
- Visually inspect `workspace/<slug>/frames/contact_sheet.png`, `mask_debug.png` (confirming static buildings/ground are completely clear and moving subjects/smoke are cleanly masked), **zoomed people-band timeline strips across all frames**, and full-res middle frames via `view_file` (never rely on contact-sheet thumbnails alone). Verify: `0px` locked tripod camera, zero vibrating walls, exact person/vehicle count with zero disappearing/spawning figures, steady non-pulsing weather, independent curling chimney smoke, and uniform texture across seams.
- Upload a **2-to-3-cycle preview clip** (e.g., ~18s–31s via `-stream_loop 2 -c:v copy`) to Google Drive (`atelier drive upload --file ... --subfolder "<Episode Folder Name>"`) and bookmark the link—because Drive's web player pauses between replays, a multi-cycle preview lets the owner watch the real seamless loop transitions live before the 1-hour/3-hour export.

### 4. Compose, Preview & Master Soundtrack (Ask Before Spend if Generating)
Either reuse tracks from `Atelier/Library/Music/`, drop in **licensed non-AI human-recorded tracks** (`.wav`, `.mp3`, `.m4a`, `.flac`), or generate complementary 30s instrumental tracks (~\$0.06/track):
```bash
atelier compose-music \
  --out-dir workspace/<slug>/music \
  --prefix <slug>_music \
  --prompt "<track 1 prompt>" \
  --prompt "<track 2 prompt>" \
  --upload-library --tags "ambient,cozy"
```
**Audio preview & curation gate:** Always share/bookmark the Google Drive links for the generated tracks so the owner can listen and choose which tracks match the vibe (or generate more in the winning style) **before** mastering and exporting.

Master only the owner-approved tracks to `-15 LUFS`, 48 kHz stereo 192k AAC with 4-second equal-power crossfades. By default, `atelier master-audio` plays whole tracks to reach at least `--duration` and **always lets the last song finish naturally** (never cut mid-song; do not pass `--exact-duration`):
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
Add `--slim-frame` only if the owner requested the ~3% slim gilded frame overlay (full-bleed frameless is default). Share/bookmark the returned Google Drive links with the owner.

**Smart TV-First YouTube Packaging (Title, Description & Tags):**
- **Title formula:** Front-load the high-volume Smart TV search phrase + an evocative storybook scene/place name + 1 subtle emoji + mood/music style (e.g., `Christmas TV Art | A Snowy Christmas by the Canal 🎄 Vintage TV Art & Christmas Jazz`).
- **Description formula:** Lead with 2–3 warm, nostalgic storybook sentences painting the scene, add a *"Transform your television into..."* hook plus a `📺 PUT IT ON YOUR TV WHILE YOU` 5-bullet lifestyle checklist, keep **zero technical audio/video jargon** (no `-15 LUFS`, `48 kHz`, `1080p`, or AI model names in public copy), and close with **3 focused hashtags** (e.g., `#ChristmasTVArt #ChristmasJazz #ChristmasVillage`).

