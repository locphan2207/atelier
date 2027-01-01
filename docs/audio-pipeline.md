# Audio Pipeline & Instant Stream-Copy Export

## 1. Curated Soundtracks from Google Drive (No AI Music Generation)

- AI music generation (`atelier compose-music`) is permanently disabled/removed.
- Soundtracks come strictly from the owner's hand-picked music files stored in Google Drive (cataloged in `Atelier/Library/Music/` or episode folders), downloaded locally into `workspace/<slug>/music/` before mastering.

## 2. `-15 LUFS` Mastering (`atelier master-audio`)

- Normalizes all input tracks to 48 kHz stereo.
- Joins multiple tracks with smooth 4-second triangular equal-power crossfades (`acrossfade=d=4.00:c1=tri:c2=tri`).
- Loops whole tracks cleanly to reach at least the target duration (`10m` = 600s, `1h` = 3600s, `3h` = 10800s, or custom seconds) and **always lets the final song finish naturally** instead of cutting mid-song (pass `--exact-duration` only if a strict hard trim is needed).
- Optionally blends an ambient SFX bed (fireplace crackle, soft rain, winter wind) at `-24 dB` (fading out smoothly as the final song ends).
- Applies broadcast loudness normalization (`loudnorm=I=-15.0:TP=-1.5:LRA=11`), gentle opening fade-in, and encodes to 48 kHz 192 kbps stereo AAC (`.m4a`) with `+faststart`.

## 3. Instant Zero-Re-Encode Long-Form Export (`atelier export`)

- Uses FFmpeg `-stream_loop -1 -c:v copy -c:a copy -shortest` when audio is provided so a verified seamless loop assembles into a **10-minute, 1-hour, or 3-hour** MP4 in seconds with zero generation loss, and **stops the video right when the final song finishes** (never cutting the music early).
- Outputs alongside the long-form MP4:
  - **YouTube SEO Metadata** (`metadata.json` and `metadata.txt`: title, description, tags). `--title` and `--summary` are published verbatim, model names and technical jargon are rejected, and `SEO warning:` lines flag titles over 70 characters, duration or resolution in the title, or a hashtag count other than 3.
- Passing `--upload-drive --drive-subfolder "<Episode Name>"` uploads all deliverables directly to Google Drive `Atelier/<Episode Name>/`.
