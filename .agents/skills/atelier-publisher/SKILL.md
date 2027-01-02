---
name: atelier-publisher
description: 'Role skill (Stage 5) for publishing a finished episode to YouTube as Private in locphan2207/atelier. Primary mode drives the owner''s already-signed-in Chrome in a local session: downloads the final MP4 from the Drive episode folder, uploads through YouTube Studio, pastes the exact metadata, sets Music / not made for kids / Private, waits for the upload to finish, and writes a youtube.json receipt. Also covers the server-side `atelier youtube-upload` API mode when credentials exist. Use when uploading an episode to YouTube.'
---
# Atelier Publisher — YouTube Upload (Role 5)

Take a finished episode from its Google Drive folder (`Atelier/<Episode Name>/`) and put it on the owner's YouTube channel **as Private**, with the exact copy from `metadata.json`. The owner reviews and publishes it later.

- **Input:** A Drive episode folder that `atelier-finisher` completed: the final long-form `.mp4`, `metadata.json`, and `metadata.txt`.
- **Output:** A Private YouTube video with the exact title, description, and tags. A `youtube.json` receipt in the Drive folder. The video link and Studio link reported to the owner.

## 0. Hard Rules (Never Break)

1. **Private only by default.** Never choose Public, Unlisted, Schedule, or Premiere unless the owner explicitly says so for *this* episode. Never click "Publish" on a public setting.
2. **Never delete or edit existing videos** on the channel. Don't change channel settings.
3. **Copy is verbatim.** Paste the title, description, and tags exactly as in `metadata.json`. Don't rewrite them, and don't add model names, duration, or technical jargon.
4. **Stop, don't guess.** Stop and tell the owner (with a screenshot if possible) if any of these appear:
   - a sign-in, 2-Step Verification, or "verify it's you" prompt;
   - the wrong channel;
   - a copyright claim;
   - the "daily upload limit" message;
   - a Studio screen you don't recognize.
   Never try to solve sign-in checks or CAPTCHAs.
5. **One upload per episode.** Check the duplicate guard (Step 2) first. Upload several episodes one at a time, never in parallel.

## 1. Choose the Mode

