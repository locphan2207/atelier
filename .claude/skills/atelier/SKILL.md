---
name: atelier
description: 'End-to-end chat-first coordinator for producing 10m/1h/3h ambient living-scene YouTube episodes in locphan2207/atelier. Orchestrates the 5 role skills (atelier-painter, atelier-animator, atelier-music, atelier-finisher, atelier-publisher) in order and enforces shared production guardrails. Use when starting a full ambient episode from scratch.'
---
# Atelier — Episode Production Coordinator

Use this skill to run a full ambient living-scene episode end-to-end inside `/home/antigravity/locphan2207/atelier`. Load each role skill via `lookup_skill` as you enter its stage so only the active role's checklists are in focus.

## Role Pipeline (Run in Order)

1. **Base Painting — `atelier-painter`**
   - Creative intake (House Style Menu or pure-material reference swatches), check `atelier library`, generate the **complete, full-vibe native `4K` 16:9 base painting** (`--size 4K` default → `~5504×3072`, `workspace/<slug>/scene.png`) with genuine handmade physical materiality scaled for **75"–85" (~6-foot) Smart TVs**—including people, vehicles, fireworks, stars, smoke, and lights to lock both layout/vibe and the art-style bible (plus optional `atelier extract-asset`). Inspect both full frame and 100% native-pixel crops.
   - **Gate:** Owner approves `workspace/<slug>/scene.png`.
2. **Motion & Seamless Loop — `atelier-animator`**
   - Study the complete `scene.png` and **design the motion plan first**—animating **existing objects from `scene.png` without adding new unrequested objects** (overall choreography, stationary vs. pass-through people, fireworks/smoke event order & timing, vehicle stay-vs-move physical & viewing rules, blinking stars/lights).
   - Keep hero moving vehicles and distinct subjects (plus their painted smoke/plumes and falling snow/rain) **directly in Frame 0 (`scene.png`)** using single-clip `--mode first-last` (`Start = End = scene.png`) so both departure and re-entry stay pixel-locked to `scene.png`'s exact brushwork; only run `atelier edit --size 4K` → `workspace/<slug>/scene_frame0.png` to remove transient bursts (fireworks) or generic crowd walkers that must enter an empty lane from scratch.
   - **Two-stage animation flow:** first run a full-duration `1080p` motion proof (`--mode first-last` for hero crossing vehicles/subjects, clear skies, pass-through lanes, or fireworks; `--mode crossfade` for active snow/rain with stationary-only subjects → `workspace/<slug>/loop_1080p.mp4`), inspect frames + share a 2–3-cycle silent repeat preview for owner approval; once approved (or when the owner explicitly skips the proof pass), run the native **`4K` final loop** (`--resolution 4k` → `workspace/<slug>/loop.mp4`), run full-frame visual inspection + 1-attempt stop rule on the `4K` output, and archive `loop.mp4` + repeat preview into the dedicated Google Drive episode folder (`Atelier/<Episode Name>/`).
   - **Gate:** Owner verifies and approves the seamless repeat loop (`1080p` proof and final `4K` master).
3. **Vibe-Matched Soundtrack — `atelier-music`**
   - Match the episode's mood against `library/catalog.json` and the owner's hand-picked Google Drive music folders (never AI music), confirm playlist order, and master `-15 LUFS` / 48 kHz AAC with 4s crossfades and a natural final-song ending (`workspace/<slug>/master_<duration>.m4a`).
   - **Gate:** Owner confirms track selection and mastered audio passes verification.
4. **Final QA, Editorial Thumbnail, Assembly & Delivery — `atelier-finisher`**
   - Run the full pre-flight audit across video (`4K` resolution/bitrate), audio, framing, bitrate/disk, and SEO copy; design and visually inspect a place/mood-matched editorial thumbnail via `atelier thumbnail` (\$0 local); assemble the `10m`/`1h`/`3h` `4K` video via `-c:v copy` (`atelier export`), upload the final video, editorial thumbnail, SEO files, and reusable master loop video (`loop.mp4`, plus `loop_web.mp4` if created) to Google Drive `Atelier/<Episode Name>/` so future chats can remake or re-music the episode for \$0, bookmark links, and report cumulative spend from `workspace/<slug>/spend.json`.
