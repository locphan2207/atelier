# Atelier: Chat-First Living Painting Pipeline

Generates 1080p/4K seamless ambient "living painting" videos (10m, 1h, 3h + SEO metadata) for an ambient TV art YouTube channel—combining reference-matched full-bleed 16:9 artwork in any art style, locked-camera seamless video loops, reusable transparent library assets, optional ~3% slim gilded frames, loudness-normalized `-15 LUFS` vintage jazz soundtracks, instant FFmpeg `-c:v copy` long-form export, and Google Drive `Atelier/` delivery.

## Who it's for, and how to work with them

- The owner is building a high-craft ambient TV art YouTube channel and cares deeply about visual authenticity (painterly brushwork, locked-off tripod framing, smooth ambient motion, zero morphing or seam glitches).
- Keep answers short and in plain words; state assumptions up front, and **always ask before incurring paid Vertex AI generation spend** (image, video, or music generation).
- Never invent numbers (view projections, budgets, channel metrics) about the owner.
- Do the work rather than describe it, **visually inspect generated paintings and extracted video loop frames (`atelier inspect-frames` + `view_file`) before delivering renders**, and run tests before claiming code works.
- A session running as Team Lead (`/team-lead`) follows `.claude/skills/team-lead/SKILL.md` and re-reads it after any context summary.
- The `atelier` episode coordinator, its 5 role skills (`atelier-painter`, `atelier-animator`, `atelier-music`, `atelier-finisher`, `atelier-publisher`), and the optional standalone `atelier-songwriter` helper (Suno prompt authoring only; never calls AI music APIs) live in `.agents/skills/` (mirrored to `.claude/skills/`) as the source of truth; keep any local/account skill copies synced from them.

## Hard rules

- **No YouTube Shorts:** The owner does **not** make 9:16 YouTube Shorts for this ambient TV art content. Never suggest, plan, or generate Shorts.
- **No generated media or secrets in git** (enforced by `.gitignore`): never commit `.mp4`, `.wav`, `.mp3`, `.m4a`, `workspace/`, `renders/`, `out/`, or `.env*`. Large videos, final episodes, and reusable assets live in the owner's Google Drive folder `"Atelier"` (`Atelier/Library/` for reusable assets, indexed in `library/catalog.json`). The repo stays private.
- **Visual quality gate & 1-attempt stop rule:** Always generate native `4K` base paintings (`--size 4K` default) scaled as a ~6-foot (75"–85") physical handmade artwork and inspect both full-frame and 100% native-pixel crops before animating. Always enforce a **locked-off static tripod camera** (zero zoom/pan/tilt/dolly) on full-length video loops (no 720p/short drafts, no procedural visual hacks), validate the motion plan at `1080p` first before running the final native `4K` loop roll (`--resolution 4k`) once approved, visually inspect sample frames on every roll before muxing or uploading to Google Drive, and stop immediately to diagnose with the owner if a video roll has any defect.
- **No AI music generation:** Soundtracks come strictly from the owner's hand-picked music files in Google Drive (`atelier compose-music` / `lyria-002` are removed).
- **Optional framing:** Always support both **frameless (full-bleed)** (default) and **slim gilded frame (~3% border)** modes; never hard-code thick baroque borders.
- **No model names in anything published** (commit messages, PR descriptions, public YouTube titles/descriptions/tags, or team-lead reports). No personal details of the owner in requests to outside services.
- **Git authorship:** Commits are authored as `Loc Phan <locphan2207@gmail.com>`, with no `Co-Authored-By` or `Claude-Session` lines in commit messages or PR descriptions.

