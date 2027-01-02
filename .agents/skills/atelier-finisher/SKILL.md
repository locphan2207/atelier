---
name: atelier-finisher
description: 'Role skill (Stage 4) for final pre-flight QA across video, audio, framing, bitrate, and SEO copy; instant FFmpeg -c:v copy assembly into 10m/1h/3h videos; Smart TV-first YouTube metadata; Google Drive Atelier/ upload; and cumulative spend reporting in locphan2207/atelier. Use when connecting loop + soundtrack into the final deliverable.'
---
# Atelier Finisher — Final QA, Assembly & Delivery (Role 4)

Act as the final quality gate before producing and delivering the finished `10m`, `1h`, or `3h` episode (`atelier export` + Google Drive `Atelier/<Episode Name>/`). **Check everything before assembling**—never connect unverified assets into a multi-gigabyte final render.

- **Input:** Verified `workspace/<slug>/loop.mp4`, verified `workspace/<slug>/master_<duration>.m4a`, framing choice, and `workspace/<slug>/spend.json`.
- **Output:** Final `10m`/`1h`/`3h` MP4, Smart TV SEO files (`metadata.json` + `metadata.txt`), Google Drive delivery links, and final cumulative spend report.

## 1. Mandatory Pre-Flight Audit (Check Everything Before Exporting)

Verify **every single item below** before calling `atelier export`. If anything fails or wasn't checked yet, stop and resolve it (or route back to `atelier-painter`, `atelier-animator`, or `atelier-music`):

- [ ] **Video loop verified & owner-approved:** `workspace/<slug>/loop.mp4` passed `atelier-animator`'s full-frame visual inspection (0px locked camera, solid facades, zero morphing/ghosting, clean seam) AND the owner approved the multi-cycle repeat preview.
- [ ] **Soundtrack vibe & mastering verified:** `workspace/<slug>/master_<duration>.m4a` uses strictly hand-picked Google Drive tracks matching the video's vibe (zero AI music), mastered to `-15 LUFS`, 48 kHz stereo AAC, 4s crossfades, and ends cleanly at the natural ending of the last song.
- [ ] **Natural video-end sync:** Confirm `--audio` is passed to `atelier export` and **`--exact-duration` is NOT passed**, so `-shortest` loops the video cleanly until the mastered soundtrack finishes naturally, and `-map 0:v:0 -map 1:a:0` strips any embedded audio from the raw video loop.
- [ ] **Bitrate & disk-space check:** Inspect `loop.mp4` bitrate and local disk space (`df -h` + `ffprobe`):
  ```bash
  df -h /home/antigravity && ffprobe -v error -show_entries format=duration,bit_rate,size -show_entries stream=codec_name,width,height,r_frame_rate -of default=noprint_wrappers=1 workspace/<slug>/loop.mp4
  ```
  Raw 15s Kling 4.0 `1080p` clips run ~8–11 Mbps (~3.6–4.8 GB/hr via `-c:v copy`); native **`4K`** final loops run higher (~20–35 Mbps → ~9–15 GB/hr), so confirm `width×height` is `3840×2160` (when targeting a 4K master) and verify enough local disk headroom before `1h`/`3h` assembly. If you need a smaller file size (especially for `3h`), run one clean standard H.264 re-encode before stream-copy muxing (never procedural visual hacks—adjust `-maxrate`/`-bufsize` appropriately for `4K`, e.g. `18M`/`36M`, or `7.5M`/`15M` for `1080p`):
  ```bash
  ffmpeg -y -i workspace/<slug>/loop.mp4 -an -c:v libx264 -crf 18 -maxrate 18M -bufsize 36M workspace/<slug>/loop_web.mp4
  ```
- [ ] **Framing mode confirmed:** Full-bleed **frameless 16:9** is default. Only add `--slim-frame` (~3% slim gilded border) if the owner explicitly requested it—and preview a framed still first before committing to a full 1h/3h upload. Never use thick baroque frames.
- [ ] **No Shorts & no raw screenshot thumbnails:** Never pass `--with-short` or `--with-thumbnail` (both are disabled by default). Instead, create a **designer-typography editorial thumbnail** (`atelier thumbnail`, \$0 local) unless the owner prefers no custom thumbnail.

## 2. Editorial Thumbnail (`atelier thumbnail`, \$0 local)

Design a clean magazine-cover or travel-poster thumbnail using a place- and mood-matched designer font (bundled SIL OFL fonts, \$0 cost, `< 2 MB` JPEG ready for YouTube):

