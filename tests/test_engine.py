"""Unit and API tests for Atelier 2.5D engine, audio mastering, and Web Studio server."""

from __future__ import annotations

import io
import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from engine.audio_master import master_soundtrack, mux_long_form, probe_duration
from engine.chroma import extract_chroma_rgba
from engine.demo_assets import ensure_default_project
from engine.perspective_renderer import SceneRenderer, compute_lane_sample
from engine.scene_schema import AudioConfig, PerspectiveLane, Point2D, SceneProject
from server.app import create_app


def _write_sine_wav(path: Path, duration_sec: float = 2.0, sr: int = 48000, freq: float = 220.0) -> None:
    n_samples = int(duration_sec * sr)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n_samples):
            val = int(12000 * math.sin(2.0 * math.pi * freq * (i / sr)))
            frames.extend(struct.pack("<hh", val, val))
        wf.writeframes(bytes(frames))


def test_perspective_lane_grows_nearer_and_loops_periodically() -> None:
    lane = PerspectiveLane(
        id="car_lane",
        label="Test Car Lane",
        kind="car",
        direction="toward",
        vp=Point2D(x=0.22, y=0.25),
        bottom=Point2D(x=0.50, y=1.0),
        z_min=0.66,
        z_span=10.80,
        count=6,
        slots_per_loop=3,
        height_at_bottom_norm=0.22,
    )
    # Nearer vehicle (lower slot index at t=0) must be larger and lower on screen than a distant one
    z_near, _cx_near, cy_near, h_near, op_near, _ = compute_lane_sample(lane, 0, 0.0, 1920, 1080)
    z_far, _cx_far, cy_far, h_far, _op_far, _ = compute_lane_sample(lane, 4, 0.0, 1920, 1080)
    assert z_near < z_far
    assert h_near > h_far * 3.0
    assert cy_near > cy_far
    assert op_near == 1.0

    # Because slots_per_loop is an integer, the set of active slot positions at t=0 and t=1 must match
    pos_start = sorted(round(compute_lane_sample(lane, s, 0.0, 1920, 1080)[0], 5) for s in range(lane.count))
    pos_end = sorted(round(compute_lane_sample(lane, s, 1.0, 1920, 1080)[0], 5) for s in range(lane.count))
    assert pos_start == pos_end


