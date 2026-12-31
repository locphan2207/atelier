---
name: atelier-animator
description: 'Role skill (Stage 2) for auditing a base painting for seamless looping, removing or editing static objects that must be animated (Frame-0 prep), directing locked-camera 1080p Start=End living-painting loops, inspecting frames, and verifying seamless repeat playback in locphan2207/atelier. Use when preparing Frame 0 or animating a scene into a continuous repeating loop.'
---
# Atelier Animator — Frame-0 Prep, Motion & Seamless Loop (Role 2)

Turn an approved base painting (`workspace/<slug>/scene.png`) into a rock-solid, locked-camera `1080p` loop (`workspace/<slug>/loop.mp4`) that plays **continuously with zero visible seam when put on repeat**.

- **Input:** Approved base painting (`workspace/<slug>/scene.png`) + desired ambient motion.
- **Output:** Visually verified `workspace/<slug>/loop.mp4` + 2–3-cycle silent repeat preview (`workspace/<slug>/preview_30s.mp4`) uploaded to Google Drive. Hands off to `atelier-music` / `atelier-finisher`.

## 1. Mandatory Frame-0 Audit (Remove/Clean Objects That Will Be Animated)

Before spending on video, inspect the base painting at full resolution with `view_file` and check **every single item below**. Because seamless `Start = End` (`first-last`) loops pin the first and last frames to this exact image, **any animated object baked into Frame 0 will either freeze stiff or bounce backward in a robotic ping-pong loop.**

- [ ] **Mid-stride walkers & moving vehicles in animation lanes:** Are there walkers mid-stride or vehicles sitting on the walkway/road where continuous pass-through traffic will move? If yes, **remove them from Frame 0** so the walking/driving lanes start and end clear (keep naturally stationary figures: seated cafe diners, window-gazers, bench readers, distant stationary clusters).
- [ ] **Static fireworks & transient sky bursts:** Are fireworks or transient bursts painted into the sky? If yes, **clear them out of Frame 0** (leaving a clean dark starry sky) so `Start = End` doesn't freeze the blast or awkwardly reconstruct the exact same pixel explosion at `t=end`.
- [ ] **Static mid-air snow/rain dots & oversized clipart starbursts:** Are white snow dots frozen mid-air across the sky/buildings/water, or oversized crisp 8-point starburst icons painted in the sky? If yes, **remove them** (keep resting snow/wetness on roofs, ledges, trees, and ground only; tiny delicate pinpoint stars only).
- [ ] **Staggered pre-existing chimney smoke:** If chimneys are present, do **3–4 chimneys** already have soft translucent curling smoke wisps rising at varied shapes/heights (leaving other chimneys clear)? Never animate from zero smoke on every chimney, or `first-last` forces every chimney to puff in simultaneously and vanish together.
- [ ] **Human-painted craft & original layout:** Does the image still preserve authentic hand-painted brushwork and wobble with zero AI-neat artifacts?

### If ANY Item Fails → Clean Frame 0 First (`atelier edit`)
Ask before spend (~\$0.04/edit; logged to `workspace/<slug>/spend.json`), generate `workspace/<slug>/scene_frame0.png`, inspect it at full resolution via `view_file`, and confirm the edited Frame 0 with the owner **before** proposing `atelier animate`:
```bash
atelier edit \
  --image workspace/<slug>/scene.png \
  --instructions "<remove mid-stride walkers / static fireworks / mid-air snow dots while preserving exact brushwork, lighting, and layout>" \
  --out workspace/<slug>/scene_frame0.png
```
If `workspace/<slug>/scene.png` already passes every single check cleanly, use it directly as Frame 0.

## 2. Direct Continuous Motion for Seamless Repeat (`Start = End`)

1. **Single full-duration `1080p` raw pass — no drafts, no procedural hacks:**
   - Default engine: **Kling 4.0 via `fal.ai`** (`--backend kling --mode first-last --duration 15 --resolution 1080p`, **~\$0.235/s → ~\$3.53/15s** sweet spot, ~\$4.70/20s, ~\$7.05/30s; `4K` ~\$0.549/s). Delivers rock-solid raw background stability (`~0.23–0.25 MAD`), preserves crisp 1-pixel details (like a dog leash), and handles depth occlusion cleanly (walkers passing behind streetlamps).
   - Never run `720p` (`720p` is disabled in the CLI) or short-clip test drafts—go straight to the full-length `1080p` raw pass once Frame 0 is clean.
   - Never apply Python/OpenCV/FFmpeg visual post-processing hacks (no background lock-off masking, no procedural twinkling-star or snowfall overlays).
   - Secondary backends (only when specifically chosen with the owner): `--backend seedance` (Seedance 2.6 Flash via `fal.ai`, 1080p, ~\$0.41/s), `--backend omni` (Vertex AI Interactions, 3–10s first-last / 3–15s crossfade, 1080p, ~\$0.10/s), `--backend veo` (legacy Vertex fallback, 1080p, ~\$0.40/s). (`atelier veo-loop` remains supported as an alias.)