5. **Publish to YouTube — `atelier-publisher`**
   - Upload the final MP4 (and editorial thumbnail if present) from the Drive episode folder to YouTube **as Private** with the exact `metadata.json` copy (Music category, not made for kids), either through the owner's signed-in Chrome in a local session or via `atelier youtube-upload` when API credentials exist; write `youtube.json` into the Drive folder and report the links.
   - **Gate:** Owner reviews the Private video and publishes it themselves (Public or scheduled only with explicit OK).

*(If the user only wants one stage—e.g. animating an existing painting, swapping music, or re-exporting to 3h—jump straight to that role skill directly. For authoring new Suno playlist prompts outside Atelier before uploading chosen WAVs to Google Drive for `atelier-music`, use the optional standalone `atelier-songwriter` skill—it writes prompts only and never calls AI music APIs.)*

## Global Hard Guardrails (Apply to Every Role)

1. **Always ask before paid AI generation spend:** Before `atelier painting` (**~\$0.15/image at `4K` default**, ~\$0.10 at `2K`, ~\$0.07 at `1K`), `atelier edit` (**~\$0.15/edit at `4K`**), `atelier extract-asset --prompt` (~\$0.04–\$0.07/image), or `atelier animate` (Kling 4.0 `1080p` proof: ~\$0.235/s → **~\$3.53/15s**; Kling 4.0 `4K` final: ~\$0.549/s → **~\$8.24/15s**; Seedance 2.6 Flash 1080p: ~\$0.41/s; Omni 1.2 Flash: ~\$0.10/s), state the exact call count and estimated USD cost and wait for the owner's go-ahead. Every paid CLI call auto-logs to `workspace/<slug>/spend.json`.
2. **Hard 1-attempt video stop rule:** Never run `720p` or short-clip test drafts, and **never auto-retry video generation**. If a video roll (`1080p` proof or `4K` final) has *any* defect, stop immediately, report cumulative spend from `workspace/<slug>/spend.json`, and diagnose with the owner.
3. **True video models only — zero procedural visual hacks:** Ship only raw pixels from true video models plus standard FFmpeg `-an` / `-c:v copy` / `xfade` loop blending (`--mode crossfade`) and optional `--slim-frame` if requested. Never add Python/OpenCV/FFmpeg visual hacks (no background lock-off masking, no procedural star or snow overlays).
4. **Hard-block AI music generation:** Soundtracks come strictly from the owner's hand-picked files in Google Drive. Never propose or run AI music generation.
5. **Never guess visual defect fixes:** If the owner flags a flaw without pinpointing the exact element/change (e.g., *"that roof looks wrong"*), ask them to specify what is wrong before editing or re-generating.
6. **No YouTube Shorts or raw screenshot thumbnails:** Never suggest, plan, or generate 9:16 Shorts or plain screenshot-copy thumbnails (`--with-thumbnail`). Use `atelier thumbnail` for editorial designer-font magazine/travel-poster thumbnails (\$0 local) and visually inspect before uploading.
7. **No model names in published outputs:** Never put AI model names in YouTube titles, descriptions, tags, commit messages, or PR descriptions.
8. **Never commit media binaries or secrets to git:** Keep all working renders and `spend.json` in `workspace/<slug>/` (gitignored). Only commit `library/catalog.json` or code/doc changes.

## Workspace Layout & Setup Check

Before starting Stage 1, verify `.venv`, `ffmpeg`, and `FAL_RAW_KEY` (stored as a raw env var; never print/log it):
```bash
source .venv/bin/activate
atelier --help
```

Standard per-episode workspace (`workspace/<slug>/`):
- `refs/` — cleaned style reference swatch & downloaded library assets
- `scene.png` — approved base painting from `atelier-painter`
- `scene_frame0.png` — Frame-0-prepped image (when edited by `atelier-animator`)
- `loop.mp4`, `frames/`, `preview_30s.mp4` — raw seamless loop, inspection frames, and multi-cycle repeat preview
- `music/`, `master_<duration>.m4a` — downloaded Drive tracks & mastered soundtrack
- `export/` — final long-form MP4 + `metadata.json` + `metadata.txt`
- `spend.json` — automatic cumulative spend ledger
