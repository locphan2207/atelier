"""
Workspace persistence layer supporting local filesystem and Google Cloud Storage (GCS).

Object layout in GCS (when STORAGE_BACKEND=gcs):
  - projects/<project_id>/project.json
  - projects/<project_id>/<rel_path>   (assets/... and renders/...)
  - jobs/<job_id>.json

In local mode (STORAGE_BACKEND=local, the default), all files live directly under
`workspace_root` and jobs are persisted under `workspace_root/_jobs/<job_id>.json`.
"""

from __future__ import annotations

import json
import mimetypes
import os
import re
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path
from typing import Any

from engine.demo_assets import ensure_default_project
from engine.scene_schema import SceneProject

DEFAULT_STORAGE_BACKEND = "local"
DEFAULT_GCS_BUCKET = "atelier-living-art-workspace"
DEFAULT_PROJECT_ID = "parisian-boulevard"

_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,80}$")


class InvalidPathError(ValueError):
    """Raised when a project ID, job ID, or relative asset path is invalid or escapes its root."""


class ProjectNotFoundError(FileNotFoundError):
    """Raised when a requested project does not exist in storage."""


def validate_identifier(value: str, label: str = "ID") -> str:
    if not value or not _ID_RE.fullmatch(value):
        raise InvalidPathError(f"Invalid {label}")
    return value


def resolve_within(root: Path, rel_path: str) -> Path:
    if not rel_path or "\x00" in rel_path or Path(rel_path).is_absolute():
        raise InvalidPathError("Invalid asset path")
    resolved_root = root.resolve()
    candidate = (resolved_root / rel_path).resolve()
    try:
        candidate.relative_to(resolved_root)
    except ValueError as exc:
        raise InvalidPathError("Invalid asset path") from exc
    return candidate


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


