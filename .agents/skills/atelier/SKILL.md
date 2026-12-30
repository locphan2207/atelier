---
name: atelier
description: 'End-to-end chat-first workflow for producing 10m/1h/3h ambient living-scene YouTube episodes (any visual style: anime, cartoon, realistic, painterly, 3D, etc.), SEO metadata, and reusable library assets in locphan2207/atelier. Use when creating a new ambient episode, generating reference-matched 16:9 artwork/scenes, animating locked-camera seamless video loops, extracting reusable transparent assets, mastering -15 LUFS soundtracks, or uploading episodes to Google Drive Atelier/.'
---
# Atelier — Ambient Living Scene Production Workflow

Follow this exact chat-first workflow inside `/home/antigravity/locphan2207/atelier` for every episode—supporting **any visual style** (anime, cartoon, realistic/cinematic, oil painting, watercolor, gouache, 3D, woodblock, etc.).

## Hard Guardrails

1. **Clarify style & specs before generating:** If the owner does not provide a reference image or reference video (or leaves key creative choices unspecified), **always ask which visual style they want** from the House Style Menu below (or invite a reference image/video URL) along with any missing episode specs—using `ask_question` or a short list—before proposing paid generation. Never ask about details the owner already specified.
2. **Always ask before paid AI generation spend (with realistic cost & limits):** Before calling `atelier painting` (~\$0.04/image), `atelier extract-asset --prompt`, `atelier animate` (`atelier veo-loop`), or `atelier compose-music` (~\$0.06/30s clip), state the exact number of paid API calls **and estimated cost** (e.g., Kling 4.0 at 1080p: ~\$0.235/s → ~\$1.18/5s, ~\$2.35/10s, **~\$3.53/15s** sweet spot, ~\$4.70/20s, ~\$7.05/30s; Seedance 2.6 Flash at 1080p: ~\$0.41/s; Omni 1.2 Flash: ~\$0.10/s) and wait for the owner's go-ahead. If a video retry fails, report cumulative spend and pause to discuss realistic options instead of burning repeated retries.
3. **Visual inspection gate & never guess defect fixes:**
   - After generating a base 16:9 scene or extracted asset, inspect it with `view_file` and confirm with the owner before animating.
   - If the owner flags a visual defect without pinpointing the exact element/change (e.g., *"that roof looks wrong"*), **ask them to specify what is wrong before editing or re-exporting**—never guess the fix blindly.
   - After generating a video loop, run `atelier inspect-frames` and inspect `contact_sheet.png` **plus all middle frames (`frame_02`..`frame_05`), zoomed walker/detail timeline strips, and first/last frames at full resolution** via `view_file`. Never deliver uninspected video.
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
- **Scene & ambient motion:** setting, time of day, weather, and subtle motion elements (rain, snow, steam, flickering lamps, swaying trees, ripples, plus whether people/vehicles should walk/pass through continuously).
- **Soundtrack & duration:** music style (owner's curated songs in Google Drive, vintage jazz, lo-fi, acoustic, or quiet ambient sound) + target duration (`10m`, `1h`, or `3h`).
- **Framing:** frameless full-bleed (default) or ~3% slim gilded frame.

Ensure `.venv`, `ffmpeg`, and `FAL_RAW_KEY` (for `fal.ai` video generation—stored as a raw env var so `Authorization: Key <id:secret>` passes cleanly; never print/log it) are available:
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
   - **Clean base image for animation (avoid baking static motion or mid-stride walkers into Frame 0):**
     - **Keep walkways & plazas clear in Frame 0 (`Start = End`):** Bake only **naturally stationary people** into the base painting (seated cafe/bistro diners, window-gazers, people reading on a bench). **Never bake mid-stride walkers into Frame 0** when you want continuous one-way street life—otherwise pinning `Start = End` traps them in a robotic "ping-pong" patrol loop (walk 5 steps, U-turn, walk back).
     - **Pixel-locked clean-plaza edit (when starting from a painting that already has walkers):** Run `edit_painting` to remove only the mid-stride figures, ECC-align the edited output back onto the original 1080p PNG, and soft-mask **strictly** the removed-figure footprints onto the original painting—guaranteeing `0px` architectural shift and 100% pixel-identical houses, windows, and stationary figures.
     - Keep **resting** snow/rain wetness on roofs, ledges, trees, and ground, but **do NOT paint heavy static mid-air white snow dots** across the sky, buildings, and water (the video model freezes painted mid-air dots in place).
     - **Do NOT paint oversized crisp 8-point starburst icons** in the sky—keep a deep dark night sky with tiny delicate pinpoint stars only.
     - **Staggered pre-existing chimney smoke:** Paint soft, translucent curling smoke wisps *already rising* at varied shapes/heights from only **3–4 chimneys** (leaving all other chimneys clear). Never start with zero smoke on every chimney, or `first-last` forces all chimneys to puff out simultaneously around `t=2–4s` and vanish together by `t=8s`.
3. **Keep the composition 100% original:** Use the reference strictly for visual style, patina, lighting, and atmosphere—design a **fresh layout and architectural/subject arrangement** so we never copy another creator's scene.
4. **Avoid negative `"NO text"` phrasing on signs:** Writing `"NO text"` in image prompts often causes the model to literally paint the word `"NO"` on signs. Instead, describe **positive visual replacements** (e.g., *"plain painted wooden shop fascias decorated with evergreen garlands and ribbons"*).

```bash
atelier painting \
  --prompt "<detailed original scene description>" \
  --style "<exact visual DNA: medium, perspective flatness, edge softness, contrast, patina>" \
  --ref workspace/<slug>/refs/style_ref.png \
  --out workspace/<slug>/scene.png
```
Visually inspect `workspace/<slug>/scene.png` via `view_file` (comparing side-by-side against `style_ref.png` for patina, contrast, clear walkways, clean air/stars, staggered smoke, and originality) and get the owner's approval before animating.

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
Design every loop so it feels **genuinely continuous and alive** while keeping static architecture 100% rock-solid with zero AI-slop artifacts:
1. **Default video engine — Kling 4.0 via `fal.ai` (`atelier animate --backend kling`, default; `atelier veo-loop` kept as alias):**
   - **Why Kling 4.0 is the default:** Delivers rock-solid raw background stability (`~0.23–0.25 MAD` on static facades and cobblestones — 50× steadier than raw Omni), preserves crisp 1-pixel thin details (like a dog leash), handles depth occlusion cleanly (walkers passing behind streetlamps), and supports **3–30s single-pass `Start = End` loops** at 720p (`\$0.157/s`), 1080p (`\$0.235/s`), or 4K (`\$0.549/s`).
   - **Raw output by default (no background lock-off needed on Kling/Seedance):** Clean-plate lock-off (`atelier lock-background`) is **off by default** for `--backend kling` and `--backend seedance`—running clean-plate masking over crossing walkers can leave a faint "moving ghost" of Frame 0 behind them, and Kling/Seedance don't vibrate raw. (`--lock-background` remains available opt-in, and stays auto-enabled only on `--backend omni` where raw output vibrates ±1–2px.)
   - **Continuous One-Way Walking Loop (recommended sweet spot: 15s at 1080p, ~\$3.53):**
     - Start from a **clear-walkway `Start = End` base painting** (stationary cafe/bistro/window figures baked in; walking lanes empty at `t=0` and `t=15s`).
     - Direct **1–2 cleanly separated depth lanes** for one-way pass-through traffic—for example, a **foreground lane** (left → right, e.g., a woman walking her dog on a leash) and a **mid-ground storefront lane** (right → left, e.g., a strolling couple passing behind streetlamps).
     - Have walkers enter smoothly from off-screen after `t=0.5s` and exit completely off-screen before `t=14.5s`, while seated/stationary characters make tiny natural gestures (sipping tea, nodding, slight warmth). When repeated back-to-back for 1h or 3h, every cycle flows seamlessly with natural one-way street life and zero robotic U-turns.
   - **Vehicle & occlusion discipline:** Never overlap a foreground vehicle directly over a sidewalk walker in the same zone. On flat-elevation streets, prefer clean left → right drive-throughs; save turning vehicles for scenes with real street-corner depth.
   - **Embedded audio note:** Kling 4.0 outputs an embedded audio track—strip with `-an` when building silent preview loops (`atelier export` / `mux_long_form` automatically maps `-map 0:v:0 -map 1:a:0` to replace it cleanly with the mastered soundtrack).
   - **Secondary backends (when specifically needed):**
     - `--backend seedance` (Seedance 2.6 Flash via `fal.ai`, 4–30s, ~\$0.41/s at 1080p): strong alternative with ~0.45 MAD raw stability.
     - `--backend omni` (Vertex AI Interactions, 3–10s first-last / 3–15s crossfade, ~\$0.10/s): budget option best for stationary-only scenes (auto-runs `lock_static_background`).
     - `--backend veo`: legacy Vertex fallback.
2. **Layer realistic "living painting" motion across every element:**
   - Combine **gentle human/pet life** (unhurried one-way pass-through walkers, subtle seated gestures) with **lights & warmth** (twinkling stars, sparkling string/tree lights, soft candlelit window/streetlamp flicker), **atmosphere** (lazy translucent chimney smoke rising at staggered independent speeds, steady drifting leaves/snow/rain), and **water** (calm mirror-like horizontal light shimmer)—not just weather alone.
3. **Use strictly positive-only motion phrasing & real-world physics:**
   - Never name unwanted artifacts in the prompt (writing *"zero circular ripple rings"* or *"never oversized blobs"* causes the video model to render literal bull's-eye rings and giant blobs; writing *"snowflakes"* can trigger giant 6-pointed clipart `❄️` icons).
   - Describe physically accurate positive motion instead (e.g., *"fine, tiny pinpoint snow dust drifting slowly downward"*, *"calm, glassy dark water with softly shimmering horizontal golden reflections"*—snow melts silently on water and never splashes like rocks).

```bash
# Recommended: 15s 1080p Kling 4.0 continuous one-way walking loop (Start = End, raw output, ~$3.53):
atelier animate \
  --image workspace/<slug>/scene_clean_plaza_1080p.png \
  --motion "<positive-only continuous living-painting motion prompt with 1-2 separated one-way walking lanes>" \
  --backend kling \
  --mode first-last \
  --duration 15 \
  --resolution 1080p \
  --out workspace/<slug>/loop.mp4 \
  --inspect-dir workspace/<slug>/frames

# Optional alternative backend (Seedance 2.6 Flash):
atelier animate --image scene.png --motion "..." --backend seedance --duration 15 --resolution 1080p --out loop.mp4

# Optional standalone clean-plate background lock-off (only for jittery raw clips like Omni; $0):
atelier lock-background --input raw.mp4 --ref scene.png --out locked.mp4 --mask-debug mask_debug.png
```

4. **Zero-cost polish passes (apply only if raw output actually needs them):**
   - **Twinkling sky stars (\$0):** AI video models sometimes leave tiny painted stars static. If so, compute the temporal median, mask strictly to the dark sky (top-edge flood-fill + erosion away from rooflines/towers/chimneys), detect static painted star dots, and modulate each asynchronously with exact integer harmonic cycles over the loop frame count.
   - **Steady continuous snowfall (\$0):** If `first-last` snowfall pulses (`dry → burst → dry`), gently suppress 1–2 frame neutral-white burst blobs via a circular 5-tap temporal median (excluding warm lights/windows/smoke/people) and composite a seamless 3-depth painterly snowfall layer with exact integer vertical wrap cycles.
   - **Bitrate check before 1h/3h export:** Raw 15s Kling 4.0 1080p clips run ~8–11 Mbps (~3.6–4.8 GB/hr via `-c:v copy`). Check disk space (`df -h`); if you need a smaller 3h file size, do one clean high-quality re-encode of the 15s loop (`-crf 18 -maxrate 7.5M -bufsize 15M`) before stream-copy muxing.

**Full-frame visual quality gate & multi-cycle Drive preview:**
- Visually inspect `workspace/<slug>/frames/contact_sheet.png`, **zoomed walker/plaza timeline strips across 12–16 frames** (checking every crossing walker, thin details like leashes, and lamp occlusion), and full-res start/middle/end frames via `view_file` (never rely on contact-sheet thumbnails alone). Verify: `0px` locked tripod camera, rock-solid static facades (`< 0.5 MAD` raw f2f on static walls), zero disappearing/merging limbs or ghosting, clean off-screen entries/exits, and a seamless loop seam (`Start ≈ End`).
- Upload a **2-to-3-cycle preview clip** (e.g., 2×15s = 30s via `-stream_loop 1 -an -c:v copy`) to Google Drive (`atelier drive upload --file ... --subfolder "<Episode Folder Name>"`) and bookmark the link—because Drive's web player pauses between replays, a multi-cycle preview lets the owner watch the real seamless loop transition live before the 1-hour/3-hour export.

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

