# Audio Pipeline & YouTube Release Builder (`engine/audio_master.py`)

## 1. Soundtrack Strategy (Avoiding Repetitious-Content Rejection)

- **1-hour video (v1 default):** 18–20 distinct 3-minute instrumental tracks (~60 min of unique music, zero track repeats).
- **3-hour video (scale-up):** 40–50 distinct tracks (~2.5–3 hours).
- **Sources:**
  - Built-in Vertex AI music generation (`engine/vertex_client.py`) on `atelier-living-art`, or
  - Drag-and-drop commercial-licensed tracks (`.wav`, `.mp3`, `.m4a`, `.flac`) uploaded via the Web Studio.

## 2. Automated Mastering Chain (FFmpeg)

1. **Per-track decode & sample-rate lock:** Resample all inputs to `48000 Hz` stereo (`48 kHz` ensures universal Smart TV, browser, and Google Drive playback compatibility).
2. **Smooth crossfades:** Join consecutive tracks using 4-second equal-power triangular crossfades (`acrossfade=d=4:c1=tri:c2=tri`).
3. **Optional ambient SFX bed:** Loop a subtle fireplace crackle or winter breeze track mixed at `-24 dB` underneath the music.
4. **Broadcast loudness normalization:** Target `-15 LUFS`, true peak `-1.5 dBTP`, `LRA 11` (`loudnorm=I=-15:TP=-1.5:LRA=11`) with smooth `1.5s` fade-in and `3.0s` fade-out.
5. **Encode:** `AAC-LC 192 kbps @ 48 kHz`.

## 3. Instant 1-Hour / 3-Hour Assembly & Shorts Export

- **Zero-re-encode video looping:** Encode the 20-second mathematically seamless visual loop once (`libx264`, `yuv420p`, `CRF 18`, `+faststart`), then mux with the mastered 1h/3h audio track via:
  ```bash
  ffmpeg -stream_loop -1 -i master_20s.mp4 -i audio_1h.m4a \
    -map 0:v:0 -map 1:a:0 -t 3600 -c:v copy -c:a copy -movflags +faststart release_1h.mp4
  ```
  This completes a 1-hour 1080p render in under 1 minute (~1.8–2.5 GB) and a 4K render in ~2 minutes (~5–9 GB).
- **9:16 YouTube Short (`1080×1920`, 15–20s):** Automatically crops a vertical highlight with a slow gentle horizontal pan across the living boulevard + 20s jazz highlight to drive discovery traffic to the long-form upload.
