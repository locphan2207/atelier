"""
Atelier Render Worker & Cloud Run Job Dispatcher.

Executes 2.5D living-painting render jobs (`preview_20s`, `release_10m`, `release_1h`,
`release_3h`, `short_9x16`) either in-process (local thread) or as an isolated
Cloud Run Job (`python -m server.render_worker --job-id <id>`).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image

from engine.audio_master import export_vertical_short, master_soundtrack, mux_long_form
from engine.perspective_renderer import SceneRenderer
from engine.scene_schema import SceneProject
from engine.vertex_client import DEFAULT_PROJECT_ID as DEFAULT_GCP_PROJECT_ID
from server.storage import WorkspaceStore, resolve_within

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WORKSPACE = Path(os.environ.get("ATELIER_WORKSPACE", str(REPO_ROOT / "workspace")))
DEFAULT_RENDER_EXECUTOR = "local"
DEFAULT_CLOUD_RUN_JOB_NAME = "atelier-render-worker"
DEFAULT_CLOUD_RUN_REGION = "us-east1"

CLOUD_RUN_MODES = ("release_10m", "release_1h", "release_3h")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_youtube_seo(project: SceneProject, duration_label: str) -> dict[str, Any]:
    lane_labels = [lane.label for lane in project.lanes if lane.enabled and lane.sprites]
    has_walkers = any(lane.enabled and lane.kind == "walker" and lane.sprites for lane in project.lanes)
    title_suffix = (
        f"({duration_label} Vintage Jazz & Cozy Snow)"
        if duration_label
        else "(Seamless Ambient Loop)"
    )
    title = f"{project.title} — Living Oil Painting {title_suffix}"
    description_lines = [
        f"Step inside {project.title} — a seamless living oil painting crafted with Atelier.",
        "",
        "Features:",
        f"- Continuous 1-point perspective motion ({', '.join(lane_labels) if lane_labels else 'vintage winter street'})",
        "- Twinkling Christmas tree lights, shining warm house windows, and curling chimney smoke",
        "- Depth-sorted falling snow" + (" & strolling sidewalk walkers" if has_walkers else ""),
        f"- Loudness-normalized ({project.audio.target_lufs:.0f} LUFS) vintage instrumental jazz soundtrack",
        "",
        "Designed for 4K/1080p Smart TVs, reading, studying, and cozy evenings.",
        "",
        "#LivingPainting #AmbientTV #ChristmasJazz #CozyWinter #Atelier",
    ]
    return {
        "title": title[:100],
        "description": "\n".join(description_lines),
        "tags": [
            "living painting",
            "ambient tv art",
            "christmas jazz",
            "cozy winter ambience",
            "vintage paris",
            "snowfall painting",
            "study ambience",
            "relaxing jazz",
            "atelier",
        ],
        "resolution": project.resolution,
        "fps": project.fps,
        "duration_label": duration_label,
        "frame_enabled": project.frame.enabled,
    }


def _extract_mode(job: dict[str, Any]) -> str:
    params = job.get("params") or {}
    if isinstance(params, dict) and params.get("mode"):
        return str(params["mode"])
    kind = str(job.get("kind") or "")
    if kind.startswith("render:"):
        return kind.split(":", 1)[1]
    return "preview_20s"


def execute_render_job(store: WorkspaceStore, job_id: str) -> dict[str, Any]:
    """
    Execute a persisted render job end-to-end against `store`.

    Updates `jobs/<job_id>.json` at each milestone, uploads outputs to `store`
    (evicting local media in GCS mode), and records `status="failed"` + `error`
    before re-raising on exception so Cloud Run Jobs exit non-zero.
    """
    job = store.load_job(job_id)
    if not job:
        raise FileNotFoundError(f"Job '{job_id}' not found")

    project_id = str(job["project_id"])
    params = job.get("params") if isinstance(job.get("params"), dict) else {}
    mode = _extract_mode(job)
    resolution_override = params.get("resolution")
    include_thumbnail = bool(params.get("include_thumbnail", True))
    include_seo = bool(params.get("include_seo", True))

    def _update_job(**updates: Any) -> dict[str, Any]:
        job.update(updates)
        job["updated_at"] = now_iso()
        store.save_job(job)
        return job

    try:
        _update_job(status="running", progress=0.05, message="Preparing 2.5D compositor...")
        proj, pdir = store.load_project(project_id)
        if resolution_override:
            proj = proj.model_copy(update={"resolution": resolution_override})

        duration_map: dict[str, tuple[float, str]] = {
            "preview_20s": (proj.loop_duration_sec, "20s Preview"),
            "release_10m": (600.0, "10 Minutes"),
            "release_1h": (3600.0, "1 Hour"),
            "release_3h": (10800.0, "3 Hours"),
            "short_9x16": (18.0, "18s Short"),
        }
        if mode not in duration_map:
            raise ValueError(f"Unsupported render mode: {mode!r}")
        target_sec, label = duration_map[mode]

        store.ensure_project_assets_local(proj)
        renders_dir = pdir / "renders" / job_id
        renders_dir.mkdir(parents=True, exist_ok=True)
        renderer = SceneRenderer(proj, pdir)
        outputs: dict[str, str] = {}
        keep_local_media = not store.is_gcs

        if include_thumbnail:
            thumb_arr = renderer.render_frame(0.18)
            thumb_path = renders_dir / "thumbnail.png"
            Image.fromarray(thumb_arr, mode="RGB").save(thumb_path)
            outputs["thumbnail"] = store.put_file(
                project_id,
                thumb_path.relative_to(pdir).as_posix(),
                thumb_path,
                content_type="image/png",
                keep_local=keep_local_media,
            )

        loop_mp4 = renders_dir / "loop_master.mp4"

        def _on_progress(done: int, total: int) -> None:
            frac = 0.05 + 0.65 * (done / max(1, total))
            _update_job(
                progress=round(frac, 3),
                message=f"Rendering seamless loop ({done}/{total} frames)...",
            )

        renderer.render_seamless_loop(loop_mp4, progress_cb=_on_progress)
        loop_rel = loop_mp4.relative_to(pdir).as_posix()
        outputs["loop_video"] = loop_rel

        track_paths = [
            resolve_within(pdir, tp)
            for tp in proj.audio.tracks
            if resolve_within(pdir, tp).exists()
        ]
        sfx_path = (
            resolve_within(pdir, proj.audio.ambient_sfx)
            if proj.audio.ambient_sfx
            else None
        )
        audio_m4a: Path | None = None
        if track_paths:
            _update_job(
                progress=0.76,
                message=f"Mastering {label} soundtrack ({proj.audio.target_lufs:.0f} LUFS)...",
            )
            audio_m4a = renders_dir / "soundtrack_master.m4a"
            master_soundtrack(
                track_paths,
                audio_m4a,
                target_sec,
                proj.audio,
                ambient_sfx_path=sfx_path,
            )
            outputs["audio"] = audio_m4a.relative_to(pdir).as_posix()

        if mode == "short_9x16":
            _update_job(progress=0.88, message="Exporting 9:16 vertical YouTube Short...")
            final_mp4 = renders_dir / f"{proj.id}_short_9x16.mp4"
            export_vertical_short(loop_mp4, audio_m4a, final_mp4, duration_sec=target_sec)
        else:
            _update_job(progress=0.88, message=f"Muxing {label} release (zero re-encode)...")
            final_mp4 = renders_dir / f"{proj.id}_{mode}.mp4"
            mux_long_form(loop_mp4, audio_m4a, final_mp4, target_duration_sec=target_sec)
        final_rel = final_mp4.relative_to(pdir).as_posix()
        outputs["video"] = final_rel

        if include_seo:
            seo_path = renders_dir / "youtube_seo.json"
            seo_bytes = (json.dumps(build_youtube_seo(proj, label), indent=2) + "\n").encode("utf-8")
            outputs["seo"] = store.put_file(
                project_id,
                seo_path.relative_to(pdir).as_posix(),
                seo_bytes,
                content_type="application/json",
                keep_local=keep_local_media,
            )

        _update_job(progress=0.95, message=f"Uploading {label} outputs...")
        store.put_file(
            project_id,
            loop_rel,
            loop_mp4,
            content_type="video/mp4",
            keep_local=keep_local_media,
        )
        if audio_m4a is not None:
            store.put_file(
                project_id,
                outputs["audio"],
                audio_m4a,
                content_type="audio/mp4",
                keep_local=keep_local_media,
            )
        store.put_file(
            project_id,
            final_rel,
            final_mp4,
            content_type="video/mp4",
            keep_local=keep_local_media,
        )

        return _update_job(
            status="completed",
            progress=1.0,
            message=f"Finished {label} export",
            outputs=outputs,
            error=None,
        )
    except Exception as exc:  # noqa: BLE001
        _update_job(status="failed", error=str(exc), message=f"Render failed: {exc}")
        raise


def _get_gcp_access_token() -> str:
    """Fetch an OAuth2 access token from Application Default Credentials / metadata server."""
    import google.auth
    import google.auth.transport.requests

    credentials, _ = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    if not credentials.valid or not credentials.token:
        credentials.refresh(google.auth.transport.requests.Request())
    if not credentials.token:
        raise RuntimeError("Failed to obtain GCP access token for Cloud Run Job dispatch")
    return str(credentials.token)


def dispatch_cloud_run_job(
    job_id: str,
    *,
    gcp_project: str | None = None,
    region: str | None = None,
    job_name: str | None = None,
    timeout_sec: float = 30.0,
) -> dict[str, Any]:
    """Trigger a Cloud Run Job execution via the Cloud Run Jobs v2 REST API."""
    proj = (gcp_project or os.environ.get("GCP_PROJECT_ID", DEFAULT_GCP_PROJECT_ID)).strip()
    reg = (region or os.environ.get("CLOUD_RUN_REGION", DEFAULT_CLOUD_RUN_REGION)).strip()
    jname = (job_name or os.environ.get("CLOUD_RUN_JOB_NAME", DEFAULT_CLOUD_RUN_JOB_NAME)).strip()

    url = f"https://{reg}-run.googleapis.com/v2/projects/{proj}/locations/{reg}/jobs/{jname}:run"
    payload = {
        "overrides": {
            "containerOverrides": [
                {
                    "args": ["python", "-m", "server.render_worker", "--job-id", job_id],
                    "env": [{"name": "ATELIER_JOB_ID", "value": job_id}],
                }
            ]
        }
    }
    token = _get_gcp_access_token()
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Cloud Run Job dispatch failed ({exc.code}): {detail[:400]}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Execute an Atelier render job.")
    parser.add_argument(
        "--job-id",
        default=os.environ.get("ATELIER_JOB_ID", ""),
        help="Persisted job ID to execute (or set ATELIER_JOB_ID).",
    )
    parser.add_argument(
        "--workspace",
        default=None,
        help="Optional local workspace directory override.",
    )
    args = parser.parse_args(argv)
    job_id = str(args.job_id or "").strip()
    if not job_id:
        print("Error: --job-id or ATELIER_JOB_ID is required.", file=sys.stderr)
        return 2

    storage_backend = os.environ.get("STORAGE_BACKEND", "local").strip().lower()
    use_isolated_scratch = storage_backend == "gcs" and not args.workspace
    if use_isolated_scratch:
        ws_root = Path(tempfile.gettempdir()) / f"atelier-job-{job_id}"
        ws_root.mkdir(parents=True, exist_ok=True)
    else:
        ws_root = Path(args.workspace or os.environ.get("ATELIER_WORKSPACE", str(DEFAULT_WORKSPACE))).resolve()

    store = WorkspaceStore(ws_root)
    try:
        execute_render_job(store, job_id)
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"Render job {job_id} failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if use_isolated_scratch:
            shutil.rmtree(ws_root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
