"""Offline unit and API tests for WorkspaceStore (local & GCS backends, persistent jobs, V4 signed URLs)."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from server.app import create_app
from server.storage import InvalidPathError, WorkspaceStore


class FakeBlob:
    def __init__(self, bucket: "FakeBucket", name: str) -> None:
        self._bucket = bucket
        self.name = name
        self.content_type: str | None = None

    def exists(self) -> bool:
        return self.name in self._bucket.objects

    def upload_from_string(self, data: bytes | str, content_type: str | None = None) -> None:
        raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
        self._bucket.objects[self.name] = raw
        if content_type:
            self._bucket.content_types[self.name] = content_type
            self.content_type = content_type

    def upload_from_filename(self, filename: str, content_type: str | None = None) -> None:
        raw = Path(filename).read_bytes()
        self.upload_from_string(raw, content_type=content_type)

    def download_as_bytes(self) -> bytes:
        if self.name not in self._bucket.objects:
            raise FileNotFoundError(self.name)
        return self._bucket.objects[self.name]

    def download_as_text(self, encoding: str = "utf-8") -> str:
        return self.download_as_bytes().decode(encoding)

    def download_to_filename(self, filename: str) -> None:
        Path(filename).write_bytes(self.download_as_bytes())

    def generate_signed_url(self, **kwargs: Any) -> str:
        if self._bucket.disable_signed_urls:
            raise NotImplementedError("Signed URLs disabled in mock")
        self._bucket.signed_url_calls.append({"blob": self.name, **kwargs})
        params: dict[str, str] = {"X-Goog-Algorithm": "GOOG4-RSA-SHA256"}
        if "response_disposition" in kwargs:
            params["response-content-disposition"] = str(kwargs["response_disposition"])
        return f"https://storage.googleapis.com/{self._bucket.name}/{self.name}?{urlencode(params)}"


class FakeBucket:
    def __init__(self, name: str, disable_signed_urls: bool = False) -> None:
        self.name = name
        self.objects: dict[str, bytes] = {}
        self.content_types: dict[str, str] = {}
        self.signed_url_calls: list[dict[str, Any]] = []
        self.disable_signed_urls = disable_signed_urls

    def blob(self, name: str) -> FakeBlob:
        b = FakeBlob(self, name)
        b.content_type = self.content_types.get(name)
        return b

    def list_blobs(self, prefix: str = "") -> list[FakeBlob]:
        return [self.blob(k) for k in sorted(self.objects) if k.startswith(prefix)]


class FakeGCSClient:
    def __init__(self, disable_signed_urls: bool = False) -> None:
        self._buckets: dict[str, FakeBucket] = {}
        self._disable_signed_urls = disable_signed_urls

    def bucket(self, name: str) -> FakeBucket:
        if name not in self._buckets:
            self._buckets[name] = FakeBucket(name, disable_signed_urls=self._disable_signed_urls)
        return self._buckets[name]


def _make_png_bytes(color: tuple[int, int, int] = (200, 160, 70), size: tuple[int, int] = (64, 36)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


def test_gcs_bootstrap_does_not_overwrite_saved_edits_on_restart(tmp_path: Path) -> None:
    fake_gcs = FakeGCSClient()
    ws1 = tmp_path / "container_1"
    ws2 = tmp_path / "container_2"

    # First container cold start seeds parisian-boulevard into GCS
    app1 = create_app(
        workspace_root=ws1,
        storage_backend="gcs",
        gcs_bucket="test-atelier-bucket",
        gcs_client=fake_gcs,
    )
    client1 = TestClient(app1)

    r_health = client1.get("/api/health")
    assert r_health.status_code == 200
    health = r_health.json()
    assert health["storage_backend"] == "gcs"
    assert health["gcs_bucket"] == "test-atelier-bucket"
    assert health["projects_count"] == 1

    bucket = fake_gcs.bucket("test-atelier-bucket")
    assert "projects/parisian-boulevard/project.json" in bucket.objects
    assert "projects/parisian-boulevard/assets/bg_empty.png" in bucket.objects

    # User edits project via PUT
    proj = client1.get("/api/projects/parisian-boulevard").json()
    proj["title"] = "Custom Midnight Boulevard"
    proj["snow"]["density"] = 1.75
    r_put = client1.put("/api/projects/parisian-boulevard", json=proj)
    assert r_put.status_code == 200
    assert r_put.json()["title"] == "Custom Midnight Boulevard"

    # Simulated container restart with brand-new empty local directory + same GCS bucket
    app2 = create_app(
        workspace_root=ws2,
        storage_backend="gcs",
        gcs_bucket="test-atelier-bucket",
        gcs_client=fake_gcs,
    )
    client2 = TestClient(app2)
    reloaded = client2.get("/api/projects/parisian-boulevard").json()
    assert reloaded["title"] == "Custom Midnight Boulevard"
    assert reloaded["snow"]["density"] == 1.75


def test_gcs_write_through_upload_clone_and_jobs_survive_restart(tmp_path: Path) -> None:
    fake_gcs = FakeGCSClient()
    ws1 = tmp_path / "c1"
    ws2 = tmp_path / "c2"

    app1 = create_app(
        workspace_root=ws1,
        storage_backend="gcs",
        gcs_bucket="atelier-test",
        gcs_client=fake_gcs,
    )
    client1 = TestClient(app1)

    # Upload a custom frame asset
    png_bytes = _make_png_bytes((210, 170, 75))
    r_up = client1.post(
        "/api/projects/parisian-boulevard/upload/frame",
        files={"file": ("slim_gold.png", png_bytes, "image/png")},
    )
    assert r_up.status_code == 200
    uploaded_rel = r_up.json()["path"]
    assert uploaded_rel.startswith("assets/frame_")
    bucket = fake_gcs.bucket("atelier-test")
    assert f"projects/parisian-boulevard/{uploaded_rel}" in bucket.objects

    # Create a cloned project
    r_create = client1.post(
        "/api/projects",
        json={"title": "Alpine Village", "description": "Cloned winter scene", "clone_from": "parisian-boulevard"},
    )
    assert r_create.status_code == 200
    assert r_create.json()["id"] == "alpine-village"
    assert "projects/alpine-village/project.json" in bucket.objects
    assert "projects/alpine-village/assets/bg_empty.png" in bucket.objects

    # Persist a job record directly through the store
    store1: WorkspaceStore = app1.state.store
    job_payload = {
        "id": "job_abc123",
        "project_id": "parisian-boulevard",
        "kind": "render:release_1h",
        "status": "completed",
        "progress": 1.0,
        "message": "Finished 1 Hour export",
        "created_at": "2026-12-23T10:00:00+00:00",
        "updated_at": "2026-12-23T10:12:00+00:00",
        "outputs": {"video": "renders/job_abc123/parisian-boulevard_release_1h.mp4"},
        "error": None,
    }
    store1.save_job(job_payload)
    assert "jobs/job_abc123.json" in bucket.objects

    # Simulated container restart with empty local workspace
    app2 = create_app(
        workspace_root=ws2,
        storage_backend="gcs",
        gcs_bucket="atelier-test",
        gcs_client=fake_gcs,
    )
    client2 = TestClient(app2)

    # Both projects visible
    ids = [p["id"] for p in client2.get("/api/projects").json()]
    assert ids == ["alpine-village", "parisian-boulevard"]

    # Uploaded frame hydrated on cache miss via asset endpoint
    r_asset = client2.get(f"/api/projects/parisian-boulevard/asset?path={uploaded_rel}")
    assert r_asset.status_code == 200
    assert r_asset.content == png_bytes

    # Persisted job visible via both job endpoints
    r_job = client2.get("/api/jobs/job_abc123")
    assert r_job.status_code == 200
    assert r_job.json()["status"] == "completed"
    assert r_job.json()["outputs"]["video"] == "renders/job_abc123/parisian-boulevard_release_1h.mp4"

    r_pjobs = client2.get("/api/projects/parisian-boulevard/jobs")
    assert r_pjobs.status_code == 200
    assert [j["id"] for j in r_pjobs.json()] == ["job_abc123"]


def test_gcs_cache_miss_hydration_and_eviction(tmp_path: Path) -> None:
    fake_gcs = FakeGCSClient()
    ws1 = tmp_path / "seed_ws"
    ws2 = tmp_path / "cold_ws"

    store1 = WorkspaceStore(ws1, storage_backend="gcs", gcs_bucket="atelier-cache", gcs_client=fake_gcs)
    store1.bootstrap_default_project()

    # Put a large render file with keep_local=False and confirm local eviction
    render_src = ws1 / "parisian-boulevard" / "renders" / "job1" / "out.mp4"
    render_src.parent.mkdir(parents=True, exist_ok=True)
    render_src.write_bytes(b"fake-mp4-bytes")
    rel = store1.put_file(
        "parisian-boulevard",
        "renders/job1/out.mp4",
        render_src,
        content_type="video/mp4",
        keep_local=False,
    )
    assert rel == "renders/job1/out.mp4"
    assert not render_src.exists()
    assert "projects/parisian-boulevard/renders/job1/out.mp4" in fake_gcs.bucket("atelier-cache").objects

    # Cold container hydrates background & preview frame on demand from GCS
    app2 = create_app(
        workspace_root=ws2,
        storage_backend="gcs",
        gcs_bucket="atelier-cache",
        gcs_client=fake_gcs,
    )
    assert not (ws2 / "parisian-boulevard" / "assets" / "bg_empty.png").exists()

    client2 = TestClient(app2)
    r_bg = client2.get("/api/projects/parisian-boulevard/bg-web?width=640")
    assert r_bg.status_code == 200
    assert (ws2 / "parisian-boulevard" / "assets" / "bg_empty.png").exists()

    r_prev = client2.get("/api/projects/parisian-boulevard/preview-frame?t=0.2&width=480")
    assert r_prev.status_code == 200
    assert r_prev.headers["content-type"] == "image/png"


def test_gcs_signed_url_redirect_for_renders_and_download_disposition(tmp_path: Path) -> None:
    fake_gcs = FakeGCSClient()
    app = create_app(
        workspace_root=tmp_path / "ws",
        storage_backend="gcs",
        gcs_bucket="atelier-signed",
        gcs_client=fake_gcs,
    )
    store: WorkspaceStore = app.state.store
    store.put_file(
        "parisian-boulevard",
        "renders/job1/out.mp4",
        b"mp4-binary-payload",
        content_type="video/mp4",
        keep_local=False,
    )

    client = TestClient(app)

    # download=1 -> 302 redirect with attachment response_disposition
    r_dl = client.get(
        "/api/projects/parisian-boulevard/asset?path=renders/job1/out.mp4&download=1",
        follow_redirects=False,
    )
    assert r_dl.status_code == 302
    loc = r_dl.headers["location"]
    assert loc.startswith("https://storage.googleapis.com/atelier-signed/projects/parisian-boulevard/renders/job1/out.mp4")
    assert "attachment" in loc
    last_call = fake_gcs.bucket("atelier-signed").signed_url_calls[-1]
    assert last_call["version"] == "v4"
    assert last_call["method"] == "GET"
    assert last_call["response_disposition"] == 'attachment; filename="out.mp4"'

    # download=0 (inline playback) -> 302 redirect without attachment disposition
    r_inline = client.get(
        "/api/projects/parisian-boulevard/asset?path=renders/job1/out.mp4",
        follow_redirects=False,
    )
    assert r_inline.status_code == 302
    last_inline = fake_gcs.bucket("atelier-signed").signed_url_calls[-1]
    assert "response_disposition" not in last_inline

    # Missing render returns 404
    r_missing = client.get(
        "/api/projects/parisian-boulevard/asset?path=renders/job1/missing.mp4",
        follow_redirects=False,
    )
    assert r_missing.status_code == 404


def test_gcs_signed_url_fallback_when_mock_disables_signing(tmp_path: Path) -> None:
    fake_gcs = FakeGCSClient(disable_signed_urls=True)
    app = create_app(
        workspace_root=tmp_path / "ws",
        storage_backend="gcs",
        gcs_bucket="atelier-nosign",
        gcs_client=fake_gcs,
    )
    store: WorkspaceStore = app.state.store
    store.put_file(
        "parisian-boulevard",
        "renders/job2/clip.mp4",
        b"fallback-mp4",
        content_type="video/mp4",
        keep_local=False,
    )

    client = TestClient(app)
    r = client.get(
        "/api/projects/parisian-boulevard/asset?path=renders/job2/clip.mp4&download=1",
        follow_redirects=False,
    )
    assert r.status_code == 200
    assert r.content == b"fallback-mp4"
    assert "attachment" in r.headers.get("content-disposition", "").lower()


def test_path_traversal_and_invalid_ids_rejected(tmp_path: Path) -> None:
    fake_gcs = FakeGCSClient()
    app = create_app(
        workspace_root=tmp_path / "ws",
        storage_backend="gcs",
        gcs_bucket="atelier-sec",
        gcs_client=fake_gcs,
    )
    client = TestClient(app)

    for bad_path in ("../etc/passwd", "../../etc/passwd", "/etc/passwd", "renders/../../secret.txt"):
        r = client.get(f"/api/projects/parisian-boulevard/asset?path={bad_path}", follow_redirects=False)
        assert r.status_code == 400, f"Expected 400 for {bad_path}, got {r.status_code}"

    store: WorkspaceStore = app.state.store
    with pytest.raises(InvalidPathError):
        store.ensure_local_file("parisian-boulevard", "../etc/passwd")
    with pytest.raises(InvalidPathError):
        store.load_job("../bad-job")


def test_local_mode_persists_jobs_and_reports_health(tmp_path: Path) -> None:
    app1 = create_app(workspace_root=tmp_path)
    client1 = TestClient(app1)

    health = client1.get("/api/health").json()
    assert health["storage_backend"] == "local"
    assert health["gcs_bucket"] is None

    store1: WorkspaceStore = app1.state.store
    store1.save_job(
        {
            "id": "local_job_1",
            "project_id": "parisian-boulevard",
            "kind": "render:preview_20s",
            "status": "completed",
            "progress": 1.0,
            "message": "Done",
            "created_at": "2026-12-23T11:00:00+00:00",
            "updated_at": "2026-12-23T11:01:00+00:00",
            "outputs": {},
            "error": None,
        }
    )

    # Restart local app pointing at the same workspace_root
    app2 = create_app(workspace_root=tmp_path)
    client2 = TestClient(app2)

    # _jobs directory must not show up as a project
    proj_ids = [p["id"] for p in client2.get("/api/projects").json()]
    assert "_jobs" not in proj_ids
    assert "parisian-boulevard" in proj_ids

    r_job = client2.get("/api/jobs/local_job_1")
    assert r_job.status_code == 200
    assert r_job.json()["id"] == "local_job_1"


def test_gcs_signed_url_uses_iam_signblob_credentials_when_default_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import google.auth
    import google.cloud.storage as gcs_storage

    fake_gcs = FakeGCSClient()

    class _FakeCreds:
        def __init__(self) -> None:
            self.valid = False
            self.token: str | None = None
            self.service_account_email = "default"
            self.refreshed = False

        def refresh(self, _request: Any) -> None:
            self.refreshed = True
            self.valid = True
            self.token = "ya29.fake-access-token"
            self.service_account_email = "atelier-sa@atelier-living-art.iam.gserviceaccount.com"

    fake_creds = _FakeCreds()
    monkeypatch.setattr(gcs_storage, "Client", lambda: fake_gcs)
    monkeypatch.setattr(google.auth, "default", lambda: (fake_creds, "atelier-living-art"))

    store = WorkspaceStore(tmp_path / "ws", storage_backend="gcs", gcs_bucket="atelier-iam")
    store.put_file(
        "parisian-boulevard",
        "renders/job9/final.mp4",
        b"video-data",
        content_type="video/mp4",
        keep_local=False,
    )

    url = store.generate_signed_url("parisian-boulevard", "renders/job9/final.mp4", download=True)
    assert url is not None
    assert fake_creds.refreshed is True
    call = fake_gcs.bucket("atelier-iam").signed_url_calls[-1]
    assert call["version"] == "v4"
    assert call["service_account_email"] == "atelier-sa@atelier-living-art.iam.gserviceaccount.com"
    assert call["access_token"] == "ya29.fake-access-token"
    assert call["response_disposition"] == 'attachment; filename="final.mp4"'

