---
name: atelier-animator
description: 'Role skill (Stage 2) for auditing a native 4K base painting for seamless looping, removing or editing static objects that must be animated (4K Frame-0 prep), directing locked-camera living-painting loops (1080p motion proof -> owner approval -> native 4K final loop), inspecting frames, and verifying seamless repeat playback in locphan2207/atelier. Use when preparing Frame 0 or animating a scene into a continuous repeating loop.'
---
# Atelier Animator — Motion Design, Frame-0 Prep & Seamless Loop (Role 2)

Turn an approved, complete **native 4K** base painting (`workspace/<slug>/scene.png`—which already contains people, vehicles, fireworks, stars, smoke, and lights in one cohesive art style) into a rock-solid, locked-camera seamless loop that plays **continuously with zero visible seam when put on repeat**:
- **Stage 2a (Motion Proof):** Validate Frame 0 and choreography with a full-duration `1080p` test loop (`workspace/<slug>/loop_1080p.mp4`, ~\$3.53/15s).
- **Stage 2b (Final 4K Master):** Once the owner approves the `1080p` motion proof (or explicitly opts to go straight to `4K`), generate the native **`4K` final loop** (`workspace/<slug>/loop.mp4`, ~\$8.24/15s), run full-frame visual inspection on the `4K` output, and archive for `4K` export.

- **Input:** Approved complete 4K base painting (`workspace/<slug>/scene.png`) + desired ambient motion.
- **Output:** Motion Design Plan, selectively cleaned 4K `workspace/<slug>/scene_frame0.png` (when needed), owner-approved `1080p` motion proof, visually verified native `4K` `workspace/<slug>/loop.mp4`, and archived loop + 2–3-cycle silent repeat preview (`workspace/<slug>/preview_30s.mp4`) in Google Drive. Hands off to `atelier-music` / `atelier-finisher`.

## 1. Motion Design Plan (Study `scene.png` FIRST — Before Editing Frame 0)

Inspect the complete `workspace/<slug>/scene.png` at full resolution via `view_file`. Treat `scene.png` as the **complete visual bible** for the world—**do NOT invent or add brand-new objects that were not painted in `scene.png`** (no extra cars, extra boats, extra pets, extra crowds, or unrequested props). Always prefer adding natural motion to the **existing objects already painted in `scene.png`**, and explicitly answer these **5 motion-design questions** before removing any objects or writing the video prompt:

1. **Overall motion design:** How are we designing the living motions of `scene.png`'s existing elements so the scene feels genuinely alive, unhurried, and seamless on repeat while keeping a strictly locked tripod camera and 100% consistent hand-painted brushwork? Decide the loop mode up front: **`--mode crossfade`** for active full-frame falling snow/rain, or **`--mode first-last`** for clear-sky scenes, one-way pass-through lanes, and discrete firework cycles.
2. **People:** Look at every person/group already painted in `scene.png`. Which people are moving, and *how*?
   - **Stationary people:** Choose gestures sized to their screen scale. For close/mid-ground figures, subtle body motion works (sipping, clinking glasses, nodding, chatting, gazing up). For **distant / small-scale figures (`~30–60 px` tall at 1080p in pulled-back panoramic views)**, micro-motions like "subtle breathing" or "tiny head shift" are `<1–2 px` and read as frozen—direct **clear, silhouette-readable, unhurried gestures** instead (raising an arm clearly to point out over the scene, turning and leaning in warmly for an embrace/arm around shoulder, lifting a lantern/umbrella) with explicit beat timing, returning smoothly to the opening stance before the loop seam.
   - **Pass-through walkers:** Which existing people should **walk continuously from outside the view into the view and cleanly back out of view** (and along which depth-separated lanes so nobody collides or ping-pongs)?
3. **Fireworks, smoke & weather (event order & timing):** If `scene.png` has fireworks, chimney smoke, or snow/rain, how should they look and evolve in motion, and what is the **exact order and timing of events**?
   - *Fireworks (`first-last`):* staggered launches from behind rooflines → peak painterly bursts matching `scene.png`'s exact brushwork & colors → drifting fading embers → clean starry sky before loop end (`t=14.5s` on a 15s clip).
   - *Chimney smoke:* staggered pre-existing wisps rising lazily at independent speeds (never all chimneys puffing on and vanishing in unison).
   - *Active full-frame snow/rain (`crossfade`):* **Keep painted snow/rain intact in Frame 0 (`scene.png`) and use `--mode crossfade` (`--crossfade-sec 1.5`)**—never `first-last`. Pinning `Start = End` fights full-frame random particle motion (clearing snow from Frame 0 leaves the sky dry, while keeping snow in `first-last` makes it fade out mid-clip and pop back in right at `14.5s`). Real-world falling snow naturally appears and disappears mid-air, so a `1.5s` FFmpeg `xfade` overlap on a locked-camera `15s` clip blends snow and smoke invisibly with zero dry gap or pop-in. Lead the prompt with clearly visible continuous snow/rain from `0s` to `15s`, and hold any animated stationary people in their exact opening stance during `0–2s` and `12.5–15s` so the overlap has zero ghosting.
