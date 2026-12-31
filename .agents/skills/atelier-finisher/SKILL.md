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
  Raw 15s Kling 4.0 1080p clips run ~8–11 Mbps (~3.6–4.8 GB/hr via `-c:v copy`). If you need a smaller file size (especially for `3h`), run one clean standard H.264 re-encode before stream-copy muxing (never procedural visual hacks):
  ```bash
  ffmpeg -y -i workspace/<slug>/loop.mp4 -an -c:v libx264 -crf 18 -maxrate 7.5M -bufsize 15M workspace/<slug>/loop_web.mp4
  ```
- [ ] **Framing mode confirmed:** Full-bleed **frameless 16:9** is default. Only add `--slim-frame` (~3% slim gilded border) if the owner explicitly requested it—and preview a framed still first before committing to a full 1h/3h upload. Never use thick baroque frames.
- [ ] **No Shorts & no screenshot thumbnails:** Never pass `--with-short` or `--with-thumbnail` (both are disabled by default). Only create a custom-designed thumbnail if the owner explicitly asks for one.

## 2. Smart TV-First YouTube Packaging (SEO Copy Audit)

Draft `--title`, `--summary`, and `--tags` to maximize Smart TV ambient discovery while keeping copy warm and human:

- **Title formula:** Front-load the high-volume Smart TV search phrase + an evocative storybook scene/place name + 1 subtle emoji + mood/music style.
  - *Example:* `Christmas TV Art | A Snowy Christmas by the Canal 🎄 Vintage TV Art & Christmas Jazz`
- **Description formula (via `--summary` / `metadata.txt`):**
  1. Lead with 2–3 warm, nostalgic storybook sentences painting the scene.
  2. Add a *"Transform your television into..."* hook + a `📺 PUT IT ON YOUR TV WHILE YOU` 5-bullet lifestyle checklist.
  3. Close with **3 focused hashtags** (e.g., `#ChristmasTVArt #ChristmasJazz #ChristmasVillage`).
- **Clean public copy gate (MUST PASS):** Confirm **zero AI model names** and **zero technical audio/video jargon** (no `-15 LUFS`, `48 kHz`, `1080p`, `H.264`, `AAC`, `ffmpeg`) appear anywhere in titles, descriptions, or tags.

## 3. Assemble & Upload (`atelier export`)

Run instant stream-copy assembly (`-c:v copy -c:a copy`) and upload directly to Google Drive `Atelier/<Episode Folder Name>/` (`3h` is great for all-evening Smart TV playback and costs \$0 extra):

```bash
atelier export \
  --loop workspace/<slug>/loop.mp4 \
  --audio workspace/<slug>/master_1h.m4a \
  --out-dir workspace/<slug>/export \
  --title "<Episode Title>" \
  --summary "<Warm storybook scene description with zero model names or technical jargon>" \
  --duration 1h \
  --tags "ambient scene,cozy ambience,ambient tv" \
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
2. **Verify `metadata.txt` / `metadata.json`:** Spot-check that zero model names or technical jargon slipped into the generated YouTube copy.
3. **Verify reusable loop archived in Drive:** Confirm `Atelier/<Episode Folder Name>/` contains the final long-form MP4, `metadata.txt`, `metadata.json`, and the archived master loop video (`loop.mp4` / `loop_web.mp4`).
4. **Share deliverables & spend:**
   - Share/bookmark the returned Google Drive folder and file links (`Atelier/<Episode Folder Name>/`).
   - Read `workspace/<slug>/spend.json` and report the final cumulative episode spend in plain words.
   - Never commit `workspace/` media files or `spend.json` to git.