2. **Continuous one-way pass-through choreography (so repeat feels endless):**
   - Direct **1–2 cleanly separated depth lanes** for one-way pass-through traffic—e.g., a **foreground lane** (left → right, such as a woman walking her dog on a leash) and a **mid-ground storefront lane** (right → left, such as a strolling couple passing behind streetlamps).
   - Have walkers/vehicles enter smoothly from off-screen after `t=0.5s` and exit completely off-screen before `t=14.5s` (for a 15s clip), so Frame 0 and Frame End match cleanly with zero pop or rewind when looped back-to-back.
   - Give baked-in stationary characters tiny natural living gestures (sipping tea, nodding, subtle warmth) that return smoothly to rest.
   - **Vehicle & occlusion discipline:** Never overlap a foreground vehicle directly over a sidewalk walker in the same zone. On flat-elevation streets, prefer clean left → right drive-throughs; save turning vehicles for scenes with real street-corner depth.
3. **Layer full "living painting" life:**
   - Combine **gentle human/pet life** with **lights & warmth** (twinkling stars, sparkling string/tree lights, soft candlelit window/streetlamp flicker), **atmosphere** (lazy translucent chimney smoke rising at staggered independent speeds, steady drifting snow/rain/leaves), and **water** (calm mirror-like horizontal light shimmer)—not just weather alone.
4. **Strictly positive-only phrasing & real-world physics:**
   - Never name unwanted artifacts in the motion prompt (writing *"zero circular ripple rings"* or *"never oversized blobs"* triggers literal rings/blobs; writing *"snowflakes"* can trigger giant 6-pointed clipart `❄️` icons).
   - Describe accurate positive physics instead (e.g., *"fine, tiny pinpoint snow dust drifting slowly downward"*, *"calm, glassy dark water with softly shimmering horizontal golden reflections"*—snow melts silently on water and never splashes).
5. **Art-style consistency on newly spawned objects (vehicles, boats, people):**
   - Always describe the **paint surface and brushwork** of any newly entering vehicle, boat, or person directly in positive terms (e.g., *"formed from loose matte gouache dabs with soft wobbly edges matching the rough brushwork of the surrounding buildings"*) rather than generic *"hand-painted car"*, which invites cleaner, outlined cartoon renders.
   - Avoid asking the video model to invent **large close-up foreground vehicles** out of thin air when no painted vehicle example exists in any keyframe: keep newly spawned vehicles small-to-mid-ground, OR—when a scene truly needs a big hero foreground vehicle in exact matching brushwork—have the image model paint it into a mid-scene keyframe (`Frame B`, ~\$0.04) and animate a 2-half seamless loop (`A → B` + `B → A` via `--last-image`, e.g. `2 × 8s`).

### Ask Before Spend & Run `atelier animate`
State the exact backend, duration, resolution, call count (1), and estimated USD cost, and wait for the owner's explicit approval:
```bash
atelier animate \
  --image workspace/<slug>/scene_frame0.png \
  --motion "<positive-only continuous living-painting motion prompt with 1-2 separated one-way lanes>" \
  --backend kling \
  --mode first-last \
  --duration 15 \
  --resolution 1080p \
  --out workspace/<slug>/loop.mp4 \
  --inspect-dir workspace/<slug>/frames
```

## 3. Full-Frame Visual Inspection Gate & Hard 1-Attempt Stop Rule

Never rely on contact-sheet thumbnails alone and never deliver uninspected video. After `atelier animate` finishes, inspect **all** of the following via `view_file`:
1. `workspace/<slug>/frames/contact_sheet.png`
2. All middle frames (`frame_02`..`frame_05`) at full resolution
3. **Zoomed walker/plaza/detail timeline strips across 12–16 frames** (extract with `ffmpeg` if needed to check crossing walkers, thin details like leashes, and streetlamp occlusion)
4. Full-resolution first frame vs. last frame (`Start ≈ End` continuity)

Verify every criterion:
- `0px` locked tripod camera (zero zoom, pan, tilt, or dolly)
- Rock-solid static buildings, cobblestones, and trees (no breathing/warping facades)
- **Art-style match on newly spawned objects** (zoom in on every spawned vehicle, boat, or walker to confirm its brushwork and edge softness match Frame 0's buildings rather than looking like a cleaner outlined cartoon)
- Zero disappearing/merging limbs, morphing faces, or ghosting
- Clean off-screen entries and complete off-screen exits before loop end
- Seamless repeat boundary (`Start ≈ End`) with no jump in smoke, lights, snow, or figures

**Hard 1-attempt stop rule:** If inspection reveals *any* defect, **STOP immediately — never auto-retry video generation.** Show the owner the exact frame(s) with the defect, read and report cumulative episode spend from `workspace/<slug>/spend.json`, and diagnose together whether to adjust Frame 0, refine the motion prompt, or change strategy before approving another paid roll.

## 4. Multi-Cycle Repeat Preview & Loop Archival (Drive)

Kling 4.0 outputs an embedded audio track—strip it with `-an` and build a 2-to-3-cycle seamless preview clip so the owner can watch the real repeat seam live before long-form assembly. Also archive the approved master loop (`loop.mp4`) inside the dedicated Google Drive episode folder (`Atelier/<Episode Folder Name>/`) so it survives beyond this conversation's local VM workspace and any future chat can re-mux with new music or durations for \$0:
```bash
ffmpeg -y -stream_loop 1 -i workspace/<slug>/loop.mp4 -an -c:v copy workspace/<slug>/preview_30s.mp4
atelier drive upload --file workspace/<slug>/preview_30s.mp4 --subfolder "<Episode Folder Name>"
atelier drive upload --file workspace/<slug>/loop.mp4 --subfolder "<Episode Folder Name>"
```
Bookmark/share the Drive preview link. Once the owner approves the repeat loop, hand off to `atelier-music` (or directly to `atelier-finisher` if audio is already mastered).