4. **Vehicles (stay vs. move, viewing rules & physical rules):** If `scene.png` contains cars, cabs, trams, carriages, or boats, should each painted vehicle **stay parked/stationary** or **move**?
   - If a vehicle moves, enforce strict **viewing rules and real-world physical rules**: stay strictly inside its road, bridge, track, or water lane; never drive off the street onto sidewalks, never clip through lamps/balustrades, and never run into or overlap pedestrians in the same zone.
   - Respect depth occlusion (pass cleanly behind foreground streetlamps/railings) and keep the vehicle's art style 100% consistent with how it was painted in `scene.png` (for a large close-up hero vehicle, use a 2-half `A → B → A` keyframe loop via `--last-image` anchored on `scene.png` so the video model stays pixel-locked to our image model's brushwork!).
5. **Stars & lighting objects:** Which stars in the sky and which light sources (holiday tree bulbs, marquees, string lights, streetlamps, candles, warm glowing windows, landmark sparkles) should gently blink, twinkle, or shimmer—and which should stay steady?
   - For glowing cabin/house windows and lanterns, prefer a **slow, staggered warm fireplace/candlelight shimmer** pulsing gently inside each window independently (never harsh on/off switching); reserve twinkling/blinking for stars, string lights, or festive bulbs.

Share this concise Motion Design Plan with the owner so they can confirm or tweak the choreography before any paid Frame-0 edit or video spend.

## 2. Selective Frame-0 Cleanup (`atelier edit --size 4K`) — Driven by the Motion Plan

**Only after your Motion Design Plan is finalized**, remove ONLY the existing objects from `scene.png` that will animate into/out of view or cycle from scratch—leaving every stationary person, parked vehicle, staggered pre-existing chimney smoke, and background architecture untouched:

- **Remove** mid-stride walkers on lanes designated for continuous off-screen → on-screen → off-screen walking (`first-last`).
- **Remove** moving vehicles sitting inside active road/bridge/river driving lanes (unless using a 2-half `A → B → A` keyframe loop where `scene.png` itself serves as the mid-scene `Frame B` style anchor, or keeping a vehicle intentionally parked!).
- **Remove** static mid-burst fireworks / transient sky bursts and oversized crisp 8-point clipart starbursts (leaving the clean hand-brushed starry sky so animated fireworks launch, bloom, and clear cleanly in `first-last`).
- **Keep painted falling snow/rain intact in `scene.png`:** Do **not** edit out falling snow or rain dots when the scene calls for active snowfall/rainfall—use `scene.png` directly as Frame 0 with `--mode crossfade` instead (saving a Frame-0 edit and avoiding dry-sky suppression).

Ask before spend (**~\$0.15/edit at `4K`**; `--size 4K` default preserves full 4K resolution and auto-logs to `workspace/<slug>/spend.json`), generate `workspace/<slug>/scene_frame0.png`, inspect it at full resolution via `view_file` (confirming exact brushwork, paper grain, layout, and stationary details match `scene.png`), and confirm with the owner before animating:
```bash
atelier edit \
  --size 4K \
  --image workspace/<slug>/scene.png \
  --instructions "<remove only the planned moving walkers / active-lane vehicles / static fireworks while preserving exact brushwork, paper texture, lighting, stationary people, and layout>" \
  --out workspace/<slug>/scene_frame0.png
```
If nothing in `scene.png` needs to be removed for the planned motion (e.g., stationary gestures + active snow/rain in `--mode crossfade`), use `scene.png` directly as Frame 0.

## 3. Translate the Motion Plan & Art Style Clearly to Kling (`1080p` Proof → `4K` Final)

Write a clear, positive-only motion prompt that communicates **both** the exact choreography from Section 1 **and** the exact art style of every existing object from `scene.png` so Kling sets up every moving element faithfully without adding new unrequested objects:

1. **Two-stage resolution workflow (`1080p` motion proof → owner approval → native `4K` final loop; no 720p, no procedural hacks):**
   - Default engine: **Kling 4.0 via `fal.ai`** (`--backend kling --duration 15`):
     - **Stage 2a — `1080p` motion proof (default first pass):** `--resolution 1080p` (**~\$0.235/s → ~\$3.53/15s**, ~\$4.70/20s, ~\$7.05/30s). Validates Frame 0, locked tripod camera, lanes, and pacing before committing `4K` spend. Delivers rock-solid raw background stability (`~0.23–0.25 MAD`), preserves crisp details, and handles depth occlusion cleanly.
     - **Stage 2b — Native `4K` final loop (after owner approves `1080p` proof):** `--resolution 4k` (**~\$0.549/s → ~\$8.24/15s**), feeding the same approved 4K Frame 0 + proven motion prompt to produce the final `4K` master (`workspace/<slug>/loop.mp4`). Because video generation is non-deterministic across resolutions, treat the `4K` run as a **fresh roll** and run the full Section 4 frame inspection gate on the `4K` clip before exporting.
     - *(Once the owner explicitly chooses to skip the 1080p proof on a trusted recipe, go straight to single-pass `--resolution 4k`.)*
   - **Choose `--mode` based on the scene:**
     - **`--mode crossfade --crossfade-sec 1.5`** *(required for active full-frame snowfall or rainfall)*: Pins only the opening frame (`scene.png` with snow/rain intact), lets Kling animate continuous full-frame weather freely for 15s, and blends the final `1.5s` over the opening `1.5s` via standard FFmpeg `xfade` (`~13.5s` final loop; `loop_raw.mp4` is kept automatically for \$0 overlap-duration tuning). Lead the prompt with active snowfall/rainfall and hold stationary animated subjects in their exact opening stance during `0–2s` and `12.5–15s`.
     - **`--mode first-last`** *(default for clear skies, pass-through walker/vehicle lanes, or fireworks)*: Pins `Start = End` for a native 15s loop with zero overlap blending.
   - Never run `720p` (`720p` is disabled in the CLI) or short-clip test drafts—always run full duration (`15s` default).
   - Never apply Python/OpenCV/FFmpeg visual post-processing hacks (no background lock-off masking, no procedural twinkling-star or snowfall overlays). Standard FFmpeg `-an`, `-c:v copy`, and `xfade` loop blending (`--mode crossfade`) are supported.
   - Secondary backends (only when specifically chosen with the owner): `--backend seedance` (Seedance 2.6 Flash via `fal.ai`, 1080p, ~\$0.41/s), `--backend omni` (Vertex AI Interactions, 3–10s first-last / 3–15s crossfade, 1080p, ~\$0.10/s), `--backend veo` (legacy Vertex fallback, 1080p, ~\$0.40/s). (`atelier veo-loop` remains supported as an alias.)
2. **State lanes, event order, timing & physical rules explicitly:**
   - Spell out each separated depth lane (left → right, right → left, up-avenue, down-river), exact off-screen entry (`after 0.5s`) and complete off-screen exit (`before 14.5s` on a 15s clip), event order for fireworks/smoke/lights, readable stationary body gestures with explicit beat timestamps (respecting the `0–2s` / `12.5–15s` hold window in `crossfade` mode), and real-world physical boundaries (vehicles staying cleanly within street/bridge/water lanes, clear of sidewalks and pedestrians).
3. **Lock art-style consistency on every removed-and-reanimated object:**
   - Animate ONLY the objects that belonged to `scene.png` (matching their count, colors, proportions, and placement)—never invent extra vehicles, boats, pets, or props that weren't in the base painting.
   - Study how `scene.png` painted its people, vehicles, fireworks, and smoke, and describe their **exact paint surface, brushwork, color palette, proportions, and soft wobbly edges** in positive terms (e.g., *"formed from loose matte gouache dabs with soft wobbly edges matching the rough brushwork of the surrounding buildings"*) rather than generic *"hand-painted car"* (which triggers cleaner outlined cartoon priors).
   - Avoid asking Kling to invent **large close-up foreground vehicles** out of thin air when no painted vehicle example exists in any keyframe: keep newly re-entered vehicles small-to-mid-ground, OR use `scene.png` (with our image-model-painted hero vehicle!) as the mid-scene keyframe (`Frame B`) in a 2-half seamless loop (`Frame0 → FrameB` + `FrameB → Frame0` via `--last-image`, e.g. `2 × 8s`).
4. **Strictly positive-only phrasing & real-world physics:**
   - Never name unwanted artifacts in the motion prompt (writing *"zero circular ripple rings"* or *"never oversized blobs"* triggers literal rings/blobs; writing *"snowflakes"* can trigger giant 6-pointed clipart `❄️` icons).
   - Describe accurate positive physics instead (e.g., *"hundreds of soft, small matte white painted snow particles and flurries drifting steadily downward"*, *"calm, glassy dark water with softly shimmering horizontal golden reflections"*—snow melts silently on water and never splashes).

