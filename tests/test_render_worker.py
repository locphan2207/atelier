"""Offline tests for server/render_worker.py and Cloud Run Job dispatch routing."""

from __future__ import annotations

import io
import json
import threading
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from server import render_worker
from server.app import create_app
from server.storage import WorkspaceStore
from tests.test_storage import FakeGCSClient


class _StubRenderer:
    """Fast deterministic stub for SceneRenderer so worker tests run in milliseconds."""

    def __init__(self, project: Any, project_dir: Path, **_kwargs: Any) -> None:
        self.project = project
        self.project_dir = project_dir

    def render_frame(self, _t: float) -> np.ndarray:
        return np.full((36, 64, 3), 180, dtype=np.uint8)

    def render_seamless_loop(self, out_mp4: Path, progress_cb: Any = None) -> Path:
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        if progress_cb:
            progress_cb(5, 10)
            progress_cb(10, 10)
        out_mp4.write_bytes(b"fake-loop-mp4-bytes")
        return out_mp4


def _stub_master_soundtrack(
    track_paths: list[Path],
    output_m4a: Path,
    target_duration_sec: float,
    cfg: Any,
    ambient_sfx_path: Path | None = None,
) -> Path:
    output_m4a.parent.mkdir(parents=True, exist_ok=True)
    output_m4a.write_bytes(f"m4a:{len(track_paths)}:{target_duration_sec}:{cfg.target_lufs}".encode("utf-8"))
    return output_m4a


def _stub_mux_long_form(
    loop_video_mp4: Path,
    audio_m4a: Path | None,
    output_mp4: Path,
    target_duration_sec: float,
) -> Path:
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    output_mp4.write_bytes(
        f"mux:{loop_video_mp4.name}:{audio_m4a.name if audio_m4a else 'none'}:{target_duration_sec}".encode("utf-8")
    )
    return output_mp4


def _stub_export_vertical_short(
    loop_video_mp4: Path,
    audio_m4a: Path | None,
    output_short_mp4: Path,
    duration_sec: float = 18.0,
) -> Path:
    output_short_mp4.parent.mkdir(parents=True, exist_ok=True)
    output_short_mp4.write_bytes(f"short:{loop_video_mp4.name}:{duration_sec}".encode("utf-8"))
    return output_short_mp4


