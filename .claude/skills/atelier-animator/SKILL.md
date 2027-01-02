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

1. **Overall motion design:** How are we designing the living motions of `scene.png`'s existing elements so the scene feels genuinely alive, unhurried, and seamless on repeat while keeping a strictly locked tripod camera and 100% consistent hand-painted brushwork? Decide the loop mode up front:
   - **`--mode first-last` with `Start = End = scene.png`** *(default for hero crossing vehicles/subjects—even in falling snow!—as well as clear-sky scenes, pass-through lanes, and firework cycles)*: keeps the hero painted vehicle/character (and its smoke/plume) right in Frame 0 so BOTH departure and re-entry stay 100% pixel-locked to `scene.png`'s brushwork and proportions in a single clip.
   - **`--mode crossfade`** *(best for active full-frame falling snow/rain when all painted subjects are stationary, with no crossing hero vehicle/walker that would ghost across an overlap)*.
2. **People:** Look at every person/group already painted in `scene.png`. Which people are moving, and *how*?
   - **Stationary people:** Choose gestures sized to their screen scale. For close/mid-ground figures, subtle body motion works (sipping, clinking glasses, nodding, chatting, gazing up). For **distant / small-scale figures (`~30–60 px` tall at 1080p in pulled-back panoramic views)**, micro-motions like "subtle breathing" or "tiny head shift" are `<1–2 px` and read as frozen—direct **clear, silhouette-readable, unhurried gestures** instead (raising an arm clearly to point out over the scene, turning and leaning in warmly for an embrace/arm around shoulder, lifting a lantern/umbrella) with explicit beat timing, returning smoothly to the opening stance before the loop seam.
   - **Pass-through walkers:** Which existing people should **walk continuously from outside the view into the view and cleanly back out of view** (and along which depth-separated lanes so nobody collides or ping-pongs)? For a **distinct/hero walker or couple** whose exact outfit/brushwork must stay locked to `scene.png`, keep them in Frame 0 (`Start = End = scene.png`, `--mode first-last`) starting mid-stride → exit → brief gap → exact same figure re-enters and returns smoothly through their Frame-0 spot at steady walking speed; only erase small/generic crowd walkers when you want an empty lane entering from scratch.
3. **Fireworks, smoke & weather (event order & timing):** If `scene.png` has fireworks, chimney smoke, or snow/rain, how should they look and evolve in motion, and what is the **exact order and timing of events**?
   - *Fireworks (`first-last`):* staggered launches from behind rooflines → peak painterly bursts matching `scene.png`'s exact brushwork & colors → drifting fading embers → clean starry sky before loop end (`t=14.5s` on a 15s clip).
   - *Chimney smoke:* staggered pre-existing wisps rising lazily at independent speeds (never all chimneys puffing on and vanishing in unison).
   - *Active full-frame snow/rain:* **Always keep painted snow/rain intact in Frame 0 (`scene.png`)**—never erase snow/rain.
     - If the scene has **only stationary subjects** (no crossing hero vehicle/walker), use **`--mode crossfade` (`--crossfade-sec 1.5`)** so snow falls freely without `Start = End` particle convergence, and hold animated stationary people in their exact opening stance during `0–2s` and `12.5–15s` for zero ghosting.
     - If the scene has a **crossing hero vehicle/subject anchored in Frame 0** (e.g., a steam train + painted plume crossing a snowy viaduct), **`--mode first-last` on `scene.png` directly** preserves both the exact vehicle/smoke brushwork AND continuous steady snowfall across all 15s (verify upper-sky 0.5s-step motion in Section 4 QA to confirm zero mid-clip dry fade-out).
4. **Vehicles (stay vs. move, Frame-0 anchoring, viewing & physical rules):** If `scene.png` contains trains, cars, cabs, trams, carriages, or boats, should each painted vehicle **stay parked/stationary** or **move**?
   - **Keep hero moving vehicles (and their smoke/plumes) IN Frame 0 by default (`Start = End = scene.png`, single-clip `--mode first-last`):** Removing a painted vehicle/train and its smoke from Frame 0 forces the video model to invent them from text—causing drifted proportions and mismatched brushwork (e.g., cartoon-outlined steam puffs instead of soft painterly gouache). Instead, feed `scene.png` directly as `Start = End`: prompt the painted vehicle to start at `t=0.0s` **already cruising at steady speed** → glide cleanly off-screen (respecting depth occlusion behind stations/lamps/trees) → leave a brief quiet empty-lane beat → have the **exact same vehicle & smoke** enter from the opposite side and arrive smoothly back into `scene.png`'s exact position at `t=15.0s` while still in continuous motion (zero hesitation at the seam). This locks 100% of the brushwork in **1 single call** (no Frame-0 edit and no expensive 2-half `A → B → A` stitch needed!).
   - Enforce strict **viewing rules and real-world physical rules**: stay strictly inside its road, bridge, track, or water lane; never drive off the street onto sidewalks, never clip through lamps/balustrades, and never run into or overlap pedestrians in the same zone. Respect depth occlusion (pass cleanly behind foreground stations/streetlamps/railings).
