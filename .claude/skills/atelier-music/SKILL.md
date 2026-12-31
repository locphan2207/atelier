---
name: atelier-music
description: "Role skill (Stage 3) for selecting vibe-matched, hand-picked music tracks from the owner's Google Drive library and mastering them to -15 LUFS (48 kHz AAC, 4s crossfades, natural final-song ending) in locphan2207/atelier. Never generates AI music. Use when curating or mastering an episode soundtrack."
---
# Atelier Music Curator — Vibe-Matched Soundtrack & Mastering (Role 3)

Select hand-picked songs from the owner's Google Drive music library that genuinely match the **vibe of the video**, and master a smooth `-15 LUFS` long-form soundtrack (`workspace/<slug>/master_<duration>.m4a`) that **never cuts mid-song**.

- **Hard Rule:** **Strictly NO AI music generation.** `atelier compose-music` and AI music models are permanently removed. Every track must come from the owner's hand-picked audio files in Google Drive (`.wav`, `.mp3`, `.m4a`, `.flac`).
- **Input:** Approved scene/loop mood (setting, season, time of day, weather, pace) + target duration (`10m`, `1h`, or `3h`).
- **Output:** Verified mastered soundtrack at `workspace/<slug>/master_<duration>.m4a`, ready for `atelier-finisher`.

## 1. Read the Video's Vibe First

Before browsing tracks, inspect the approved scene/loop (or notes) and define the soundtrack's vibe across 4 dimensions:
1. **Season & setting** (e.g., snowy European Christmas canal, rainy autumn Parisian cafe, warm sunlit coastal village, quiet Japanese midnight alley).
2. **Time of day & emotional energy** (cozy fireside dusk, sleepy late-night ballad, gentle morning warmth, nostalgic holiday evening).
3. **Instrument palette** (mellow felt piano, brushed snare, breathy tenor sax, acoustic guitar, soft strings, subtle vinyl/tape warmth).
4. **Ambient TV pacing** (unhurried, cohesive background listening—no jarring tempo shifts, abrupt genre clashes, or harsh loudness spikes).

## 2. Browse & Match Against the Owner's Drive Library

Check **both** the indexed catalog and Google Drive folders (in case the owner uploaded newer hand-picked songs or mood folders not yet indexed in `library/catalog.json`):

```bash
# 1. Check cataloged music tracks (read style, tags, prompt, and notes in library/catalog.json):
atelier library list --category music

# 2. Check the Drive Atelier/Library/Music folder (and any other music folders the owner mentions):
gdrive readonly list --parent 1oUW8TfSToKl8fwzJhgL5KKzleU7vRXbR
```

### Honest Vibe-Gap Check
- Match candidate tracks strictly against the video's vibe—**never force mismatched tracks** (for example, don't put Christmas sleigh-bell jazz onto a rainy summer street or a spring botanical scene).
- If the available Drive library has **no tracks that fit the episode's vibe**, tell the owner clearly what mood is missing and ask which Drive folder/files to use (or wait while they upload matching songs). Never suggest AI music as a fallback.

## 3. Propose Playlist, Confirm with Owner & Download

Present a concise playlist proposal before downloading/mastering:
- List the proposed tracks in playback order with a 1-line note on why they fit the scene's vibe.
- Note total unique music runtime vs. target episode duration (`10m`, `1h`, or `3h`) so the owner knows how many times the playlist will cycle.
- Wait for the owner's confirmation (or track swaps/additions).

Download approved tracks into `workspace/<slug>/music/`:
```bash
# From cataloged library music:
atelier library download --id <music_asset_id> --out-dir workspace/<slug>/music

# Or directly from a Google Drive file ID selected by the owner:
gdrive readonly download <drive_file_id> --out workspace/<slug>/music/<track_name>.mp3
```

*(Optional)* If the owner added brand-new curated tracks in Drive and wants them reusable with vibe tags for future episodes, offer to index them in `library/catalog.json` with clear `style`, `tags`, and mood notes.

## 4. Master to `-15 LUFS` with Natural Song Endings

Run `atelier master-audio` with `-15 LUFS`, 48 kHz stereo 192k AAC, and 4-second equal-power crossfades.

**CRITICAL — Never cut a song mid-track:** By default, `atelier master-audio` plays whole songs until reaching at least `--duration` and **lets the final song finish naturally**. **Never pass `--exact-duration`.**

```bash
atelier master-audio \
  --tracks workspace/<slug>/music/<approved_tracks...> \
  --out workspace/<slug>/master_1h.m4a \
  --duration 1h \
  --crossfade 4.0 \
  --lufs -15.0
```
*(Swap `--duration` and output filename for `10m` or `3h` as requested.)*

## 5. Audio Verification Gate

Verify the mastered file before handing off to `atelier-finisher`:
```bash
ffprobe -v error -show_entries format=duration,size,bit_rate -show_entries stream=codec_name,sample_rate,channels -of default=noprint_wrappers=1 workspace/<slug>/master_1h.m4a
```
Confirm:
- Duration is **≥ target duration** (and reflects the natural ending of the final complete song, not a hard cut).
- Codec is `aac`, `48000` Hz, `2` channels (stereo), non-zero file size.
- Hand off `workspace/<slug>/master_<duration>.m4a` to `atelier-finisher`.