def test_execute_render_job_gcs_uploads_outputs_tracks_progress_and_evicts_local(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_gcs = FakeGCSClient()
    store = WorkspaceStore(
        tmp_path / "worker_ws",
        storage_backend="gcs",
        gcs_bucket="atelier-worker-test",
        gcs_client=fake_gcs,
    )
    proj = store.bootstrap_default_project()

    # Attach a dummy audio track so audio mastering milestone is exercised too
    track_rel = store.put_file(
        proj.id,
        "assets/track_jazz.wav",
        b"RIFF-fake-wav",
        content_type="audio/wav",
        keep_local=False,
    )
    proj.audio.tracks = [track_rel]
    store.save_project(proj)

    # Seed persisted job record
    job_id = "job_1h_test"
    store.save_job(
        {
            "id": job_id,
            "project_id": proj.id,
            "kind": "render:release_1h",
            "status": "queued",
            "progress": 0.0,
            "message": "Queued on Cloud Run render worker...",
            "created_at": "2026-12-23T12:00:00+00:00",
            "updated_at": "2026-12-23T12:00:00+00:00",
            "outputs": {},
            "error": None,
            "executor": "cloud_run_job",
            "params": {
                "mode": "release_1h",
                "resolution": "4k",
                "include_thumbnail": True,
                "include_seo": True,
            },
        }
    )

    progress_history: list[tuple[str, float]] = []
    orig_save_job = store.save_job

    def _recording_save_job(rec: dict[str, Any]) -> None:
        progress_history.append((str(rec["status"]), float(rec["progress"])))
        orig_save_job(rec)

    monkeypatch.setattr(store, "save_job", _recording_save_job)
    monkeypatch.setattr(render_worker, "SceneRenderer", _StubRenderer)
    monkeypatch.setattr(render_worker, "master_soundtrack", _stub_master_soundtrack)
    monkeypatch.setattr(render_worker, "mux_long_form", _stub_mux_long_form)

    final_job = render_worker.execute_render_job(store, job_id)

    assert final_job["status"] == "completed"
    assert final_job["progress"] == 1.0
    assert final_job["error"] is None
    assert final_job["outputs"]["video"] == f"renders/{job_id}/{proj.id}_release_1h.mp4"
    assert final_job["outputs"]["loop_video"] == f"renders/{job_id}/loop_master.mp4"
    assert final_job["outputs"]["audio"] == f"renders/{job_id}/soundtrack_master.m4a"
    assert final_job["outputs"]["thumbnail"] == f"renders/{job_id}/thumbnail.png"
    assert final_job["outputs"]["seo"] == f"renders/{job_id}/youtube_seo.json"

    # Milestones progressed monotonically up to 1.0
    progress_vals = [p for _, p in progress_history]
    assert 0.05 in progress_vals
    assert 0.76 in progress_vals
    assert 0.88 in progress_vals
    assert 0.95 in progress_vals
    assert progress_vals[-1] == 1.0

    # All outputs uploaded to GCS
    bucket = fake_gcs.bucket("atelier-worker-test")
    for rel in final_job["outputs"].values():
        assert f"projects/{proj.id}/{rel}" in bucket.objects

    # SEO JSON reflects resolution override ("4k") and 1 Hour duration label
    seo_raw = bucket.objects[f"projects/{proj.id}/renders/{job_id}/youtube_seo.json"].decode("utf-8")
    seo = json.loads(seo_raw)
    assert seo["resolution"] == "4k"
    assert seo["duration_label"] == "1 Hour"

    # Large media files evicted from local disk in GCS mode
    renders_dir = store.project_dir(proj.id) / "renders" / job_id
    assert not (renders_dir / "loop_master.mp4").exists()
    assert not (renders_dir / "soundtrack_master.m4a").exists()
    assert not (renders_dir / f"{proj.id}_release_1h.mp4").exists()


def test_execute_render_job_records_failure_and_reraises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = WorkspaceStore(tmp_path / "ws", storage_backend="local")
    proj = store.bootstrap_default_project()

    job_id = "job_fail_1"
    store.save_job(
        {
            "id": job_id,
            "project_id": proj.id,
            "kind": "render:release_1h",
            "status": "queued",
            "progress": 0.0,
            "message": "Queued",
            "created_at": "2026-12-23T12:00:00+00:00",
            "updated_at": "2026-12-23T12:00:00+00:00",
            "outputs": {},
            "error": None,
            "executor": "cloud_run_job",
            "params": {"mode": "release_1h"},
        }
    )

    class _ExplodingRenderer(_StubRenderer):
        def render_seamless_loop(self, out_mp4: Path, progress_cb: Any = None) -> Path:
            raise RuntimeError("ffmpeg crashed mid-loop")

    monkeypatch.setattr(render_worker, "SceneRenderer", _ExplodingRenderer)

    with pytest.raises(RuntimeError, match="ffmpeg crashed mid-loop"):
        render_worker.execute_render_job(store, job_id)

    persisted = store.load_job(job_id)
    assert persisted is not None
    assert persisted["status"] == "failed"
    assert "ffmpeg crashed mid-loop" in str(persisted["error"])


def test_cli_accepts_job_id_flag_and_env_var(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = tmp_path / "cli_ws"
    store = WorkspaceStore(ws, storage_backend="local")
    proj = store.bootstrap_default_project()

    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setenv("ATELIER_WORKSPACE", str(ws))
    monkeypatch.setattr(render_worker, "SceneRenderer", _StubRenderer)
    monkeypatch.setattr(render_worker, "mux_long_form", _stub_mux_long_form)
    monkeypatch.setattr(render_worker, "export_vertical_short", _stub_export_vertical_short)

    # 1) --job-id CLI flag
    store.save_job(
        {
            "id": "cli_flag_job",
            "project_id": proj.id,
            "kind": "render:preview_20s",
            "status": "queued",
            "progress": 0.0,
            "message": "Queued",
            "created_at": "2026-12-23T12:00:00+00:00",
            "updated_at": "2026-12-23T12:00:00+00:00",
            "outputs": {},
            "error": None,
            "params": {"mode": "preview_20s", "include_thumbnail": True, "include_seo": True},
        }
    )
    rc1 = render_worker.main(["--job-id", "cli_flag_job", "--workspace", str(ws)])
    assert rc1 == 0
    done1 = store.load_job("cli_flag_job")
    assert done1 is not None and done1["status"] == "completed"

    # 2) ATELIER_JOB_ID env var fallback
    store.save_job(
        {
            "id": "cli_env_job",
            "project_id": proj.id,
            "kind": "render:short_9x16",
            "status": "queued",
            "progress": 0.0,
            "message": "Queued",
            "created_at": "2026-12-23T12:00:01+00:00",
            "updated_at": "2026-12-23T12:00:01+00:00",
            "outputs": {},
            "error": None,
            "params": {"mode": "short_9x16", "include_thumbnail": False, "include_seo": False},
        }
    )
    monkeypatch.setenv("ATELIER_JOB_ID", "cli_env_job")
    rc2 = render_worker.main([])
    assert rc2 == 0
    done2 = store.load_job("cli_env_job")
    assert done2 is not None and done2["status"] == "completed"
    assert done2["outputs"]["video"].endswith("_short_9x16.mp4")

    # 3) Missing job ID returns exit code 2
    monkeypatch.delenv("ATELIER_JOB_ID", raising=False)
    assert render_worker.main([]) == 2


def test_render_routing_dispatches_long_form_to_cloud_run_and_preview_locally(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_gcs = FakeGCSClient()
    dispatched: list[str] = []
    local_done = threading.Event()

    def _fake_dispatcher(job_id: str) -> dict[str, Any]:
        dispatched.append(job_id)
        return {"metadata": {"name": f"exec-{job_id}"}}

    def _fake_local_execute(store: WorkspaceStore, job_id: str) -> dict[str, Any]:
        rec = store.load_job(job_id)
        assert rec is not None
        rec["status"] = "completed"
        rec["progress"] = 1.0
        rec["message"] = "Local stub complete"
        store.save_job(rec)
        local_done.set()
        return rec

    monkeypatch.setattr("server.app.execute_render_job", _fake_local_execute)

    app = create_app(
        workspace_root=tmp_path / "ws",
        storage_backend="gcs",
        gcs_bucket="atelier-routing",
        gcs_client=fake_gcs,
        render_executor="cloud_run_job",
        cloud_run_job_name="atelier-render-worker",
        cloud_run_region="us-east1",
        render_dispatcher=_fake_dispatcher,
    )
    client = TestClient(app)

    # Health exposes render_executor and cloud_run_job
    health = client.get("/api/health").json()
    assert health["render_executor"] == "cloud_run_job"
    assert health["cloud_run_job"] == "atelier-render-worker"

    # Long-form modes dispatch to Cloud Run Job with params persisted first
    for mode in ("release_10m", "release_1h", "release_3h"):
        r = client.post(
            "/api/projects/parisian-boulevard/render",
            json={"mode": mode, "resolution": "4k", "include_thumbnail": True, "include_seo": True},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["executor"] == "cloud_run_job"
        assert body["params"]["mode"] == mode
        assert body["params"]["resolution"] == "4k"
        assert body["id"] in dispatched

        # Persisted in GCS jobs/<job_id>.json
        bucket = fake_gcs.bucket("atelier-routing")
        persisted = json.loads(bucket.objects[f"jobs/{body['id']}.json"].decode("utf-8"))
        assert persisted["params"]["mode"] == mode
        assert persisted["executor"] == "cloud_run_job"

    assert len(dispatched) == 3

    # preview_20s runs locally even when RENDER_EXECUTOR=cloud_run_job
    r_prev = client.post(
        "/api/projects/parisian-boulevard/render",
        json={"mode": "preview_20s"},
    )
    assert r_prev.status_code == 200
    prev_job = r_prev.json()
    assert prev_job["executor"] == "local"
    assert prev_job["id"] not in dispatched
    assert local_done.wait(timeout=3.0)


def test_render_routing_marks_job_failed_when_dispatch_errors(tmp_path: Path) -> None:
    def _failing_dispatcher(_job_id: str) -> None:
        raise RuntimeError("Cloud Run Jobs API 503 unavailable")

    app = create_app(
        workspace_root=tmp_path / "ws",
        render_executor="cloud_run_job",
        render_dispatcher=_failing_dispatcher,
    )
    client = TestClient(app)

    r = client.post("/api/projects/parisian-boulevard/render", json={"mode": "release_1h"})
    assert r.status_code == 502

    jobs = client.get("/api/projects/parisian-boulevard/jobs").json()
    assert len(jobs) == 1
    assert jobs[0]["status"] == "failed"
    assert "503 unavailable" in (jobs[0]["error"] or "")


def test_dispatch_cloud_run_job_builds_exact_v2_rest_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    class _FakeHTTPResponse:
        def __init__(self, body: bytes) -> None:
            self._buf = io.BytesIO(body)

        def read(self) -> bytes:
            return self._buf.read()

        def __enter__(self) -> "_FakeHTTPResponse":
            return self

        def __exit__(self, *_args: Any) -> None:
            return None

    def _fake_urlopen(req: urllib.request.Request, timeout: float = 0) -> _FakeHTTPResponse:
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["payload"] = json.loads((req.data or b"{}").decode("utf-8"))
        captured["timeout"] = timeout
        return _FakeHTTPResponse(b'{"name": "projects/atelier-living-art/locations/us-east1/operations/op1"}')

    monkeypatch.setattr(render_worker, "_get_gcp_access_token", lambda: "ya29.test-token")
    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)

    resp = render_worker.dispatch_cloud_run_job(
        "job_xyz789",
        gcp_project="atelier-living-art",
        region="us-east1",
        job_name="atelier-render-worker",
    )

    assert resp["name"].endswith("/operations/op1")
    assert (
        captured["url"]
        == "https://us-east1-run.googleapis.com/v2/projects/atelier-living-art/locations/us-east1/jobs/atelier-render-worker:run"
    )
    assert captured["method"] == "POST"
    assert captured["headers"]["Authorization"] == "Bearer ya29.test-token"
    assert captured["headers"]["Content-type"] == "application/json"
    override = captured["payload"]["overrides"]["containerOverrides"][0]
    assert override["args"] == ["python", "-m", "server.render_worker", "--job-id", "job_xyz789"]
    assert override["env"] == [{"name": "ATELIER_JOB_ID", "value": "job_xyz789"}]


def test_health_defaults_to_local_executor(tmp_path: Path) -> None:
    app = create_app(workspace_root=tmp_path / "ws")
    client = TestClient(app)
    health = client.get("/api/health").json()
    assert health["render_executor"] == "local"
    assert health["cloud_run_job"] is None
