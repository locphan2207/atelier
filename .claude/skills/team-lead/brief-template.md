# Brief template

Copy this whole file into the `create_session` prompt and fill every section. Delete
nothing. The `create_session` call itself must set: `title: "Dev · <task>"`,
`tags: ["dev-agent", "lead-task"]`, `source_url: "https://github.com/locphan2207/atelier"`,
`source_revision: "main"` (or the branch to start from), `outcome_branch: "<branch>"`, and
`model`: the smaller, faster model for a small known-cause fix that changes no architecture,
compositor, or canvas behavior, otherwise the most capable one (IDs from your system prompt).
Leave `environment_id` out.

```
You are a dev session on locphan2207/atelier. Work on branch `<branch>` from origin/<base>.

## The request
<the owner's words, quoted, and the goal in their terms>

## The cause / context as I read it
<files and lines; verify this rather than trusting it, and say in your report if it is wrong>

## Wanted behaviour
<an ordered list for anything with precedence or edge cases>

## Constraints
Follow AGENTS.md and its hard rules: never commit generated media or secrets (workspace/* except
workspace/.keep, renders/, out/, *.mp4, *.wav, *.mp3, .env* stay out of git); preserve exact
1-point perspective 1/z endless parade math (zero crossfade dissolving or mid-street vanishing);
keep frameless full-bleed as default with slim gold frame as an optional toggle; master audio at
-15 LUFS, 48 kHz stereo AAC (-ar 48000) with explicit -t duration on stream-copy muxes; keep SPA
index.html uncached (Cache-Control: no-store); do not burn paid Vertex AI credits during tests;
and include no model names in anything committed or published. Keep the diff to the task. Update
AGENTS.md / docs/ in the same PR if this change affects commands, contracts, or architecture.
<files other parallel sessions own — do not touch them>

## Verify
<keep the line(s) that fit this task, delete the others>
Frontend / 60 FPS canvas / UI: run `(cd web && npm run build)`, start the studio locally,
inspect in a headless browser at desktop and mobile widths with zero console/page errors,
verify 60 FPS canvas playback and transparent sprite cutouts, and publish the screenshots as
a private Artifact page (no one can open a path in your container); put the Artifact link in
the PR and your report.
Engine / audio / API: run `.venv/bin/pytest -v`; for visual or audio changes, verify exact
loop periodicity (t=0.0 vs t=1.0), 48 kHz AAC sample rate, and attach verification frames if
compositing changed.
Deploy: deploy `atelier-studio` via gcloud to Cloud Run (`atelier-living-art`, `us-east1`,
`--memory=4Gi --cpu=4 --no-cpu-throttling --timeout=900`), verify `Ready: True` and the live
URL (`https://atelier-living-art.cloud.run`), and report the revision and URL.
Docs or skills only: no build or browser run.

## Git and PR
Commits are authored as `Loc Phan <locphan2207@gmail.com>`: no Co-Authored-By line, no
`Claude-Session:` line, no model names, in commit messages and PR descriptions. Run git with
`GIT_AUTHOR_NAME="Loc Phan" GIT_COMMITTER_NAME="Loc Phan"`; the environment sets them to `locphan2207`.
Push the branch after the first working commit and at each milestone. Merge commits, never
rebase; merge origin/main into your branch before opening the PR. Open the PR against main;
its description says what changed, why, and the verification results, in plain words.
<for a proposal instead: publish it as a private Artifact page that reads well at phone width,
do NOT open a PR; report the link and wait>

## Reporting back
When the PR is open, or if you need a decision, call `send_message` with `session_id`
`@parent`: the PR link, what changed, the verification results, the Artifact link (if any), and
anything you did differently from this brief and why. Put any decision you need in the report
rather than stopping to wait.
```

After the batch's `create_session` calls: arm one `send_later` safety net, about two hours
out, naming every session in the batch. Don't poll them; they report back.