class WorkspaceStore:
    """Unified workspace store backed by local disk or write-through GCS."""

    def __init__(
        self,
        workspace_root: Path,
        storage_backend: str | None = None,
        gcs_bucket: str | None = None,
        gcs_client: Any | None = None,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.workspace_root.mkdir(parents=True, exist_ok=True)
        self._jobs_dir = self.workspace_root / "_jobs"

        backend = (storage_backend or os.environ.get("STORAGE_BACKEND", DEFAULT_STORAGE_BACKEND)).strip().lower()
        if backend not in ("local", "gcs"):
            raise ValueError(f"Unsupported STORAGE_BACKEND: {backend!r} (expected 'local' or 'gcs')")
        self.backend_name = backend
        self.is_gcs = backend == "gcs"
        self._custom_client = gcs_client is not None

        if self.is_gcs:
            self.gcs_bucket: str | None = (
                gcs_bucket or os.environ.get("GCS_BUCKET", DEFAULT_GCS_BUCKET)
            ).strip()
            if not self.gcs_bucket:
                raise ValueError("GCS_BUCKET must be set when STORAGE_BACKEND=gcs")
            if gcs_client is not None:
                self._client = gcs_client
            else:
                from google.cloud import storage as gcs_storage

                self._client = gcs_storage.Client()
            self._bucket = self._client.bucket(self.gcs_bucket)
        else:
            self.gcs_bucket = None
            self._client = None
            self._bucket = None

    # ------------------------------------------------------------------
    # Key / path helpers
    # ------------------------------------------------------------------

    def project_dir(self, project_id: str) -> Path:
        validate_identifier(project_id, "project ID")
        return self.workspace_root / project_id

    def _project_json_blob_name(self, project_id: str) -> str:
        return f"projects/{project_id}/project.json"

    def _project_file_blob_name(self, project_id: str, norm_rel: str) -> str:
        return f"projects/{project_id}/{norm_rel}"

    def _job_blob_name(self, job_id: str) -> str:
        return f"jobs/{job_id}.json"

    def _normalize_rel_path(self, project_id: str, rel_path: str) -> tuple[Path, str]:
        pdir = self.project_dir(project_id)
        local_path = resolve_within(pdir, rel_path)
        norm_rel = local_path.relative_to(pdir.resolve()).as_posix()
        return local_path, norm_rel

    # ------------------------------------------------------------------
    # Bootstrapping
    # ------------------------------------------------------------------

    def bootstrap_default_project(self) -> SceneProject:
        """
        Ensure the default demo project (`parisian-boulevard`) exists.

        In GCS mode, inspects `projects/*/project.json` first and only seeds & uploads
        when `projects/parisian-boulevard/project.json` does not already exist in GCS,
        so saved edits survive container restarts.
        """
        if not self.is_gcs:
            return ensure_default_project(self.workspace_root)

        existing_ids = set(self.list_project_ids())
        if DEFAULT_PROJECT_ID in existing_ids:
            proj, _ = self.load_project(DEFAULT_PROJECT_ID)
            return proj

        proj = ensure_default_project(self.workspace_root)
        pdir = self.project_dir(proj.id)
        assets_dir = pdir / "assets"
        if assets_dir.exists():
            for fpath in sorted(assets_dir.rglob("*")):
                if fpath.is_file():
                    rel = fpath.relative_to(pdir).as_posix()
                    self.put_file(proj.id, rel, fpath, keep_local=True)
        # Upload project.json last so partial seeds are not visible as complete projects
        self.save_project(proj)
        return proj

    # ------------------------------------------------------------------
    # Project CRUD
    # ------------------------------------------------------------------

    def list_project_ids(self) -> list[str]:
        if self.is_gcs:
            ids: set[str] = set()
            for blob in self._bucket.list_blobs(prefix="projects/"):
                parts = blob.name.split("/")
                if len(parts) == 3 and parts[0] == "projects" and parts[2] == "project.json":
                    if _ID_RE.fullmatch(parts[1]):
                        ids.add(parts[1])
            return sorted(ids)

        ids = []
        for entry in self.workspace_root.iterdir():
            if entry.is_dir() and not entry.name.startswith("_") and (entry / "project.json").exists():
                ids.append(entry.name)
        return sorted(ids)

    def project_exists(self, project_id: str) -> bool:
        validate_identifier(project_id, "project ID")
        if self.is_gcs:
            return bool(self._bucket.blob(self._project_json_blob_name(project_id)).exists())
        return (self.workspace_root / project_id / "project.json").exists()

    def load_project(self, project_id: str) -> tuple[SceneProject, Path]:
        pdir = self.project_dir(project_id)
        pfile = pdir / "project.json"
        if self.is_gcs:
            blob = self._bucket.blob(self._project_json_blob_name(project_id))
            if not blob.exists():
                raise ProjectNotFoundError(f"Project '{project_id}' not found")
            raw = blob.download_as_text(encoding="utf-8")
            proj = SceneProject.model_validate_json(raw)
            _atomic_write_bytes(pfile, raw.encode("utf-8"))
            return proj, pdir

        if not pfile.exists():
            raise ProjectNotFoundError(f"Project '{project_id}' not found")
        proj = SceneProject.model_validate_json(pfile.read_text(encoding="utf-8"))
        return proj, pdir

    def save_project(self, project: SceneProject) -> Path:
        pdir = self.project_dir(project.id)
        payload = (project.model_dump_json(indent=2) + "\n").encode("utf-8")
        _atomic_write_bytes(pdir / "project.json", payload)
        if self.is_gcs:
            blob = self._bucket.blob(self._project_json_blob_name(project.id))
            blob.upload_from_string(payload, content_type="application/json")
        return pdir

    # ------------------------------------------------------------------
    # Files & Assets
    # ------------------------------------------------------------------

    def ensure_local_file(self, project_id: str, rel_path: str) -> Path:
        local_path, norm_rel = self._normalize_rel_path(project_id, rel_path)
        if local_path.exists() and local_path.is_file():
            return local_path

        if self.is_gcs:
            blob = self._bucket.blob(self._project_file_blob_name(project_id, norm_rel))
            if blob.exists():
                local_path.parent.mkdir(parents=True, exist_ok=True)
                fd, tmp_name = tempfile.mkstemp(
                    prefix=f".{local_path.name}.", suffix=".tmp", dir=str(local_path.parent)
                )
                os.close(fd)
                try:
                    blob.download_to_filename(tmp_name)
                    os.replace(tmp_name, local_path)
                except Exception:
                    try:
                        os.unlink(tmp_name)
                    except OSError:
                        pass
                    raise
                return local_path

        raise FileNotFoundError(f"Asset not found: {norm_rel}")

    def ensure_project_assets_local(self, project: SceneProject) -> Path:
        """Hydrate all assets referenced by `project` into the local workspace cache."""
        pdir = self.project_dir(project.id)
        rel_paths: list[str] = []
        if project.background_path:
            rel_paths.append(project.background_path)
        for lane in project.lanes:
            for sprite in lane.sprites:
                if sprite.path:
                    rel_paths.append(sprite.path)
        if project.frame.path:
            rel_paths.append(project.frame.path)
        for track in project.audio.tracks:
            if track:
                rel_paths.append(track)
        if project.audio.ambient_sfx:
            rel_paths.append(project.audio.ambient_sfx)

        seen: set[str] = set()
        for rel in rel_paths:
            if rel in seen:
                continue
            seen.add(rel)
            try:
                self.ensure_local_file(project.id, rel)
            except FileNotFoundError:
                # Optional or disabled assets (e.g. removed track or disabled lane sprite)
                # are skipped here; required assets surface in the caller/renderer.
                continue
        return pdir

    def put_file(
        self,
        project_id: str,
        rel_path: str,
        local_path_or_bytes: Path | bytes,
        content_type: str | None = None,
        keep_local: bool = True,
    ) -> str:
        local_dest, norm_rel = self._normalize_rel_path(project_id, rel_path)
        guessed_ct = content_type or mimetypes.guess_type(local_dest.name)[0] or "application/octet-stream"

        if isinstance(local_path_or_bytes, (bytes, bytearray)):
            data = bytes(local_path_or_bytes)
            if keep_local or not self.is_gcs:
                _atomic_write_bytes(local_dest, data)
            if self.is_gcs:
                blob = self._bucket.blob(self._project_file_blob_name(project_id, norm_rel))
                blob.upload_from_string(data, content_type=guessed_ct)
                if not keep_local and local_dest.exists():
                    try:
                        local_dest.unlink()
                    except OSError:
                        pass
            return norm_rel

        src_path = Path(local_path_or_bytes).resolve()
        if self.is_gcs:
            blob = self._bucket.blob(self._project_file_blob_name(project_id, norm_rel))
            blob.upload_from_filename(str(src_path), content_type=guessed_ct)
            if keep_local:
                if src_path != local_dest:
                    local_dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src_path, local_dest)
            else:
                if local_dest.exists():
                    try:
                        local_dest.unlink()
                    except OSError:
                        pass
        else:
            if src_path != local_dest:
                local_dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_path, local_dest)
        return norm_rel

    def clone_project_assets(self, src_project_id: str, dst_project_id: str) -> None:
        """Copy all `assets/*` from `src_project_id` to `dst_project_id`."""
        validate_identifier(src_project_id, "project ID")
        validate_identifier(dst_project_id, "project ID")
        if self.is_gcs:
            prefix = f"projects/{src_project_id}/assets/"
            for blob in self._bucket.list_blobs(prefix=prefix):
                rel = blob.name[len(f"projects/{src_project_id}/") :]
                if not rel or rel.endswith("/"):
                    continue
                data = blob.download_as_bytes()
                self.put_file(
                    dst_project_id,
                    rel,
                    data,
                    content_type=getattr(blob, "content_type", None),
                    keep_local=True,
                )
            return

        src_assets = self.project_dir(src_project_id) / "assets"
        dst_assets = self.project_dir(dst_project_id) / "assets"
        if src_assets.exists():
            shutil.copytree(src_assets, dst_assets, dirs_exist_ok=True)
        else:
            dst_assets.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # V4 Signed URLs (GCS mode)
    # ------------------------------------------------------------------

    def generate_signed_url(
        self,
        project_id: str,
        rel_path: str,
        download: bool = False,
        expiration_seconds: int = 3600,
    ) -> str | None:
        if not self.is_gcs:
            return None

        _, norm_rel = self._normalize_rel_path(project_id, rel_path)
        blob = self._bucket.blob(self._project_file_blob_name(project_id, norm_rel))
        if not blob.exists():
            raise FileNotFoundError(f"Asset not found: {norm_rel}")

        kwargs: dict[str, Any] = {
            "version": "v4",
            "expiration": timedelta(seconds=expiration_seconds),
            "method": "GET",
        }
        if download:
            safe_name = Path(norm_rel).name.replace('"', "")
            kwargs["response_disposition"] = f'attachment; filename="{safe_name}"'

        if not self._custom_client:
            import google.auth
            import google.auth.transport.requests

            credentials, _ = google.auth.default()
            if (
                not credentials.valid
                or not credentials.token
                or getattr(credentials, "service_account_email", None) == "default"
            ):
                credentials.refresh(google.auth.transport.requests.Request())
            sa_email = getattr(credentials, "service_account_email", None)
            if sa_email and credentials.token:
                kwargs["service_account_email"] = sa_email
                kwargs["access_token"] = credentials.token

        try:
            url = blob.generate_signed_url(**kwargs)
        except (AttributeError, NotImplementedError):
            return None
        return str(url) if url else None

    # ------------------------------------------------------------------
    # Persistent Jobs
    # ------------------------------------------------------------------

    def save_job(self, job_dict: dict[str, Any]) -> None:
        job_id = validate_identifier(str(job_dict["id"]), "job ID")
        payload = (json.dumps(job_dict, indent=2) + "\n").encode("utf-8")
        _atomic_write_bytes(self._jobs_dir / f"{job_id}.json", payload)
        if self.is_gcs:
            blob = self._bucket.blob(self._job_blob_name(job_id))
            blob.upload_from_string(payload, content_type="application/json")

    def load_job(self, job_id: str) -> dict[str, Any] | None:
        validate_identifier(job_id, "job ID")
        if self.is_gcs:
            blob = self._bucket.blob(self._job_blob_name(job_id))
            if not blob.exists():
                return None
            raw = blob.download_as_text(encoding="utf-8")
            _atomic_write_bytes(self._jobs_dir / f"{job_id}.json", raw.encode("utf-8"))
            return json.loads(raw)

        jfile = self._jobs_dir / f"{job_id}.json"
        if not jfile.exists():
            return None
        return json.loads(jfile.read_text(encoding="utf-8"))

    def list_jobs(self, project_id: str | None = None) -> list[dict[str, Any]]:
        if project_id is not None:
            validate_identifier(project_id, "project ID")

        records: list[dict[str, Any]] = []
        if self.is_gcs:
            for blob in self._bucket.list_blobs(prefix="jobs/"):
                if not blob.name.endswith(".json"):
                    continue
                try:
                    data = json.loads(blob.download_as_text(encoding="utf-8"))
                except (ValueError, OSError):
                    continue
                if project_id is None or data.get("project_id") == project_id:
                    records.append(data)
        else:
            if self._jobs_dir.exists():
                for jfile in self._jobs_dir.glob("*.json"):
                    try:
                        data = json.loads(jfile.read_text(encoding="utf-8"))
                    except (ValueError, OSError):
                        continue
                    if project_id is None or data.get("project_id") == project_id:
                        records.append(data)

        records.sort(key=lambda rec: str(rec.get("created_at", "")), reverse=True)
        return records
