# Atelier Status & Roadmap

## Current Architecture: Option 2 (Chat-First Living Painting Pipeline)

- **Cloud cleanup completed:** Retired Cloud Run service (`atelier-studio`), custom domain mapping (`atelier-living-art.cloud.run`), Cloud Run job (`atelier-render-worker`), and GCS workspace bucket (`gs://atelier-living-art-workspace`).
- **Repository streamlined:** Removed `web/`, `server/`, `Dockerfile`, and the 2.5D perspective/lane renderer. Replaced with the lean `atelier` Python CLI toolkit and test suite.
- **Reusable Asset Library live:** Created Google Drive `Atelier/Library/` (`Characters/`, `Houses/`, `Props/`, `Music/`) and indexed folder IDs in `library/catalog.json`.
- **Antigravity Skill installed:** Saved the `atelier-living-painting` workflow skill so every future episode runs cleanly in a fresh chat with spend confirmation and frame QA gates.

## Next Milestones

1. Produce the first full 1-hour Option 2 episode end-to-end from a reference image and visually inspect every stage.
2. Populate `Atelier/Library/` with signature recurring characters, cozy cottages/cafes, props, and reusable jazz suites.
3. Publish long-form episode + 9:16 YouTube Short + thumbnail directly from Google Drive `Atelier/`.
