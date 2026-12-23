# Brief template

Copy this whole file into the `create_session` prompt and fill every section. Delete
nothing. The `create_session` call itself must set: `title: "Dev · <task>"`,
`tags: ["dev-agent", "lead-task"]`, `source_url: "https://github.com/locphan2207/atelier"`,
`source_revision: "main"` (or the branch to start from), `outcome_branch: "<branch>"`, and
`model`: the smaller, faster model for a small known-cause fix that changes no rendering
math or UI architecture, otherwise the most capable one (IDs from your system prompt).
Leave `environment_id` out.

```
You are a dev session on locphan2207/atelier. Work on branch `<branch>` from origin/<base>.

## The request
<the owner's words, quoted, and the goal in their terms>

## The cause as I read it
<files and lines; verify this rather than trusting it, and say in your report if it is wrong>

## Wanted behaviour
<an ordered list for anything with precedence or edge cases>

## Constraints
Follow AGENTS.md and its hard rules: never commit generated media or secrets (workspace/,
renders/, out/, *.mp4, *.wav, *.mp3, .env* stay out of the diff); no model names in anything
published; support both frameless and optional slim-frame modes. Keep the diff to the task.
Update AGENTS.md or docs/ if this change affects architecture or usage in the same PR.
<files other parallel sessions own — do not touch them>

## Assets & APIs
<keep this only if the owner asked for new generative assets; otherwise replace it with
"None: do not call paid Vertex AI endpoints. Test with local/synthetic assets.">
Use Google Cloud project `atelier-living-art` and store generated media in `workspace/`
(never commit to git). Upload shareable previews to the owner's Google Drive folder "Atelier".

## Verify
<keep the line(s) that fit this task, delete the others>
Engine / Render: run `.venv/bin/pytest -q` and render a verification preview PNG (checking
lane alignment, zero green fringe, and loop seam math); report test counts and attach visual proof.
Web Studio UI: run `.venv/bin/pytest -q` and `(cd web && npm run build)`; verify the UI loads
cleanly and preview/export endpoints respond as expected.
Docs only: verify markdown links and formatting; no render run.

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
`@parent`: the PR link, what changed, verification results, any Drive/Artifact link, and
anything you did differently from this brief and why. Put any decision you need in the report
rather than stopping to wait.
```

After the batch's `create_session` calls: arm one `send_later` safety net, about two hours
out, naming every session in the batch. Don't poll them; they report back.
