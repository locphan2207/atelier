---
name: atelier-songwriter
description: "Optional standalone prompt-authoring skill for designing cohesive ambient albums and playlists in Suno (defaulting to v6.1) for locphan2207/atelier. Writes numbered track titles, cohesive style prompts, and tailored exclude styles for either a Claude in Chrome batch run or manual copy-paste—never calls AI music APIs or generates audio inside Atelier. Use when writing Suno prompts for an ambient playlist or episode soundtrack."
---
# Atelier Songwriter — Cohesive Ambient Album Prompts for Suno

Author ready-to-use, cohesive ambient album prompts for **Suno** (defaulting to **v6.1**) so the owner can generate tracks in Suno, audition both takes, download chosen **WAV** files, and upload them to Google Drive for `atelier-music` to master.

- **Hard Boundary:** This skill is **strictly prompt-authoring only**. Never call any AI music APIs, never generate audio inside Atelier, and never alter `atelier-music`'s rule (which strictly curates and masters the owner's uploaded Google Drive audio files).
- **Input:** Reference YouTube URL, plain-English mood/scene description, or an active Atelier episode's scene/mood + track count + run mode (`Claude in Chrome` or `Manual`).
- **Output:** Either a single copy-pasteable Suno batch prompt for Claude in Chrome, or individually copyable manual track blocks—always followed by the audition/extend/WAV-only handoff reminder.

---

## 1. Interactive Intake (Ask Before Writing Prompts)

Ask only for what the owner has not already specified (in one concise turn using `ask_question` or a short checklist). Do **not** generate track prompts until these three inputs are clear:

1. **Vibe source** (choose one):
   - **Reference YouTube URL** — Inspect its title, channel, description, and tags using web browse/search to infer the musical genre, era, instrumentation, and mood. **State transparently** that you are inferring the style from the video's metadata/description rather than listening to its audio.
   - **Plain-English mood or scene** — e.g., *"New Year's Eve in NYC"*, *"rainy Parisian cafe jazz"*, *"snowy village cabin"*.
   - **Current Atelier episode** — Reuse the active episode's setting, season, time of day, and emotional mood if already working on one.
2. **Track count & optional settings:**
   - **How many tracks** to write *(briefly note as a rule of thumb: **~12 tracks at 4–5 min ≈ 1 hour** of unique music)*.
   - **Starting track number** *(optional; default `01`, or e.g. `13` when topping up an existing playlist)*.
   - **Suno model version** *(optional; default **`v6.1`**, or **`v6.1-wild`** for extra melodic variety)*.
   - *(Vocals are OFF by default—**Instrumental ON**—unless the owner explicitly asks for vocals.)*
3. **How to run them:**
   - **Claude in Chrome** — One complete batch prompt to paste into Claude in Chrome for `https://suno.com/create`.
   - **Manual** — Shared settings block plus individual 1-click copy-paste blocks for every track.

---

## 2. Cohesive Album & Prompt Design

Design the full tracklist as a single cohesive record suited for long-form ambient TV listening:

1. **Suno Mode Defaults:**
   - **Version:** `v6.1` (or `v6.1-wild` if requested).
   - **Custom mode:** **ON**
   - **Instrumental:** **ON** *(unless the owner explicitly asked for vocals)*.
2. **Locked Sonic Glue (Every Track):**
   - Keep a consistent musical DNA across every track: shared era and genre foundation, warm analog recording texture, natural intimate room reverb, subtle vinyl/tape warmth, and calm steady background dynamics with **zero jarring volume spikes** and smooth, gentle endings.
3. **Gentle Emotional & Pacing Arc (Scaled to Track Count):**
   - Shape the playlist into a smooth journey scaled to the requested count:
     - *~12 tracks:* twilight arrival → cozy lounge warmth → gentle peak mood → quiet late-night wind-down.
     - *Smaller batch (e.g., 4–6 tracks):* soft opening → warm centerpiece → calm wind-down.
     - *Top-up batch (e.g., starting at `13`):* seamless continuation arc that blends naturally with the existing playlist.
4. **Rotate Lead Instruments & Gentle BPMs:**
   - Vary the featured lead voice and gentle tempo across tracks so the album feels like a real record rather than repeats of one prompt.
   - For vintage jazz / lounge moods, rotate leads such as **felt piano, Harmon-muted trumpet, breathy tenor sax, hollow-body jazz guitar, vibraphone, warm clarinet, flugelhorn, and understated strings** (for other genres—folk, classical, chamber, ambient, lo-fi—rotate an equally rich, genre-authentic acoustic/analog palette).
   - Keep BPM transitions gradual between adjacent tracks so the album flows effortlessly across 4-second crossfades in `atelier-music`.