| Mode | When | Needs |
|---|---|---|
| **A. Browser (default)** | The owner runs a **local** session with browser control of their own Chrome, already signed in to YouTube. Works with Brand Account channels. | The computer stays on, awake, and online until the upload reaches 100%. |
| **B. API (`atelier youtube-upload`)** | `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, and `YOUTUBE_REFRESH_TOKEN` are set and `atelier youtube-check` passes. | No browser. See Section 5. |

A remote/cloud session can't use the owner's signed-in browser. If the session is remote and has no API credentials, tell the owner to start a local session for this step.

**Before a long unattended run (Mode A):** ask the owner to keep the computer plugged in with sleep turned off (on macOS, `caffeinate -dimsu` in a terminal works while it runs). Close other heavy uploads.

## 2. Pre-flight (Mode A)

1. **Find the episode folder** in Google Drive: `Atelier/<Episode Name>/`. Open it in Chrome at drive.google.com, or use the `gdrive` CLI if it's available.
2. **Duplicate guard:**
   - If the folder already has `youtube.json`, report the link inside it and stop. Only upload again if the owner explicitly asks.
   - Also open YouTube Studio → **Content** and search for the episode title. If a video with that title already exists, stop and ask.
3. **Pick the video:** the **largest `.mp4`** in the folder. That's the long-form final; ignore `loop*.mp4` and `preview*.mp4`. Note its exact file size.
4. **Read the copy** from `metadata.json`: `title`, `description`, `tags`. Sanity-check it:
   - the title is ≤100 characters (ideally ≤70);
   - there's no `<` or `>` anywhere;
   - the description is under 5,000 characters;
   - the tags total under 500 characters.
   If anything fails, stop and hand back to `atelier-finisher`.
5. **Download the final `.mp4`** (and `*_thumbnail.jpg`/`thumbnail.jpg` if present in the Drive folder) to `~/Downloads/`. If a file with the same name and size is already there, reuse it. Wait for the download to finish, then confirm the local file size matches Drive exactly. A partial file must never be uploaded.

## 3. Upload in YouTube Studio (Mode A)

1. Open **studio.youtube.com**. Check that the channel name and avatar (top right) are the owner's channel, which is a Brand Account. If not, use **Switch account** to select it. If you're unsure which channel is right, stop and ask.
2. Click **Create → Upload videos → Select files** and choose the downloaded `.mp4` from `~/Downloads/`.
3. **Details** page:
   - **Title:** clear the auto-filled filename, then paste `title`.
   - **Description:** paste `description` exactly, keeping line breaks and the 3 closing hashtags.
   - **Thumbnail:** if the Drive episode folder contains a custom editorial thumbnail (`*_thumbnail.jpg` / `thumbnail.jpg`, `< 2 MB`) or the owner provided one, click **Upload file** and select it; otherwise leave it alone.
   - **Playlists:** add one only if the owner named it.
   - **Audience:** select **"No, it's not made for kids."**
   - Click **Show more**:
     - **Tags:** paste the `tags` list, comma-separated.
     - **Altered content:** follow the owner's standing choice of no disclosure for these stylized, painterly scenes. If an episode is photorealistic, ask the owner before answering.
     - **Language:** English.
     - **Category:** **Music**.
     - Leave everything else at its default.
4. **Video elements:** skip (no end screens or cards) → **Next**.
5. **Checks:** let them run. A copyright claim → stop and report. "No issues found" or still-running checks are fine for a Private save.
6. **Visibility:** select **Private** → **Save**.
7. **Wait for the upload to reach 100%.** Keep the tab open; the upload stops if it closes. "Processing HD" after 100% is normal and doesn't need the tab. If progress doesn't move for 15+ minutes, or an error appears, stop and report. Don't start a second upload.

## 4. Verify, Receipt, Report

1. **Verify in Studio → Content:**
   - the new video shows the exact title, visibility **Private**, and a duration matching the final MP4;
   - the details page shows category Music and "not made for kids".
2. **Copy the video ID** from the Studio URL (`studio.youtube.com/video/<id>/edit`).
3. **Write `youtube.json`** and upload it into the same Drive episode folder. Use the same fields the API mode writes:
   ```json
   {
     "video_id": "<id>",
     "url": "https://youtu.be/<id>",
     "studio_url": "https://studio.youtube.com/video/<id>/edit",
     "title": "<exact title>",
     "privacy": "private",
     "publish_at": null,
     "source_video": "<final mp4 filename>",
     "source_bytes": "<file size in bytes>",
     "uploaded_at": "<ISO 8601 time>",
     "upload_status": "uploaded",
     "processing_state": "processing | processed",
     "method": "studio-browser"
   }
   ```
4. **Report to the owner in plain words:**
   - the `youtu.be` link and the Studio link;
   - that the video is **Private**;
   - the processing status;
   - any warnings seen.
   Offer to delete the downloaded MP4 from `~/Downloads/` to free space, but **ask first**.

## 5. API Mode (`atelier youtube-upload`, no browser)

Use this when the YouTube OAuth credentials are set. They're raw env secrets; never print them. Defaults: Private, category Music (`10`), not made for kids, English.

```bash
atelier youtube-check                                             # confirms the channel
atelier youtube-upload --drive-folder "<Episode Name>"            # private; auto-picks *_thumbnail.jpg if in Drive
# optional: --playlist-id PL... --thumbnail thumb.jpg --no-thumbnail --no-wait
atelier youtube-check --video-id <id>                             # later status check
```

- **What the command does:**
  - picks `metadata.json`, the largest `.mp4`, and any `*_thumbnail.jpg` / `thumbnail.jpg` (unless `--no-thumbnail`) in the Drive folder;
  - re-runs the clean-copy gate;
  - uploads in resumable 64 MiB chunks, resuming after drops or restarts;
  - writes `youtube.json` to Drive right after the upload, then updates it once processing finishes.
  - An existing `youtube.json` blocks a re-upload unless `--force` is passed. Only use `--force` when the owner asks.
- `--privacy public|unlisted` and `--publish-at <ISO time with offset>` (needs `private`) only with the owner's explicit OK.
- **Login limits:**
  - Brand Account channels need an OAuth app Google has reviewed. An unreviewed app in "Testing" issues logins that expire after 7 days.
  - If the token is rejected, tell the owner and fall back to Mode A.
- **Quota:** about 100 uploads per day; a playlist add or custom thumbnail costs extra. On a quota error, stop and retry the next day (the quota resets at midnight Pacific).