### Ask Before Spend & Run `atelier animate`
State the exact stage (`1080p` motion proof vs. `4K` final loop), backend, mode (`first-last` or `crossfade`), duration, resolution, call count, and estimated USD cost, and wait for the owner's explicit approval:
```bash
# Stage 2a — 1080p motion proof (~$3.53 for 15s):
atelier animate \
  --image workspace/<slug>/scene_frame0.png \
  --motion "<clear positive-only motion plan with exact lanes, event timing, physical rules, and scene.png brushwork style>" \
  --backend kling --mode first-last --duration 15 --resolution 1080p \
  --out workspace/<slug>/loop_1080p.mp4 --inspect-dir workspace/<slug>/frames_1080p

# (For active full-frame snow/rain, keep painted weather in scene.png and pass --mode crossfade --crossfade-sec 1.5)

# Stage 2b — Native 4K final loop (~$8.24 for 15s, after owner approves Stage 2a):
atelier animate \
  --image workspace/<slug>/scene_frame0.png \
  --motion "<same proven positive-only motion plan>" \
  --backend kling --mode first-last --duration 15 --resolution 4k \
  --out workspace/<slug>/loop.mp4 --inspect-dir workspace/<slug>/frames_4k
```

## 4. Full-Frame Visual Inspection Gate & Hard 1-Attempt Stop Rule

Never rely on contact-sheet thumbnails alone and never deliver uninspected video. After `atelier animate` finishes, inspect **all** of the following via `view_file`:
1. `workspace/<slug>/frames/contact_sheet.png`
2. All middle frames (`frame_02`..`frame_05`) at full resolution
3. **Zoomed timeline strips across 12–16 frames** (extract with `ffmpeg` to check crossing walkers, distant stationary gestures, vehicles, thin details like leashes, streetlamp occlusion, and **sky/weather strips + temporal motion heatmap** so dry-middle snow fade-outs or static distant figures are caught immediately)
4. Full-resolution first frame vs. last frame (`Start ≈ End` continuity) — plus for `--mode crossfade`, a zoomed **seam strip across the overlap window** (e.g. `t = 11.8s → 13.4s → 0.0s → 0.3s`) verifying zero double-exposure ghosting on stationary figures

Verify every criterion:
- `0px` locked tripod camera (zero zoom, pan, tilt, or dolly)
- Rock-solid static buildings, cobblestones, mountains, and trees (no breathing/warping facades)
- **Art-style match & fidelity to `scene.png`** (zoom in on every animated vehicle, boat, walker, and firework to confirm its brushwork and edge softness match `scene.png`, and no unrequested objects were added)
- **Active weather & gestures actually visible** (confirm snow/rain stays active through middle frames with no fade-out/pop-in, and distant stationary figures perform clearly readable motion rather than looking frozen)
- **Viewing & physical rules respected** (vehicles stay inside road/bridge/river lanes, never clip sidewalks/lamps or collide with pedestrians)
- Zero disappearing/merging limbs, morphing faces, or crossfade ghosting
- Clean off-screen entries and complete off-screen exits before loop end
- Seamless repeat boundary (`Start ≈ End`) with no jump in smoke, lights, snow, or figures

**Hard 1-attempt stop rule:** If inspection reveals *any* defect, **STOP immediately — never auto-retry video generation.** Show the owner the exact frame(s) with the defect, read and report cumulative episode spend from `workspace/<slug>/spend.json`, and diagnose together whether to adjust Frame 0, refine the motion prompt, or change mode/strategy before approving another paid roll.

## 5. Multi-Cycle Repeat Preview & Loop Archival (Drive)

Kling 4.0 outputs an embedded audio track—strip it with `-an` and build a 2-to-3-cycle seamless preview clip (`-stream_loop 1` for 15s loops or `-stream_loop 2` for ~13.5s crossfade loops so the owner sees 2 full seams live) before long-form assembly. Also archive the approved master loop (`loop.mp4`) inside the dedicated Google Drive episode folder (`Atelier/<Episode Folder Name>/`) so it survives beyond this conversation's local VM workspace and any future chat can re-mux with new music or durations for \$0:
```bash
ffmpeg -y -stream_loop 2 -i workspace/<slug>/loop.mp4 -an -c:v copy workspace/<slug>/preview_40s.mp4
atelier drive upload --file workspace/<slug>/preview_40s.mp4 --subfolder "<Episode Folder Name>"
atelier drive upload --file workspace/<slug>/loop.mp4 --subfolder "<Episode Folder Name>"
```
Bookmark/share the Drive preview link. Once the owner approves the repeat loop, hand off to `atelier-music` (or directly to `atelier-finisher` if audio is already mastered).