5. **Stars & lighting objects:** Which stars in the sky and which light sources (holiday tree bulbs, marquees, string lights, streetlamps, candles, warm glowing windows, landmark sparkles) should gently blink, twinkle, or shimmer—and which should stay steady?
   - For glowing cabin/house windows and lanterns, prefer a **slow, staggered warm fireplace/candlelight shimmer** pulsing gently inside each window independently (never harsh on/off switching); reserve twinkling/blinking for stars, string lights, or festive bulbs.

Share this concise Motion Design Plan with the owner so they can confirm or tweak the choreography before any paid Frame-0 edit or video spend.

## 2. Selective Frame-0 Cleanup (`atelier edit --size 4K`) — Only When Needed

**Only after your Motion Design Plan is finalized**, decide whether a Frame-0 edit is actually needed at all. **Skip Frame-0 editing and use `scene.png` directly** whenever:
- A hero moving vehicle (train, boat, tram, carriage, car) or distinct walker + its painted smoke/plume is kept in Frame 0 as a `Start = End = scene.png` single-clip `--mode first-last` style anchor (recommended default so the video model faithfully follows the exact painting), OR
- All painted subjects are stationary with active snow/rain (`--mode crossfade`).

Only run `atelier edit --size 4K` to remove specific objects from `scene.png` when they genuinely cannot stay on Frame 0:
- **Remove** static mid-burst fireworks / transient sky bursts and oversized crisp 8-point clipart starbursts (leaving the clean hand-brushed starry sky so animated fireworks launch, bloom, and clear cleanly in `first-last`).
- **Remove** small/generic mid-stride crowd walkers or background traffic *only* if you explicitly want an empty lane entering from scratch (and never remove painted snow/rain—keep painted weather intact in `scene.png`).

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
     - **`--mode first-last`** *(default for hero crossing vehicles/subjects anchored in Frame 0—even in falling snow!—plus clear skies, pass-through lanes, and fireworks)*: Pins `Start = End` for a native 15s loop with zero overlap blending. When keeping a hero moving vehicle/walker directly in `scene.png`, prompt it to begin at `0.0s` **already cruising at constant speed** → exit off-screen → brief empty gap → exact same subject re-enters and arrives seamlessly back into `scene.png`'s position at `15.0s` while still in continuous motion.
     - **`--mode crossfade --crossfade-sec 1.5`** *(for active full-frame snowfall or rainfall with stationary-only subjects)*: Pins only the opening frame (`scene.png` with snow/rain intact), lets Kling animate continuous full-frame weather freely for 15s, and blends the final `1.5s` over the opening `1.5s` via standard FFmpeg `xfade` (`~13.5s` final loop; `loop_raw.mp4` is kept automatically for \$0 overlap-duration tuning). Lead the prompt with active snowfall/rainfall and hold stationary animated subjects in their exact opening stance during `0–2s` and `12.5–15s`.
   - Never run `720p` (`720p` is disabled in the CLI) or short-clip test drafts—always run full duration (`15s` default).
   - Never apply Python/OpenCV/FFmpeg visual post-processing hacks (no background lock-off masking, no procedural twinkling-star or snowfall overlays). Standard FFmpeg `-an`, `-c:v copy`, and `xfade` loop blending (`--mode crossfade`) are supported.
   - Secondary backends (only when specifically chosen with the owner): `--backend seedance` (Seedance 2.6 Flash via `fal.ai`, 1080p, ~\$0.41/s), `--backend omni` (Vertex AI Interactions, 3–10s first-last / 3–15s crossfade, 1080p, ~\$0.10/s), `--backend veo` (legacy Vertex fallback, 1080p, ~\$0.40/s). (`atelier veo-loop` remains supported as an alias.)
2. **State lanes, event order, timing & physical rules explicitly:**
   - Spell out each separated depth lane (left → right, right → left, up-avenue, down-river), exact off-screen entry and complete off-screen exit timing (or mid-crossing departure → empty gap → matching re-entry timing when anchored on `Start = End = scene.png`), event order for fireworks/smoke/lights, readable stationary body gestures with explicit beat timestamps (respecting the `0–2s` / `12.5–15s` hold window in `crossfade` mode), and real-world physical boundaries (vehicles staying cleanly within street/bridge/water lanes, clear of sidewalks and pedestrians).
