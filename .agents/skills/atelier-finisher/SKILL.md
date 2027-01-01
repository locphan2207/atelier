---
name: atelier-finisher
description: 'Role skill (Stage 4) for final pre-flight QA across video, audio, framing, bitrate, and SEO copy; instant FFmpeg -c:v copy assembly into 10m/1h/3h videos; Smart TV-first YouTube metadata; Google Drive Atelier/ upload; unattended private YouTube upload via the Data API; and cumulative spend reporting in locphan2207/atelier. Use when connecting loop + soundtrack into the final deliverable.'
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
  Raw 15s Kling 4.0 1080p clips run ~8–11 Mbps (~3.6–4.8 GB/hr via `-c:v copy`). If you need a smaller file size (especially for `3h`), run one clean standard H.264 re-encode before stream-copy muxing (never procedural visual hacks):
  ```bash
  ffmpeg -y -i workspace/<slug>/loop.mp4 -an -c:v libx264 -crf 18 -maxrate 7.5M -bufsize 15M workspace/<slug>/loop_web.mp4
  ```
- [ ] **Framing mode confirmed:** Full-bleed **frameless 16:9** is default. Only add `--slim-frame` (~3% slim gilded border) if the owner explicitly requested it—and preview a framed still first before committing to a full 1h/3h upload. Never use thick baroque frames.
- [ ] **No Shorts & no screenshot thumbnails:** Never pass `--with-short` or `--with-thumbnail` (both are disabled by default). Only create a custom-designed thumbnail if the owner explicitly asks for one.

## 2. Smart TV-First YouTube Packaging (SEO Copy Audit)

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

## 3. Assemble & Upload (`atelier export`)

Run instant stream-copy assembly (`-c:v copy -c:a copy`) and upload directly to Google Drive `Atelier/<Episode Folder Name>/` (`3h` is great for all-evening Smart TV playback and costs \$0 extra):

```bash
atelier export \
  --loop workspace/<slug>/loop.mp4 \
  --audio workspace/<slug>/master_1h.m4a \
  --out-dir workspace/<slug>/export \
  --title "<Keyword-first title, ≤70 chars, no duration>" \
  --summary "<Full description: keyword opener, storybook sentences, TV checklist, optional tracklist, playlist link, 3 hashtags>" \
  --duration 1h \
  --tags "christmas tv art,frame tv art,tv frame art,art screensaver,christmas ambience,christmas ambiance,christmas village" \
  --upload-drive \
  --drive-subfolder "<Episode Folder Name>"
```
*(Add `--slim-frame` only if explicitly requested and previewed; swap `--loop` to `loop_web.mp4` if bitrate-capped, and adjust `--audio`/`--duration` for `10m` or `3h`.)*

**Always archive the reusable loop video(s) in the episode Drive folder:** Local VM `workspace/` files are isolated to the current conversation. Always upload the master loop video (`loop.mp4`, and `loop_web.mp4` if bitrate-capped) into the same dedicated Google Drive episode folder (`Atelier/<Episode Folder Name>/`) alongside the final MP4 and SEO files so any future session can swap music or re-export (`10m`/`1h`/`3h`) for \$0 without regenerating video:
```bash
atelier drive upload --file workspace/<slug>/loop.mp4 --subfolder "<Episode Folder Name>"
# If created:
atelier drive upload --file workspace/<slug>/loop_web.mp4 --subfolder "<Episode Folder Name>"
```

## 4. Final Verification & Delivery Handoff

1. **Verify final MP4 locally via `ffprobe`:** Confirm video + audio streams are present, video duration matches the full mastered soundtrack length (final song completes naturally), and file size is healthy.
2. **Verify `metadata.txt` / `metadata.json`:** Confirm the title is keyword-first, ≤70 characters, with no duration; the description's first ~125 characters contain the primary keyword; it ends with exactly 3 hashtags; `atelier export` printed no SEO warnings; and zero model names or technical jargon slipped into the copy.
3. **Verify reusable loop archived in Drive:** Confirm `Atelier/<Episode Folder Name>/` contains the final long-form MP4, `metadata.txt`, `metadata.json`, and the archived master loop video (`loop.mp4` / `loop_web.mp4`).
4. **Share deliverables & spend:**
   - Share/bookmark the returned Google Drive folder and file links (`Atelier/<Episode Folder Name>/`).
   - Read `workspace/<slug>/spend.json` and report the final cumulative episode spend in plain words.
   - Never commit `workspace/` media files or `spend.json` to git.

## 5. Publish to YouTube (`atelier youtube-upload`)

Uploads run unattended through the YouTube Data API—no browser, no computer left on. Uploads are free (no Vertex spend), but **every upload defaults to Private**.

- **Privacy rule (MUST):** keep the default `--privacy private`. Use `--privacy public`, `unlisted`, or `--publish-at` **only with the owner's explicit OK for that episode**. `--publish-at` needs `private` and a future ISO time with an offset (e.g. `2027-01-05T18:00:00-08:00`).
- **Fixed settings:** category Music (`10`), made for kids = No, English title/audio language.
- **Credentials:** `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` (raw env secrets; never print them). Check with `atelier youtube-check` first. If the token is rejected, ask the owner to create a new refresh token in the OAuth Playground (the OAuth app must stay **In production**, or tokens expire after 7 days).

```bash
atelier youtube-check
atelier youtube-upload --drive-folder "<Episode Folder Name>"          # private, waits for processing
# optional: --playlist-id PL... --thumbnail thumb.png --no-wait
atelier youtube-check --video-id <id>                                  # later status check
```

- **What it does:** finds `metadata.json` and the largest `.mp4` in `Atelier/<Episode Folder Name>/`, downloads them, re-runs the clean-copy gate (blocks model names, jargon, over-limit title/description/tags), uploads in resumable 64 MiB chunks (retries and resumes after drops or restarts), writes a `youtube.json` receipt to the Drive folder **right after the upload**, then waits for YouTube processing and updates the receipt.
- **Duplicate guard:** if `youtube.json` already exists in the folder, the command prints it and stops. Only pass `--force` when the owner asks to upload again.
- **Quota:** about 100 uploads per day; a playlist add or custom thumbnail costs extra quota. On a quota error, stop and retry the next day (resets at midnight Pacific).
- **Report to the owner:** the `https://youtu.be/<id>` link, the Studio link, privacy, and processing status. Never publish on their behalf without a clear OK.
