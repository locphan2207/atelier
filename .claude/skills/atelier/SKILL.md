---
name: atelier
description: 'End-to-end chat-first workflow for producing 10m/1h/3h ambient living-scene YouTube episodes (any visual style: anime, cartoon, realistic, painterly, 3D, etc.), 9:16 Shorts, thumbnails, SEO metadata, and reusable library assets in locphan2207/atelier. Use when creating a new ambient episode, generating reference-matched 16:9 artwork/scenes, animating locked-camera seamless video loops, extracting reusable transparent assets, mastering -15 LUFS soundtracks, or uploading episodes to Google Drive Atelier/.'
---
# Atelier — Ambient Living Scene Production Workflow

Follow this exact chat-first workflow inside `/home/antigravity/locphan2207/atelier` for every episode—supporting **any visual style** (anime, cartoon, realistic/cinematic, oil painting, watercolor, gouache, 3D, woodblock, etc.).

## Hard Guardrails

1. **Clarify style & specs before generating:** If the owner does not provide a reference image or leaves key creative choices unspecified, ask concise clarifying questions (using `ask_question` or a short list) before proposing paid generation. Never ask about details the owner already specified.
2. **Always ask before paid Vertex AI generation spend:** Before calling `atelier painting`, `atelier extract-asset --prompt`, `atelier veo-loop`, or `atelier compose-music`, state the exact number of paid API calls (image / video / music) and wait for the owner's go-ahead.
3. **Visual inspection gate before proceeding or delivering:**
   - After generating a base 16:9 scene or extracted asset, inspect it with `view_file` and confirm with the owner before animating.
   - After generating a video loop, run `atelier inspect-frames` and inspect `contact_sheet.png` plus the first/last frames with `view_file` to verify: locked-off static tripod camera (zero pan/zoom/drift), consistent art style and texture, zero morphing, and a clean seamless loop. Never deliver uninspected video.
4. **Framing:** Full-bleed frameless 16:9 by default. Only apply the ~3% slim gilded frame (`--slim-frame`) when requested; never use thick baroque frames.
5. **No model names in published outputs:** Never include AI model names in YouTube titles, descriptions, tags, commit messages, or PR descriptions.
6. **Never commit media binaries or secrets to git:** Keep all working renders in `workspace/<episode-slug>/` (gitignored). Only commit `library/catalog.json` updates or code/doc changes.

## Step-by-Step Production Flow

### 0. Creative Intake & Setup Check
If no reference image is attached and the visual style or episode specs are open, ask only for what's missing in one quick turn:
- **Visual style:** e.g., anime, cartoon, realistic/cinematic, oil painting, watercolor, 3D/clay, etc. (or ask if they want to attach a reference image).
- **Scene & ambient motion:** setting, time of day, weather, and subtle motion elements (rain, snow, steam, flickering lamps, swaying trees, ripples).
- **Soundtrack & duration:** music style (vintage jazz, lo-fi, acoustic, ambient) + target duration (`10m`, `1h`, or `3h`).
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

When the owner attaches a reference image, **always follow these reference-matching rules before generating**:
1. **Clean the reference first:** Inspect the image with `view_file` and crop out any screenshot pillarbox/letterbox bars or watermarks into `workspace/<slug>/refs/style_ref.png` before passing `--ref`.
2. **Lock the reference's exact visual DNA in `--style`:** Don't rely on generic style labels alone. Explicitly match and describe:
   - **Perspective & flatness** (e.g., flat 2D straight-on Advent-calendar / folk-art elevation vs. 3D vanishing-point depth—never let a flat vintage illustration drift into crisp modern 3D perspective).
   - **Surface & edge softness** (e.g., soft hazy brushwork, aged matte paper/canvas grain, feathered edges—explicitly forbid crisp modern digital ink outlines or vector-like sharpness when matching an old drawing/painting).
   - **Value contrast & lighting bloom** (e.g., very dark charcoal-pine night sky vs. washed-out grey mist; warm amber window glow blooming into cream-tinted snow rather than stark pure white).
   - **Atmospheric density** (e.g., heavy all-over falling snow/rain drifting across sky, facades, AND foreground—not sparse dots only in the sky).
3. **Keep the composition 100% original:** Use the reference strictly for visual style, patina, lighting, and atmosphere—design a **fresh layout and architectural/subject arrangement** so we never copy another creator's scene.
4. **Avoid negative `"NO text"` phrasing on signs:** Writing `"NO text"` in image prompts often causes the model to literally paint the word `"NO"` on signs. Instead, describe **positive visual replacements** (e.g., *"plain painted wooden shop fascias decorated with evergreen garlands and ribbons"*).

```bash
atelier painting \
  --prompt "<detailed original scene description>" \
  --style "<exact visual DNA: medium, perspective flatness, edge softness, contrast, patina, atmospheric density>" \
  --ref workspace/<slug>/refs/style_ref.png \
  --out workspace/<slug>/scene.png
```
Visually inspect `workspace/<slug>/scene.png` via `view_file` (comparing side-by-side against `style_ref.png` for patina, contrast, snow/atmosphere density, and originality) and get the owner's approval before animating.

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
Use `--mode first-last` (native First-Frame = Last-Frame seamless loop) by default, or `--mode crossfade` (automatically runs FFmpeg soft-crossfade looping):
```bash
atelier veo-loop \
  --image workspace/<slug>/scene.png \
  --motion "<subtle ambient scene motion only>" \
  --mode first-last \
  --duration 8 \
  --resolution 1080p \
  --out workspace/<slug>/loop.mp4 \
  --inspect-dir workspace/<slug>/frames
```
Visually inspect `workspace/<slug>/frames/contact_sheet.png` (and first/last frames) via `view_file`. If camera drift, morphing, or a bad seam appears, adjust the motion prompt or switch to `--mode crossfade` before proceeding.

### 4. Compose & Master Soundtrack (Ask Before Spend if Generating)
Either reuse tracks from `Atelier/Library/Music/` or generate 4 complementary tracks (vintage jazz, lo-fi, acoustic, ambient, etc.):
```bash
atelier compose-music \
  --out-dir workspace/<slug>/music \
  --count 4 \
  --prefix <slug>_music \
  --upload-library --tags "ambient,cozy"
```
Master to `-15 LUFS`, 48 kHz stereo 192k AAC with 4-second equal-power crossfades:
```bash
atelier master-audio \
  --tracks workspace/<slug>/music/*.wav \
  --out workspace/<slug>/master_1h.m4a \
  --duration 1h \
  --crossfade 4.0 \
  --lufs -15.0
```

### 5. Instant Stream-Copy Export & Google Drive Delivery
Assembles `10m` / `1h` / `3h` MP4 via `-c:v copy -c:a copy`, exports a 9:16 YouTube Short, thumbnail PNG, and clean SEO metadata (`metadata.json` + `metadata.txt`), and uploads everything to Google Drive `Atelier/<Episode Name>/`:
```bash
atelier export \
  --loop workspace/<slug>/loop.mp4 \
  --audio workspace/<slug>/master_1h.m4a \
  --painting workspace/<slug>/scene.png \
  --out-dir workspace/<slug>/export \
  --title "<Episode Title>" \
  --summary "<Scene description with zero model names>" \
  --duration 1h \
  --tags "ambient scene,cozy ambience,ambient tv" \
  --upload-drive \
  --drive-subfolder "<Episode Folder Name>"
```
Add `--slim-frame` if the owner requested the ~3% slim gilded frame overlay. Share the returned Google Drive links with the owner.