3. **Lock art-style consistency on every animated object:**
   - Animate ONLY the objects that belonged to `scene.png` (matching their count, colors, proportions, and placement)—never invent extra vehicles, boats, pets, or props that weren't in the base painting.
   - **Prefer keeping hero moving vehicles and distinct walkers (plus their painted smoke/plumes) directly in Frame 0 (`Start = End = scene.png`, single-clip `--mode first-last`)** instead of erasing them and asking the video model to invent them from text. Even mid-ground hero vehicles (like a steam train + painted plume) drift in proportions and brushwork (e.g., cartoon-outlined steam puffs) when erased from Frame 0, whereas anchoring `Start = End = scene.png` keeps BOTH the departing and returning object pixel-faithful to `scene.png` in a single call.
   - Whenever an object *is* erased and re-entered from scratch (e.g., fireworks or generic distant crowd walkers), describe its **exact paint surface, brushwork, color palette, proportions, and soft wobbly edges** in positive terms (e.g., *"formed from loose matte gouache dabs with soft wobbly edges matching the rough brushwork of the surrounding buildings"*) rather than generic *"hand-painted car"* (which triggers cleaner outlined cartoon priors).
4. **Strictly positive-only phrasing & real-world physics:**
   - Never name unwanted artifacts in the motion prompt (writing *"zero circular ripple rings"* or *"never oversized blobs"* triggers literal rings/blobs; writing *"snowflakes"* can trigger giant 6-pointed clipart `❄️` icons).
   - Describe accurate positive physics instead (e.g., *"hundreds of soft, small matte white painted snow particles and flurries drifting steadily downward"*, *"calm, glassy dark water with softly shimmering horizontal golden reflections"*—snow melts silently on water and never splashes).

### Ask Before Spend & Run `atelier animate`
State the exact stage (`1080p` motion proof vs. `4K` final loop), backend, mode (`first-last` or `crossfade`), duration, resolution, call count, and estimated USD cost, and wait for the owner's explicit approval:
```bash
# Stage 2a — 1080p motion proof (~$3.53 for 15s; use scene.png directly when keeping hero moving vehicles/subjects in Frame 0):
atelier animate \
  --image workspace/<slug>/scene.png \
  --motion "<clear positive-only motion plan with exact lanes, event timing, physical rules, and scene.png brushwork style>" \
  --backend kling --mode first-last --duration 15 --resolution 1080p \
  --out workspace/<slug>/loop_1080p.mp4 --inspect-dir workspace/<slug>/frames_1080p

# (For active full-frame snow/rain with stationary-only subjects, pass --mode crossfade --crossfade-sec 1.5; pass scene_frame0.png only when Frame-0 cleanup was needed)

# Stage 2b — Native 4K final loop (~$8.24 for 15s, after owner approves Stage 2a):
atelier animate \
  --image workspace/<slug>/scene.png \
  --motion "<same proven positive-only motion plan>" \
  --backend kling --mode first-last --duration 15 --resolution 4k \
  --out workspace/<slug>/loop.mp4 --inspect-dir workspace/<slug>/frames_4k
```

## 4. Full-Frame Visual Inspection Gate & Hard 1-Attempt Stop Rule

Never rely on contact-sheet thumbnails alone and never deliver uninspected video. After `atelier animate` finishes, inspect **all** of the following via `view_file`:
1. `workspace/<slug>/frames/contact_sheet.png`
2. All middle frames (`frame_02`..`frame_05`) at full resolution
3. **Zoomed timeline strips across 12–16 frames** (extract with `ffmpeg` to check crossing walkers, distant stationary gestures, vehicles/smoke style lock on BOTH departure and re-entry, thin details like leashes, streetlamp/chalet depth occlusion, and **sky/weather strips + 0.5s-step temporal MAD** so dry-middle snow fade-outs or static distant figures are caught immediately)
4. Full-resolution first frame vs. last frame (`Start ≈ End` continuity) — plus:
   - For `Start = End = scene.png` with a **mid-crossing hero vehicle/walker (`--mode first-last`)**: inspect a zoomed **seam velocity strip** across `t = 13.5s → 14.95s → 0.05s → 1.5s` to verify smooth, constant cruising speed right through `t=15s → 0s` with zero ease-in/ease-out hesitation.
   - For `--mode crossfade`: inspect a zoomed **seam strip across the overlap window** (e.g. `t = 11.8s → 13.4s → 0.0s → 0.3s`) verifying zero double-exposure ghosting on stationary figures.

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