## Running the CLI

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
atelier --help
```

Or run the test suite:

```bash
.venv/bin/pytest -q
```

System dependencies: `ffmpeg` / `ffprobe` and `gdrive` on `PATH`.

## Core CLI workflow

1. **Check reusable assets:** `atelier library list` (downloads from `Atelier/Library/` on demand).
2. **Generate or edit native `4K` 16:9 painting (any art style, 75"–85" physical wall-canvas scale; auto-logs spend to `workspace/<ep>/spend.json`):** `atelier painting --size 4K --prompt "..." --style "..." --ref swatch.png --out workspace/<ep>/painting.png` (and `atelier edit --size 4K --image ... --instructions "..." --out ...` for targeted Frame-0 cleanup preserving full 4K resolution).
3. **Extract & catalog reusable transparent assets (optional):** `atelier extract-asset --prompt "..." --category characters --out workspace/<ep>/char.png --upload-library --id ... --name ...`
4. **Generate locked-camera full-length living-painting loop (`1080p` motion proof → owner approval → native `4K` final loop via `fal.ai`, zero procedural post-processing):** `atelier animate --image workspace/<ep>/painting.png --motion "..." --backend kling --mode first-last --duration 15 --resolution 1080p --out workspace/<ep>/loop_1080p.mp4 --inspect-dir workspace/<ep>/frames_1080p`, then once approved run `--resolution 4k --out workspace/<ep>/loop.mp4 --inspect-dir workspace/<ep>/frames_4k` (`atelier veo-loop` remains supported as an alias; `--backend seedance|omni|veo` remain available).
5. **Visually inspect** `workspace/<ep>/frames/contact_sheet.png` (plus zoomed walker timeline strips and first/last frames) before proceeding; stop immediately and report cumulative spend if any defect appears.
6. **Master hand-picked Drive music (`-15 LUFS`, 48 kHz AAC, 4s crossfades, natural song endings):** download tracks from Google Drive then `atelier master-audio --tracks ... --duration 1h --out workspace/<ep>/master_1h.m4a`
7. **Design editorial thumbnail (\$0 local, bundled SIL OFL fonts):** `atelier thumbnail --input workspace/<ep>/painting.png --title "THE ALPS" --eyebrow "WINTER IN" --preset alpine --out workspace/<ep>/export/<ep>_thumbnail.jpg` (run `--list-presets` or `--compare-presets` to preview all 20 place/mood typography presets; visually inspect via `view_file`).
8. **Instant `-c:v copy` export + SEO + Drive upload (no Shorts or raw screenshot thumbnails):** `atelier export --loop ... --audio ... --thumbnail workspace/<ep>/export/<ep>_thumbnail.jpg --duration 1h --title "..." --summary "..." --out-dir workspace/<ep>/export --upload-drive --drive-subfolder "<Episode Name>"`
9. **Publish to YouTube as Private (`atelier-publisher`; Public/scheduled only with the owner's explicit OK):** in a local session, upload through the owner's signed-in Chrome via YouTube Studio (works with the Brand Account channel); or, when API credentials exist, `atelier youtube-upload --drive-folder "<Episode Name>"` (auto-picks `*_thumbnail.jpg` from Drive; check with `atelier youtube-check`). Either way, write a `youtube.json` receipt into the Drive folder.

## Environment notes

- Google Cloud project: `atelier-living-art` (billing enabled, Vertex AI `aiplatform.googleapis.com` enabled, default region `us-central1` / `global` for image generation). No Cloud Run services, jobs, or GCS workspace buckets are required.
- Video generation API (`fal.ai`): set `FAL_RAW_KEY` (raw secret for `Authorization: Key <id:secret>`; never print or log it).
- YouTube Data API (`youtube.googleapis.com`, enabled on `atelier-living-art`): OAuth raw secrets `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` for the channel owner (never print or log them). Optional: the channel is a Brand Account, so long-lived logins need an OAuth app Google has reviewed (an unreviewed app in Testing issues 7-day logins); until then, publish via the browser mode of `atelier-publisher`.
- Google Drive workspace folder: `"Atelier"` (`1n-LaixohyLugnPA4MMIGi3Pn0ZKXdKWl`), with reusable library subfolders under `Atelier/Library/` (`Characters/`, `Houses/`, `Props/`, `Music/`) indexed in `library/catalog.json`.
- Local workspace & renders live under `workspace/` (gitignored), configurable via `ATELIER_WORKSPACE`.

## Reference docs

- [docs/architecture.md](docs/architecture.md) — chat-first pipeline architecture, CLI commands, and Drive library catalog.
- [docs/visual-engine.md](docs/visual-engine.md) — reference-guided painting generation, locked-camera loop modes, frame inspection, and optional ~3% slim frame overlay.
- [docs/audio-pipeline.md](docs/audio-pipeline.md) — multi-track jazz composition, `-15 LUFS` mastering, 4s crossfades, instant `-c:v copy` 10m/1h/3h export, and 9:16 Shorts export.
- [docs/status.md](docs/status.md) — current pivot status and roadmap.
- [docs/channel-growth.md](docs/channel-growth.md) — long-form-only YouTube channel growth strategy, upload cadence, batch scheduling, and Smart TV packaging.