- **Choose a short 1–3 word place/mood masthead** (e.g. `THE ALPS`, `PRAGUE`, `AMALFI`, `KYOTO`, `MANHATTAN`) plus an optional small eyebrow line (`WINTER IN`, `THE`, `SUMMER IN`, `AUTUMN IN`). Never use trademarked publication names (like *The New Yorker*) or clickbait sentences.
- **Pick the matching preset** (`atelier thumbnail --list-presets`, 20 bundled SIL OFL presets):
  - **Cities & Magazine:** `magazine` (NYC/Art Deco, *Forum*), `art-deco` (1920s jazz marquee, *Limelight*), `milan-fashion` (Italian luxury magazine, *Bodoni Moda*), `gallery-book` (modern art book, *Instrument Serif*), `gallery-italic` (poetic twilight italic, *Instrument Serif Italic*)
  - **Europe & Architecture:** `europe` (Paris/Prague/Vienna/London, *Playfair Display*), `art-nouveau` (Montmartre/Paris cafés, *Amarante*), `central-europe` (Budapest/Prague/Kraków, *Oranienbaum*), `grand-deco` (opera halls & palaces, *Cinzel Decorative Bold*)
  - **Mountains, Parks & Folklore:** `alpine` (Swiss Alps/Nordic fjords, *Cinzel*), `national-park` (Yosemite/Banff/Rockies lodges, *National Park*), `highlands` (Scottish Highlands & misty castles, *Almendra Bold*)
  - **Coastal & Mediterranean:** `mediterranean` (Amalfi/Tuscany/Provence, *DM Serif Display Italic*), `vintage-poster` (Riviera trains & grand hotels, *Abril Fatface*), `vintage-script` (1940s coastal postcards, *Yesteryear*)
  - **Cozy Villages & Holiday:** `storybook` (Christmas villages & snowy canals, *Fraunces*), `cozy-cottage` (Cotswolds & vintage bookshops, *Young Serif*), `holiday-swash` (Christmas markets & patisseries, *Elsie Swash Caps*)
  - **East & Southeast Asia:** `kyoto` (Kyoto/Mt. Fuji gallery monograph, *Prata*), `lantern-east` (Hoi An/tea houses/lantern streets, *Viaoda Libre*)
- **Compare presets when unsure (\$0):**
  ```bash
  atelier thumbnail --input workspace/<slug>/scene.png --title "PRAGUE" --eyebrow "WINTER IN" --compare-presets --out workspace/<slug>/thumb_compare.png
  ```