def test_chroma_extract_removes_neon_green_but_preserves_dark_pine(tmp_path: Path) -> None:
    src = tmp_path / "sprite.png"
    img = Image.new("RGB", (120, 120), (0, 255, 0))
    d = ImageDraw.Draw(img)
    # Dark emerald vehicle body + warm golden roof window
    d.rectangle([30, 30, 90, 90], fill=(20, 68, 34))
    d.rectangle([45, 45, 75, 65], fill=(250, 200, 95))
    img.save(src)

    rgba = extract_chroma_rgba(src, green_thresh=55.0)
    arr = np.asarray(rgba)
    # Corners must be cropped out or transparent; center of dark green vehicle must stay solid
    h, w, _ = arr.shape
    assert h > 20 and w > 20
    assert arr[h // 2, w // 2, 3] == 255
    assert arr[0, 0, 3] == 0 or arr[h // 2, w // 2, 1] < 120


def test_renderer_loop_symmetry_and_optional_frame(tmp_path: Path) -> None:
    project = ensure_default_project(tmp_path)
    pdir = tmp_path / project.id
    assert project.frame.enabled is False  # Frameless by default

    renderer = SceneRenderer(project, pdir, out_w=480, out_h=270)
    f0 = renderer.render_frame(0.0)
    f1 = renderer.render_frame(1.0)
    f_mid = renderer.render_frame(0.35)
    assert f0.shape == (270, 480, 3)
    assert np.array_equal(f0, f1)
    assert not np.array_equal(f0, f_mid)

    # Now enable optional slim gold frame and verify pixels near outer edge change
    frame_path = pdir / "assets/slim_frame.png"
    fimg = Image.new("RGB", (480, 270), (204, 162, 68))
    d = ImageDraw.Draw(fimg)
    d.rectangle([16, 12, 464, 258], fill=(255, 255, 255))
    fimg.save(frame_path)

    framed_proj = project.model_copy(
        update={"frame": project.frame.model_copy(update={"enabled": True, "path": "assets/slim_frame.png"})}
    )
    framed_renderer = SceneRenderer(framed_proj, pdir, out_w=480, out_h=270)
    f0_framed = framed_renderer.render_frame(0.0)
    assert not np.array_equal(f0[0:8, 0:8], f0_framed[0:8, 0:8])


def test_audio_master_and_mux_48khz(tmp_path: Path) -> None:
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        return
    t1 = tmp_path / "t1.wav"
    t2 = tmp_path / "t2.wav"
    _write_sine_wav(t1, duration_sec=2.0, freq=220.0)
    _write_sine_wav(t2, duration_sec=2.0, freq=330.0)

    out_m4a = tmp_path / "master.m4a"
    master_soundtrack([t1, t2], out_m4a, target_duration_sec=3.0, cfg=AudioConfig(crossfade_sec=0.5))
    assert out_m4a.exists()
    sr = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "a:0",
            "-show_entries", "stream=sample_rate", "-of", "default=noprint_wrappers=1:nokey=1",
            str(out_m4a),
        ],
        text=True,
    ).strip()
    assert sr == "48000"
    assert abs(probe_duration(out_m4a) - 3.0) < 0.35

    # Render a tiny 1-second loop and mux it to 3 seconds with zero re-encode
    project = ensure_default_project(tmp_path)
    short_proj = project.model_copy(update={"fps": 12, "loop_duration_sec": 1.0})
    renderer = SceneRenderer(short_proj, tmp_path / project.id, out_w=320, out_h=180)
    loop_mp4 = tmp_path / "loop.mp4"
    renderer.render_seamless_loop(loop_mp4)
    final_mp4 = tmp_path / "final.mp4"
    mux_long_form(loop_mp4, out_m4a, final_mp4, target_duration_sec=3.0)
    assert final_mp4.exists()
    assert abs(probe_duration(final_mp4) - 3.0) < 0.4


def test_api_endpoints_and_security(tmp_path: Path) -> None:
    app = create_app(workspace_root=tmp_path)
    client = TestClient(app)

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_list = client.get("/api/projects")
    assert r_list.status_code == 200
    projs = r_list.json()
    assert any(p["id"] == "parisian-boulevard" for p in projs)

    r_preview = client.get("/api/projects/parisian-boulevard/preview-frame?t=0.25&width=480")
    assert r_preview.status_code == 200
    assert r_preview.headers["content-type"] == "image/png"
    img = Image.open(io.BytesIO(r_preview.content))
    assert img.size == (480, 270)

    # New fast cached web endpoints for 60 FPS browser canvas
    r_bg = client.get("/api/projects/parisian-boulevard/bg-web?width=640")
    assert r_bg.status_code == 200
    assert r_bg.headers["content-type"] == "image/jpeg"

    r_sp = client.get(
        "/api/projects/parisian-boulevard/sprite-rgba?path=assets/trolley_red.png&max_h=240"
    )
    assert r_sp.status_code == 200
    assert r_sp.headers["content-type"] == "image/png"
    sp_img = Image.open(io.BytesIO(r_sp.content))
    assert sp_img.mode == "RGBA"

    # Update project via PUT and confirm persistence
    proj_data = client.get("/api/projects/parisian-boulevard").json()
    proj_data["snow"]["density"] = 1.4
    r_put = client.put("/api/projects/parisian-boulevard", json=proj_data)
    assert r_put.status_code == 200
    assert r_put.json()["snow"]["density"] == 1.4

    # Path traversal must be rejected
    r_bad = client.get("/api/projects/parisian-boulevard/asset?path=../../etc/passwd")
    assert r_bad.status_code == 400
