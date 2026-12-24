"""
Atelier Web Studio — FastAPI Backend.
Serves project CRUD, cached live preview frames, asset uploads, async 2.5D rendering
(20s loop, 10m, 1h default, 3h, 9:16 YouTube Short), Vertex AI generation hooks,
and the compiled React Studio UI from web/dist.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import shutil
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Literal

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field

from engine.chroma import extract_chroma_rgba, prepare_slim_frame
from engine.perspective_renderer import SceneRenderer
from engine.scene_schema import (
    AudioConfig,
    FrameConfig,
    LightsConfig,
    PerspectiveLane,
    Point2D,
    SceneProject,
    SnowConfig,
    SpriteSpec,
)
from engine.vertex_client import (
    DEFAULT_PROJECT_ID,
    SPRITE_PRESETS,
    generate_chroma_sprite,
    generate_empty_boulevard,
    generate_jazz_track,
)
from server.render_worker import (
    CLOUD_RUN_MODES,
    DEFAULT_CLOUD_RUN_JOB_NAME,
    DEFAULT_CLOUD_RUN_REGION,
    DEFAULT_RENDER_EXECUTOR,
    build_youtube_seo as _build_youtube_seo,
    dispatch_cloud_run_job,
    execute_render_job,
)
from server.storage import (
    InvalidPathError,
    ProjectNotFoundError,
    WorkspaceStore,
    resolve_within,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WORKSPACE = Path(os.environ.get("ATELIER_WORKSPACE", str(REPO_ROOT / "workspace")))
WEB_DIST_DIR = REPO_ROOT / "web" / "dist"


class CreateProjectRequest(BaseModel):
    id: str | None = None
    title: str = Field(min_length=1, max_length=120)
    description: str = ""
    clone_from: str | None = "parisian-boulevard"


class RenderRequest(BaseModel):
    mode: Literal["preview_20s", "release_10m", "release_1h", "release_3h", "short_9x16"] = "preview_20s"
    resolution: Literal["1080p", "4k"] | None = None
    include_thumbnail: bool = True
    include_seo: bool = True


class GenerateBackgroundRequest(BaseModel):
    prompt: str = Field(min_length=4, max_length=4000)
    reference_image_b64: str | None = None
    empty_foreground: bool = True


class GenerateSpriteRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=4000)
    kind: Literal["tram", "car", "walker"] = "car"
    subtype: str | None = None
    lane_id: str | None = None
    label: str | None = None
    reference_image_b64: str | None = None
    match_project_background: bool = True


class GenerateMusicRequest(BaseModel):
    prompt: str = Field(
        default="Cozy 1950s vintage Parisian Christmas jazz, warm upright bass, brushed snare drums, soft grand piano and muted trumpet, nostalgic winter evening ambiance, instrumental",
        min_length=4,
        max_length=2000,
    )
    track_name: str | None = None


def _write_reference_image(raw_b64: str | None, dest_dir: Path, prefix: str) -> Path | None:
    """Decode an optional base64 or data-URL reference image to a temporary file."""
    if not raw_b64 or not raw_b64.strip():
        return None
    text = raw_b64.strip()
    ext = ".png"
    if text.startswith("data:") and "," in text:
        header, text = text.split(",", 1)
        if "jpeg" in header or "jpg" in header:
            ext = ".jpg"
        elif "webp" in header:
            ext = ".webp"
    try:
        raw_bytes = base64.b64decode(text, validate=True)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail="Invalid reference image encoding") from exc
    if len(raw_bytes) > 15 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Reference image exceeds 15 MB limit")
    dest_dir.mkdir(parents=True, exist_ok=True)
    ref_path = dest_dir / f"_{prefix}_{uuid.uuid4().hex[:8]}{ext}"
    ref_path.write_bytes(raw_bytes)
    return ref_path


class JobRecord(BaseModel):
    id: str
    project_id: str
    kind: str
    status: Literal["queued", "running", "completed", "failed"] = "queued"
    progress: float = 0.0
    message: str = "Queued"
    created_at: str
    updated_at: str
    outputs: dict[str, str] = Field(default_factory=dict)
    error: str | None = None
    executor: Literal["local", "cloud_run_job"] | None = None
    params: dict[str, Any] = Field(default_factory=dict)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or f"scene-{uuid.uuid4().hex[:6]}"


def _safe_filename(name: str, fallback_ext: str = ".png") -> str:
    base = Path(name).name
    stem = re.sub(r"[^a-zA-Z0-9._-]+", "_", Path(base).stem).strip("._") or "asset"
    ext = Path(base).suffix.lower() or fallback_ext
    return f"{stem}{ext}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _resolve_within(root: Path, rel_path: str) -> Path:
    try:
        return resolve_within(root, rel_path)
    except InvalidPathError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def create_app(
    workspace_root: Path | None = None,
    storage_backend: str | None = None,
    gcs_bucket: str | None = None,
    gcs_client: Any | None = None,
    render_executor: str | None = None,
    cloud_run_job_name: str | None = None,
    cloud_run_region: str | None = None,
    render_dispatcher: Callable[[str], Any] | None = None,
) -> FastAPI:
    ws_root = (workspace_root or DEFAULT_WORKSPACE).resolve()
    store = WorkspaceStore(
        ws_root,
        storage_backend=storage_backend,
        gcs_bucket=gcs_bucket,
        gcs_client=gcs_client,
    )
    store.bootstrap_default_project()

    executor_mode = (
        render_executor or os.environ.get("RENDER_EXECUTOR", DEFAULT_RENDER_EXECUTOR)
    ).strip().lower()
    if executor_mode not in ("local", "cloud_run_job"):
        raise ValueError(
            f"Unsupported RENDER_EXECUTOR: {executor_mode!r} (expected 'local' or 'cloud_run_job')"
        )
    cr_job_name = (
        cloud_run_job_name or os.environ.get("CLOUD_RUN_JOB_NAME", DEFAULT_CLOUD_RUN_JOB_NAME)
    ).strip()
    cr_region = (
        cloud_run_region or os.environ.get("CLOUD_RUN_REGION", DEFAULT_CLOUD_RUN_REGION)
    ).strip()
    dispatcher = render_dispatcher or (
        lambda job_id: dispatch_cloud_run_job(
            job_id,
            gcp_project=os.environ.get("GCP_PROJECT_ID", DEFAULT_PROJECT_ID),
            region=cr_region,
            job_name=cr_job_name,
        )
    )

    app = FastAPI(title="Atelier Web Studio", version="0.1.0")
    app.state.store = store
    app.state.render_executor = executor_mode
    app.state.cloud_run_job = cr_job_name if executor_mode == "cloud_run_job" else None
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    renderer_cache_lock = threading.Lock()
    renderer_cache: dict[tuple[str, str, int, int], tuple[float, SceneRenderer]] = {}
    jobs_lock = threading.Lock()

    def _project_dir(project_id: str) -> Path:
        try:
            exists = store.project_exists(project_id)
        except InvalidPathError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not exists:
            raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")
        return store.project_dir(project_id)

    def _load_project(project_id: str) -> tuple[SceneProject, Path]:
        try:
            return store.load_project(project_id)
        except InvalidPathError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except ProjectNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    def _save_project(project: SceneProject) -> None:
        try:
            store.save_project(project)
        except InvalidPathError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        # Evict cached renderers for this project
        with renderer_cache_lock:
            stale = [k for k in renderer_cache if k[0] == project.id]
            for k in stale:
                renderer_cache.pop(k, None)

    def _ensure_local_file(project_id: str, rel_path: str, not_found_detail: str = "Asset not found") -> Path:
        try:
            return store.ensure_local_file(project_id, rel_path)
        except InvalidPathError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=not_found_detail) from exc

    def _get_renderer(project: SceneProject, pdir: Path, out_w: int, out_h: int) -> SceneRenderer:
        sig = hashlib.sha256(project.model_dump_json().encode("utf-8")).hexdigest()[:16]
        key = (project.id, sig, out_w, out_h)
        with renderer_cache_lock:
            hit = renderer_cache.get(key)
            if hit is not None:
                renderer_cache[key] = (time.monotonic(), hit[1])
                return hit[1]
        store.ensure_project_assets_local(project)
        renderer = SceneRenderer(project, pdir, out_w=out_w, out_h=out_h)
        with renderer_cache_lock:
            # Keep at most 4 cached preview renderers in RAM
            if len(renderer_cache) >= 4:
                oldest_key = min(renderer_cache.items(), key=lambda item: item[1][0])[0]
                renderer_cache.pop(oldest_key, None)
            renderer_cache[key] = (time.monotonic(), renderer)
        return renderer

    def _update_job(job_id: str, **updates: Any) -> None:
        with jobs_lock:
            raw = store.load_job(job_id)
            if not raw:
                return
            rec = JobRecord(**raw)
            data = rec.model_dump()
            data.update(updates)
            data["updated_at"] = _now_iso()
            updated = JobRecord(**data)
            store.save_job(updated.model_dump())

    def _create_job(
        project_id: str,
        kind: str,
        message: str = "Queued",
        executor: Literal["local", "cloud_run_job"] | None = None,
        params: dict[str, Any] | None = None,
    ) -> JobRecord:
        now = _now_iso()
        rec = JobRecord(
            id=uuid.uuid4().hex[:12],
            project_id=project_id,
            kind=kind,
            status="queued",
            progress=0.0,
            message=message,
            created_at=now,
            updated_at=now,
            executor=executor,
            params=params or {},
        )
        with jobs_lock:
            store.save_job(rec.model_dump())
        return rec

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        project_ids = store.list_project_ids()
        return {
            "status": "ok",
            "ffmpeg": shutil.which("ffmpeg") is not None,
            "ffprobe": shutil.which("ffprobe") is not None,
            "gcp_project": DEFAULT_PROJECT_ID,
            "workspace": str(ws_root),
            "storage_backend": store.backend_name,
            "gcs_bucket": store.gcs_bucket,
            "render_executor": executor_mode,
            "cloud_run_job": cr_job_name if executor_mode == "cloud_run_job" else None,
            "projects_count": len(project_ids),
        }

    @app.get("/api/sprite-presets")
    def list_sprite_presets() -> list[dict[str, str]]:
        return SPRITE_PRESETS

    @app.get("/api/projects")
    def list_projects() -> list[dict[str, Any]]:
        results = []
        for proj_id in store.list_project_ids():
            try:
                proj, _ = store.load_project(proj_id)
            except ProjectNotFoundError:
                continue
            results.append(
                {
                    "id": proj.id,
                    "title": proj.title,
                    "description": proj.description,
                    "resolution": proj.resolution,
                    "fps": proj.fps,
                    "loop_duration_sec": proj.loop_duration_sec,
                    "frame_enabled": proj.frame.enabled,
                    "lanes_count": len(proj.lanes),
                    "tracks_count": len(proj.audio.tracks),
                }
            )
        return results

    @app.post("/api/projects")
    def create_project(req: CreateProjectRequest) -> SceneProject:
        proj_id = _slugify(req.id or req.title)
        if store.project_exists(proj_id):
            raise HTTPException(status_code=409, detail=f"Project '{proj_id}' already exists")

        if req.clone_from and store.project_exists(req.clone_from):
            base, _ = _load_project(req.clone_from)
            store.clone_project_assets(req.clone_from, proj_id)
            project = base.model_copy(update={"id": proj_id, "title": req.title, "description": req.description})
        else:
            # Fall back to default project's background so the new project is immediately renderable
            default_proj = store.bootstrap_default_project()
            default_bg = store.ensure_local_file(default_proj.id, default_proj.background_path)
            store.put_file(proj_id, "assets/bg_empty.png", default_bg, content_type="image/png", keep_local=True)
            project = SceneProject(
                id=proj_id,
                title=req.title,
                description=req.description,
                background_path="assets/bg_empty.png",
                lanes=[],
                lights=LightsConfig(),
                chimneys=[],
                snow=SnowConfig(),
                frame=FrameConfig(enabled=False),
                audio=AudioConfig(),
            )
        _save_project(project)
        return project

    @app.get("/api/projects/{project_id}")
    def get_project(project_id: str) -> SceneProject:
        proj, _ = _load_project(project_id)
        return proj

    @app.put("/api/projects/{project_id}")
    @app.post("/api/projects/{project_id}/save")
    def update_project(project_id: str, payload: SceneProject) -> SceneProject:
        _project_dir(project_id)
        if payload.id != project_id:
            payload = payload.model_copy(update={"id": project_id})
        _save_project(payload)
        return payload

    media_cache_lock = threading.Lock()
    media_cache: dict[tuple[Any, ...], bytes] = {}

    def _cache_get_or_build(key: tuple[Any, ...], builder: Any) -> bytes:
        with media_cache_lock:
            hit = media_cache.get(key)
            if hit is not None:
                return hit
        data = builder()
        with media_cache_lock:
            if len(media_cache) > 64:
                media_cache.clear()
            media_cache[key] = data
        return data

    @app.get("/api/projects/{project_id}/asset", response_model=None)
    def get_asset(
        project_id: str,
        path: str = Query(..., min_length=1),
        download: bool = Query(default=False),
    ) -> Response:
        pdir = _project_dir(project_id)
        target = _resolve_within(pdir, path)
        norm_rel = target.relative_to(pdir.resolve()).as_posix()

        if store.is_gcs and norm_rel.startswith("renders/"):
            try:
                signed_url = store.generate_signed_url(project_id, norm_rel, download=download)
            except InvalidPathError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            except FileNotFoundError as exc:
                raise HTTPException(status_code=404, detail="Asset not found") from exc
            if signed_url:
                return RedirectResponse(url=signed_url, status_code=302)

        local_file = _ensure_local_file(project_id, norm_rel, not_found_detail="Asset not found")
        if download:
            return FileResponse(local_file, filename=local_file.name)
        return FileResponse(local_file)

    @app.get("/api/projects/{project_id}/bg-web")
    def get_bg_web(
        project_id: str,
        path: str | None = Query(default=None),
        width: int = Query(default=1280, ge=480, le=1920),
    ) -> Response:
        proj, _ = _load_project(project_id)
        rel = path or proj.background_path
        target = _ensure_local_file(project_id, rel, not_found_detail="Background not found")
        mtime = target.stat().st_mtime_ns
        out_w = width - (width % 2)
        out_h = int(round(out_w * 9 / 16))
        out_h -= out_h % 2

        def _build() -> bytes:
            im = Image.open(target).convert("RGB").resize((out_w, out_h), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=88, optimize=True)
            return buf.getvalue()

        payload = _cache_get_or_build(("bg", str(target), mtime, out_w, out_h), _build)
        return Response(
            content=payload,
            media_type="image/jpeg",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    @app.get("/api/projects/{project_id}/sprite-rgba")
    def get_sprite_rgba(
        project_id: str,
        path: str = Query(..., min_length=1),
        flip_x: bool = Query(default=False),
        despill: bool = Query(default=False),
        thresh: float = Query(default=55.0),
        max_h: int = Query(default=420, ge=64, le=1080),
    ) -> Response:
        _project_dir(project_id)
        target = _ensure_local_file(project_id, path, not_found_detail="Sprite not found")
        mtime = target.stat().st_mtime_ns

        def _build() -> bytes:
            rgba = extract_chroma_rgba(
                target, flip_x=flip_x, despill_windshield=despill, green_thresh=thresh
            )
            w, h = rgba.size
            if h > max_h:
                nw = max(4, int(round(w * (max_h / h))))
                rgba = rgba.resize((nw, max_h), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            rgba.save(buf, format="PNG", compress_level=4)
            return buf.getvalue()

        payload = _cache_get_or_build(
            ("sprite", str(target), mtime, flip_x, despill, round(thresh, 1), max_h), _build
        )
        return Response(
            content=payload,
            media_type="image/png",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    @app.get("/api/projects/{project_id}/frame-rgba")
    def get_frame_rgba(
        project_id: str,
        path: str | None = Query(default=None),
        width: int = Query(default=1280, ge=480, le=1920),
        shadow: float = Query(default=0.55, ge=0.0, le=1.0),
    ) -> Response:
        proj, _ = _load_project(project_id)
        rel = path or proj.frame.path
        if not rel:
            raise HTTPException(status_code=404, detail="No frame asset configured")
        target = _ensure_local_file(project_id, rel, not_found_detail="Frame asset not found")
        mtime = target.stat().st_mtime_ns
        out_w = width - (width % 2)
        out_h = int(round(out_w * 9 / 16))
        out_h -= out_h % 2

        def _build() -> bytes:
            frgb, fa, fsh = prepare_slim_frame(target, out_w, out_h)
            # Combine opaque gilded border + translucent dark inner drop shadow into one RGBA overlay
            sh_alpha = np.clip(fsh * shadow, 0.0, 0.85) * (1.0 - fa)
            total_alpha = np.clip(fa + sh_alpha, 0.0, 1.0)
            out_rgb = np.zeros_like(frgb)
            mask = total_alpha > 1e-4
            out_rgb[mask] = (frgb[mask] * fa[mask, None]) / total_alpha[mask, None]
            rgba = np.zeros((out_h, out_w, 4), dtype=np.uint8)
            rgba[..., :3] = np.clip(out_rgb, 0, 255).astype(np.uint8)
            rgba[..., 3] = np.clip(total_alpha * 255.0, 0, 255).astype(np.uint8)
            buf = io.BytesIO()
            Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG", compress_level=4)
            return buf.getvalue()

        payload = _cache_get_or_build(("frame", str(target), mtime, out_w, out_h, round(shadow, 2)), _build)
        return Response(
            content=payload,
            media_type="image/png",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    @app.post("/api/projects/{project_id}/upload/{kind}")
    async def upload_asset(
        project_id: str,
        kind: Literal["background", "sprite", "frame", "audio", "sfx"],
        file: UploadFile = File(...),
        lane_id: str | None = Form(default=None),
        label: str | None = Form(default=None),
    ) -> dict[str, Any]:
        proj, _ = _load_project(project_id)
        default_ext = ".wav" if kind in ("audio", "sfx") else ".png"
        fname = _safe_filename(file.filename or f"{kind}{default_ext}", fallback_ext=default_ext)
        content = await file.read()
        rel_path = store.put_file(
            project_id,
            f"assets/{kind}_{int(time.time())}_{fname}",
            content,
            content_type=file.content_type,
            keep_local=True,
        )

        if kind == "background":
            proj.background_path = rel_path
        elif kind == "frame":
            proj.frame.path = rel_path
            proj.frame.enabled = True
        elif kind == "audio":
            proj.audio.tracks.append(rel_path)
        elif kind == "sfx":
            proj.audio.ambient_sfx = rel_path
        elif kind == "sprite":
            target_lane = None
            if lane_id:
                target_lane = next((l for l in proj.lanes if l.id == lane_id), None)
            if target_lane is None and proj.lanes:
                target_lane = proj.lanes[0]
            if target_lane is None:
                target_lane = PerspectiveLane(
                    id="lane_1",
                    label="Custom Lane",
                    kind="car",
                    vp=Point2D(x=0.22, y=0.25),
                    bottom=Point2D(x=0.5, y=1.0),
                )
                proj.lanes.append(target_lane)
            sprite_id = _slugify(label or Path(fname).stem) + f"_{uuid.uuid4().hex[:4]}"
            target_lane.sprites.append(
                SpriteSpec(
                    id=sprite_id,
                    label=label or Path(fname).stem.replace("_", " ").title(),
                    path=rel_path,
                    despill_windshield=(target_lane.kind == "car"),
                    has_headlights=(target_lane.kind != "walker"),
                )
            )
            target_lane.enabled = True

        _save_project(proj)
        return {"path": rel_path, "project": proj.model_dump()}

    @app.get("/api/projects/{project_id}/preview-frame")
    def preview_frame(
        project_id: str,
        t: float = Query(default=0.15, ge=0.0, le=1.0),
        width: int = Query(default=960, ge=320, le=1920),
    ) -> Response:
        proj, pdir = _load_project(project_id)
        out_w = width - (width % 2)
        out_h = int(round(out_w * 9 / 16))
        out_h -= out_h % 2
        renderer = _get_renderer(proj, pdir, out_w=out_w, out_h=out_h)
        arr = renderer.render_frame(t)
        buf = io.BytesIO()
        Image.fromarray(arr, mode="RGB").save(buf, format="PNG", compress_level=3)
        return Response(
            content=buf.getvalue(),
            media_type="image/png",
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/projects/{project_id}/jobs")
    def list_project_jobs(project_id: str) -> list[JobRecord]:
        _project_dir(project_id)
        return [JobRecord(**rec) for rec in store.list_jobs(project_id=project_id)]

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> JobRecord:
        try:
            raw = store.load_job(job_id)
        except InvalidPathError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not raw:
            raise HTTPException(status_code=404, detail="Job not found")
        return JobRecord(**raw)

    @app.post("/api/projects/{project_id}/render")
    def start_render(project_id: str, req: RenderRequest) -> JobRecord:
        _load_project(project_id)
        use_cloud_worker = (executor_mode == "cloud_run_job") and (req.mode in CLOUD_RUN_MODES)
        job_executor: Literal["local", "cloud_run_job"] = (
            "cloud_run_job" if use_cloud_worker else "local"
        )
        params = {
            "mode": req.mode,
            "resolution": req.resolution,
            "include_thumbnail": req.include_thumbnail,
            "include_seo": req.include_seo,
        }
        initial_msg = (
            "Dispatching to Cloud Run render worker..."
            if use_cloud_worker
            else "Starting 2.5D loop render"
        )
        job = _create_job(
            project_id,
            kind=f"render:{req.mode}",
            message=initial_msg,
            executor=job_executor,
            params=params,
        )

        if use_cloud_worker:
            try:
                dispatcher(job.id)
            except Exception as exc:  # noqa: BLE001
                _update_job(
                    job.id,
                    status="failed",
                    error=str(exc),
                    message=f"Cloud Run render dispatch failed: {exc}",
                )
                raise HTTPException(
                    status_code=502,
                    detail=f"Cloud Run render dispatch failed: {exc}",
                ) from exc
            _update_job(job.id, message="Queued on Cloud Run render worker...")
            refreshed = store.load_job(job.id)
            return JobRecord(**refreshed) if refreshed else job

        def _worker() -> None:
            try:
                execute_render_job(store, job.id)
            except Exception:  # noqa: BLE001
                # execute_render_job already persisted status="failed" and error
                pass

        threading.Thread(target=_worker, daemon=True).start()
        return job

    @app.post("/api/projects/{project_id}/generate/background")
    def api_generate_background(project_id: str, req: GenerateBackgroundRequest) -> JobRecord:
        _, pdir = _load_project(project_id)
        ref_path = _write_reference_image(req.reference_image_b64, pdir / "assets", "ref_bg")
        job = _create_job(project_id, kind="generate:background", message="Generating painting via Vertex AI...")

        def _worker() -> None:
            try:
                _update_job(job.id, status="running", progress=0.25, message="Calling Vertex AI image endpoint...")
                out_file = pdir / "assets" / f"bg_gen_{int(time.time())}.png"
                out_file.parent.mkdir(parents=True, exist_ok=True)
                generate_empty_boulevard(
                    req.prompt,
                    out_file,
                    reference_image_path=ref_path,
                    empty_foreground=req.empty_foreground,
                )
                rel = store.put_file(
                    project_id,
                    out_file.relative_to(pdir).as_posix(),
                    out_file,
                    content_type="image/png",
                    keep_local=True,
                )
                fresh_proj, _ = _load_project(project_id)
                fresh_proj.background_path = rel
                _save_project(fresh_proj)
                _update_job(
                    job.id,
                    status="completed",
                    progress=1.0,
                    message="Generated new background painting",
                    outputs={"background": rel},
                )
            except Exception as exc:  # noqa: BLE001
                _update_job(job.id, status="failed", error=str(exc), message=f"Generation failed: {exc}")
            finally:
                if ref_path is not None and ref_path.exists():
                    ref_path.unlink(missing_ok=True)

        threading.Thread(target=_worker, daemon=True).start()
        return job

    @app.post("/api/projects/{project_id}/generate/sprite")
    def api_generate_sprite(project_id: str, req: GenerateSpriteRequest) -> JobRecord:
        _, pdir = _load_project(project_id)
        ref_path = _write_reference_image(req.reference_image_b64, pdir / "assets", "ref_sprite")
        job = _create_job(project_id, kind=f"generate:sprite:{req.kind}", message=f"Generating {req.kind} cutout via Vertex AI...")

        def _worker() -> None:
            try:
                _update_job(job.id, status="running", progress=0.25, message="Calling Vertex AI image endpoint...")
                fresh_proj, proj_dir = _load_project(project_id)
                slug = _slugify(req.label or req.prompt[:30])
                out_file = proj_dir / "assets" / f"sprite_{req.kind}_{slug}_{int(time.time())}.png"
                out_file.parent.mkdir(parents=True, exist_ok=True)

                ref_paths: list[Path] = []
                if ref_path is not None and ref_path.exists():
                    ref_paths.append(ref_path)
                if req.match_project_background and fresh_proj.background_path:
                    bg_local = store.hydrate_file(project_id, fresh_proj.background_path)
                    if bg_local is not None and bg_local.exists():
                        ref_paths.append(bg_local)

                generate_chroma_sprite(
                    req.prompt,
                    req.kind,
                    out_file,
                    subtype=req.subtype,
                    reference_image_paths=ref_paths or None,
                )
                rel = store.put_file(
                    project_id,
                    out_file.relative_to(proj_dir).as_posix(),
                    out_file,
                    content_type="image/png",
                    keep_local=True,
                )

                target_lane = None
                if req.lane_id:
                    target_lane = next((l for l in fresh_proj.lanes if l.id == req.lane_id), None)
                if target_lane is None:
                    target_lane = next((l for l in fresh_proj.lanes if l.kind == req.kind), None)
                if target_lane is None and fresh_proj.lanes:
                    target_lane = fresh_proj.lanes[0]
                if target_lane is not None:
                    target_lane.sprites.append(
                        SpriteSpec(
                            id=f"{slug}_{uuid.uuid4().hex[:4]}",
                            label=req.label or req.prompt[:42].title(),
                            path=rel,
                            despill_windshield=(req.kind == "car"),
                            has_headlights=(req.kind != "walker"),
                        )
                    )
                    target_lane.enabled = True
                    _save_project(fresh_proj)

                _update_job(
                    job.id,
                    status="completed",
                    progress=1.0,
                    message=f"Added new {req.kind} sprite to lane",
                    outputs={"sprite": rel},
                )
            except Exception as exc:  # noqa: BLE001
                _update_job(job.id, status="failed", error=str(exc), message=f"Sprite generation failed: {exc}")
            finally:
                if ref_path is not None and ref_path.exists():
                    ref_path.unlink(missing_ok=True)

        threading.Thread(target=_worker, daemon=True).start()
        return job

    @app.post("/api/projects/{project_id}/generate/music")
    def api_generate_music(project_id: str, req: GenerateMusicRequest) -> JobRecord:
        _load_project(project_id)
        job = _create_job(project_id, kind="generate:music", message="Composing vintage jazz track via Vertex AI...")

        def _worker() -> None:
            try:
                _update_job(job.id, status="running", progress=0.25, message="Calling Vertex AI music endpoint...")
                fresh_proj, pdir = _load_project(project_id)
                slug = _slugify(req.track_name or "vintage-jazz")
                out_file = pdir / "assets" / f"track_{slug}_{int(time.time())}.wav"
                out_file.parent.mkdir(parents=True, exist_ok=True)
                generate_jazz_track(req.prompt, out_file)
                rel = store.put_file(
                    project_id,
                    out_file.relative_to(pdir).as_posix(),
                    out_file,
                    content_type="audio/wav",
                    keep_local=True,
                )
                fresh_proj.audio.tracks.append(rel)
                _save_project(fresh_proj)
                _update_job(
                    job.id,
                    status="completed",
                    progress=1.0,
                    message="Generated & attached vintage jazz track",
                    outputs={"audio": rel},
                )
            except Exception as exc:  # noqa: BLE001
                _update_job(job.id, status="failed", error=str(exc), message=f"Music generation failed: {exc}")

        threading.Thread(target=_worker, daemon=True).start()
        return job

    # Serve compiled React Studio UI if present
    if WEB_DIST_DIR.exists():
        assets_dir = WEB_DIST_DIR / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="studio-assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str) -> FileResponse:
            candidate = WEB_DIST_DIR / full_path
            if full_path and candidate.exists() and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(
                WEB_DIST_DIR / "index.html",
                headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
            )

    return app


app = create_app()