5. **Tailored Shared Exclude Styles (Negative Prompt):**
   - Write one comma-separated **Exclude Styles** string used on **every track** that blocks:
     - **Vocals** *(unless requested)*: `vocals, singing, voice, choir, humming, spoken word, rap`
     - **Harsh / jarring textures:** `harsh brass, loud drums, aggressive percussion, piercing treble, distortion, sudden volume spikes, abrupt endings`
     - **Modern / clashing genres:** `modern pop synths, EDM, trap drums, 808s, autotune, heavy bass drops`
     - **Scene-specific clichés:** tailor explicitly to the scene (for example, block `sleigh bells, jingle bells, loud fireworks, explosions, cheering crowd` on a New Year's Eve playlist; block `loud thunderclaps, sirens, car horns` on a rainy night playlist; block holiday chimes on non-holiday winter scenes).
6. **Clean Numbered Track Titles:**
   - Format every title as `01 - <Title>`, `02 - <Title>`, ... (2-digit zero-padded starting from the chosen starting track number) so downloaded WAVs sort automatically in album order for `atelier-music`.
   - Keep titles evocative, concise, and strictly free of AI model or version names.

---

## 3. Output Format (Branch Based on Owner's Choice)

### Mode A: Claude in Chrome (Single Batch Prompt)

Deliver **one clean, self-contained fenced code block** (` ```text `) ready to paste directly into Claude in Chrome. The batch prompt MUST include:

1. **Target URL & Pre-Flight Verification:**
   - Open `https://suno.com/create`.
   - Verify the user is **logged in on a paid plan** and that **`v6.1`** *(or `v6.1-wild` if requested)* is selected. **Stop immediately and report to the user** if not logged in, not on a paid plan, or if the version cannot be selected.
2. **Per-Track Settings & Shared Exclude Styles:**
   - Confirm **Custom mode ON** and **Instrumental ON** *(unless vocals were explicitly requested)* for every track.
   - Paste the exact shared **Exclude Styles** into the Exclude Styles field on **every** track.
3. **Hard Safety Guardrails:**
   - **Do NOT click Download** or **Unlock & Download** during generation (never waste monthly download credits).
   - **Do NOT click any billing, upgrade, subscription, or credit-purchase buttons.**
   - *(If the user later asks Claude in Chrome to download selected favorites in a separate follow-up, only download **WAV** files—never MP3.)*
4. **Queueing Loop & Reporting:**
   - For each track in order: clear previous Title/Style/Exclude fields, enter the exact numbered **Title** (`NN - <Title>`), **Style**, and shared **Exclude Styles**, click **Create**, wait **5–10 seconds** to confirm the track queued cleanly, then continue to the next track.
   - Once all tracks are submitted, stop and report a concise checklist of which tracks were queued (and any errors or skipped tracks).
5. **The Complete Tracklist Inside the Block:**
   - Include the exact `Exclude Styles` string once at the top, followed by every track's `Title` and `Style` cleanly formatted so Claude in Chrome can execute end-to-end without ambiguity.

### Mode B: Manual (Individual Copy-Paste Blocks)

Structure the response cleanly for fast 1-click copying into `https://suno.com/create`:

1. **Shared Settings** at the top:
   - Model: `v6.1` *(or `v6.1-wild`)* · `Custom: ON` · `Instrumental: ON` *(or vocals if requested)*
   - **Shared Exclude Styles** in its own dedicated fenced code block (` ```text `).
2. **One Clearly Labeled Section Per Track** (`### 01 - <Title>`, `### 02 - <Title>`, ...):
   - Optional 1-line note outside the code blocks noting the arc stage, lead instrument, and approximate BPM.
   - **Title:** exact numbered title (`01 - <Title>`).
   - **Style:** its own dedicated fenced code block (` ```text `) containing *only* the Suno style prompt so each track is 1-click copy-pasteable.

---

## 4. Closing Handoff Reminder (Include in Both Modes)

Always end with a short 3-step reminder:

1. **Audition both takes** Suno generates for each track and star your favorite take.
2. **Extend any short favorites *before* clicking Unlock & Download (WAV)** so each track reaches full length (4–5 min) without burning extra download credits.
3. **Download WAVs only** (never MP3—if using Claude in Chrome later to download your picked takes, make sure it **only downloads WAVs**), then upload the chosen `.wav` files to Google Drive (e.g., `Atelier/Library/Music/` or an episode folder) so `atelier-music` can master them to `-15 LUFS`.