- **Render the final YouTube thumbnail (`.jpg` keeps file size well under YouTube's 2 MB cap):**
  ```bash
  atelier thumbnail \
    --input workspace/<slug>/scene.png \
    --title "PRAGUE" \
    --eyebrow "WINTER IN" \
    --preset europe \
    --out workspace/<slug>/export/<slug>_thumbnail.jpg
  ```
- **Visually inspect via `view_file` before delivery:** Confirm clean legibility at small card scale, zero collision with key hero artwork or YouTube's bottom-right duration badge, and file size `< 2 MB`. Pass `--thumbnail workspace/<slug>/export/<slug>_thumbnail.jpg` to `atelier export` (or generate inline with `--thumbnail-title` / `--thumbnail-eyebrow` / `--thumbnail-preset`) so it uploads cleanly to Drive alongside the MP4.

## 3. Smart TV-First YouTube Packaging (SEO Copy Audit)

`atelier export` publishes `--title` and `--summary` **verbatim** (no auto-appended suffixes or boilerplate), so write the finished YouTube copy yourself. Title, thumbnail, and description drive discovery; tags barely matter.

- **Pick 1–2 primary keywords first** (the Smart TV search phrase a viewer would type, e.g. `Christmas TV Art`, `Frame TV Art`, `Art Screensaver`). Use them in **both** the title and the description opener.
- **Title (≤70 characters; only ~60 show in mobile search):** primary keyword first (used **once**) + evocative storybook scene/place name + 1 subtle emoji + music mood.
  - *Example (63 chars):* `Christmas TV Art | Snowy Canal Village 🎄 Vintage Christmas Jazz`
  - **No duration** (`1 Hour`, `3 Hours`): YouTube already shows it on the thumbnail badge. **No resolution claims** (`4K`, `HD`).
- **Description (the full text passed to `--summary`), in this order:**
  1. **Opener (first ~125 characters show before "more" and act as the search snippet):** start with the primary keyword and what the viewer gets, with no links. *E.g.* `Cozy Christmas TV art: a snowy canal village glows under evening lamplight while vintage Christmas jazz plays softly.`
  2. **2–3 warm, nostalgic storybook sentences** painting the scene. Weave in 2–3 related phrases (`frame TV art`, `art screensaver`, `vintage painting`, `cozy ambience`) rather than repeating the exact keyword.
  3. **TV-use hook:** a *"Transform your television into..."* line (vary the wording per episode) + a `📺 PUT IT ON YOUR TV WHILE YOU` 5-bullet lifestyle checklist.
  4. **Optional `🎵 TRACKLIST` chapters** (only when the owner wants song titles shown): timestamps computed from the mastered track order (each start = sum of previous track durations − 4s per crossfade). YouTube chapter rules: first line `0:00`, at least 3 chapters, each ≥10s.
  5. **Session chaining:** a `▶ More <mood> TV art:` link to the matching mood/season playlist when one exists. Channel boilerplate belongs in YouTube Studio's *default description*, not pasted into every episode.
  6. Close with **exactly 3 specific hashtags** (specific beats broad; e.g. `#ChristmasTVArt #ChristmasJazz #ChristmasVillage`, not `#art`). YouTube shows up to 3 next to the title.
- **Tags (`--tags`, 5–10 total):** the primary phrase + wording/spelling variants viewers actually type (`ambience`/`ambiance`, `frame tv art`/`tv frame art`, `art screensaver`) + 1–2 scene-specific terms (`christmas village`). Never stuff tags (spam policy).
- **Unique per episode:** never reuse description wording across episodes. Unique copy ranks better and avoids YouTube's repetitive/mass-produced content concerns.
- **Clean public copy gate (MUST PASS):** Confirm **zero AI model names** and **zero technical audio/video jargon** (no `-15 LUFS`, `48 kHz`, `1080p`, `H.264`, `AAC`, `ffmpeg`) appear anywhere in titles, descriptions, or tags. `atelier export` rejects both automatically and prints warnings for titles over 70 characters, duration in the title, or a hashtag count other than 3. Fix every warning before uploading.
- **Learn from real search terms:** after 7–14 days, check YouTube Studio's *"How viewers find your video"* search-terms report and reuse the phrases that bring viewers in for future titles and opener lines.

## 4. Assemble & Upload (`atelier export`)

Run instant stream-copy assembly (`-c:v copy -c:a copy`) and upload directly to Google Drive `Atelier/<Episode Folder Name>/` (`3h` is great for all-evening Smart TV playback and costs \$0 extra):

```bash
atelier export \
  --loop workspace/<slug>/loop.mp4 \
  --audio workspace/<slug>/master_1h.m4a \
  --thumbnail workspace/<slug>/export/<slug>_thumbnail.jpg \
  --out-dir workspace/<slug>/export \
  --title "<Keyword-first title, ≤70 chars, no duration>" \
  --summary "<Full description: keyword opener, storybook sentences, TV checklist, optional tracklist, playlist link, 3 hashtags>" \
  --duration 1h \
  --tags "christmas tv art,frame tv art,tv frame art,art screensaver,christmas ambience,christmas ambiance,christmas village" \
  --upload-drive \
  --drive-subfolder "<Episode Folder Name>"
```
*(Add `--slim-frame` only if explicitly requested and previewed; swap `--loop` to `loop_web.mp4` if bitrate-capped, and adjust `--audio`/`--duration` for `10m` or `3h`.)*

**Always archive the reusable loop video(s) in the episode Drive folder:** Local VM `workspace/` files are isolated to the current conversation. Always upload the master loop video (`loop.mp4`, and `loop_web.mp4` if bitrate-capped) into the same dedicated Google Drive episode folder (`Atelier/<Episode Folder Name>/`) alongside the final MP4, editorial thumbnail, and SEO files so any future session can swap music or re-export (`10m`/`1h`/`3h`) for \$0 without regenerating video:
```bash
atelier drive upload --file workspace/<slug>/loop.mp4 --subfolder "<Episode Folder Name>"
# If created:
atelier drive upload --file workspace/<slug>/loop_web.mp4 --subfolder "<Episode Folder Name>"
```

## 5. Final Verification & Delivery Handoff

1. **Verify final MP4 locally via `ffprobe`:** Confirm video + audio streams are present, video duration matches the full mastered soundtrack length (final song completes naturally), and file size is healthy.
2. **Verify `metadata.txt` / `metadata.json`:** Confirm the title is keyword-first, ≤70 characters, with no duration; the description's first ~125 characters contain the primary keyword; it ends with exactly 3 hashtags; `atelier export` printed no SEO warnings; and zero model names or technical jargon slipped into the copy.
3. **Verify Drive deliverables:** Confirm `Atelier/<Episode Folder Name>/` contains the final long-form MP4, visually inspected editorial thumbnail (`*_thumbnail.jpg`), `metadata.txt`, `metadata.json`, and the archived master loop video (`loop.mp4` / `loop_web.mp4`).
4. **Share deliverables & spend:**
   - Share/bookmark the returned Google Drive folder and file links (`Atelier/<Episode Folder Name>/`).
   - Read `workspace/<slug>/spend.json` and report the final cumulative episode spend in plain words.
   - Never commit `workspace/` media files or `spend.json` to git.

## 6. Hand Off to Publishing

Once the Drive episode folder holds the final MP4, editorial thumbnail, `metadata.json`, and `metadata.txt`, hand off to **`atelier-publisher`** (Stage 5) to put the episode on YouTube **as Private**. Never make anything Public or scheduled without the owner's explicit OK.
