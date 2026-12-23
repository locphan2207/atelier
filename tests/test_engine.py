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

    # Sprite presets endpoint exposes vintage vehicles and sidewalk walkers
    r_presets = client.get("/api/sprite-presets")
    assert r_presets.status_code == 200
    presets = r_presets.json()
    preset_ids = {p["id"] for p in presets}
    assert {"delivery_van", "parisian_taxi", "holiday_bus", "horse_carriage", "walker_couple"} <= preset_ids

    # Path traversal must be rejected
    r_bad = client.get("/api/projects/parisian-boulevard/asset?path=../../etc/passwd")
    assert r_bad.status_code == 400


def test_sidewalk_walkers_enabled_with_bob_and_no_headlights(tmp_path: Path) -> None:
    project = ensure_default_project(tmp_path)
    pdir = tmp_path / project.id
    walker_lane = next(l for l in project.lanes if l.id == "left_sidewalk")
    assert walker_lane.enabled is True
    assert walker_lane.kind == "walker"
    assert len(walker_lane.sprites) >= 3
    assert all(sp.has_headlights is False for sp in walker_lane.sprites)
    assert walker_lane.walk_bob_amp > 0.0
    assert walker_lane.walk_steps_per_loop > 0

    # Stride bob changes vertical y smoothly over a step and matches seamlessly across the loop seam
    z0, _cx0, cy0, _h0, _op0, _ = compute_lane_sample(walker_lane, 0, 0.0, 1920, 1080)
    _, _, cy_quarter_step, _, _, _ = compute_lane_sample(
        walker_lane, 0, 0.25 / walker_lane.walk_steps_per_loop, 1920, 1080
    )
    assert cy0 != cy_quarter_step

    # Exact loop-seam continuity: slot s at t=1.0 arrives at the exact (z, cx, cy) of slot (s - k) % count at t=0.0
    for slot in range(walker_lane.count):
        target_slot = (slot - walker_lane.slots_per_loop) % walker_lane.count
        s_end = compute_lane_sample(walker_lane, slot, 1.0, 1920, 1080)
        s_start = compute_lane_sample(walker_lane, target_slot, 0.0, 1920, 1080)
        for a, b in zip(s_end, s_start):
            assert abs(a - b) < 1e-4

    # Even if a walker sprite accidentally sets has_headlights=True, walker lanes never emit headlight glow
    dark_bg = pdir / "assets/dark_bg.png"
    Image.new("RGB", (480, 270), (10, 12, 18)).save(dark_bg)
    walker_no_hl = walker_lane.model_copy(
        update={"sprites": [walker_lane.sprites[0].model_copy(update={"has_headlights": False})]}
    )
    walker_forced_hl = walker_lane.model_copy(
        update={"sprites": [walker_lane.sprites[0].model_copy(update={"has_headlights": True})]}
    )
    base_proj = project.model_copy(
        update={
            "background_path": "assets/dark_bg.png",
            "lights": project.lights.model_copy(update={"tree_enabled": False, "window_glow_enabled": False}),
            "snow": project.snow.model_copy(update={"enabled": False}),
            "chimneys": [],
        }
    )
    f_no_hl = SceneRenderer(base_proj.model_copy(update={"lanes": [walker_no_hl]}), pdir, 480, 270).render_frame(0.25)
    f_forced_hl = SceneRenderer(
        base_proj.model_copy(update={"lanes": [walker_forced_hl]}), pdir, 480, 270
    ).render_frame(0.25)
    assert np.array_equal(f_no_hl, f_forced_hl)


def test_expanded_vintage_vehicles_presets_and_lane_periodicity(tmp_path: Path) -> None:
    from engine.vertex_client import SPRITE_PRESETS, build_sprite_prompt

    project = ensure_default_project(tmp_path)
    pdir = tmp_path / project.id

    # Verify all bundled synthetic vintage vehicle & walker cutouts exist and chroma-key cleanly
    expected_assets = [
        "assets/van_holiday.png",
        "assets/taxi_paris.png",
        "assets/bus_festive.png",
        "assets/carriage_vintage.png",
        "assets/walker_couple.png",
        "assets/walker_gentleman.png",
        "assets/walker_lady_crimson.png",
    ]
    for rel in expected_assets:
        path = pdir / rel
        assert path.exists(), f"Missing bundled asset {rel}"
        rgba = extract_chroma_rgba(path, green_thresh=55.0)
        arr = np.asarray(rgba)
        assert arr.shape[0] > 40 and arr.shape[1] > 40
        # Ensure opaque interior pixels have zero pure neon-green fringe
        opaque = arr[..., 3] > 200
        assert opaque.sum() > 500
        green_excess = arr[opaque, 1].astype(np.int16) - np.maximum(arr[opaque, 0], arr[opaque, 2]).astype(np.int16)
        assert int(green_excess.max()) < 60

    # Verify car_lane includes new vintage vehicles and every enabled lane is mathematically loop-seam periodic
    car_lane = next(l for l in project.lanes if l.id == "car_lane")
    car_ids = {sp.id for sp in car_lane.sprites}
    assert "van_holiday" in car_ids
    assert "taxi_paris" in car_ids
    for lane in project.lanes:
        if lane.enabled and lane.sprites:
            n_sp = len(lane.sprites)
            assert lane.count % n_sp == 0
            assert lane.slots_per_loop % n_sp == 0

    # Verify prompt presets build tailored prompts without hitting any network API
    assert len(SPRITE_PRESETS) >= 8
    for preset in SPRITE_PRESETS:
        prompt, aspect = build_sprite_prompt(preset["prompt"], kind=preset["kind"], subtype=preset["subtype"])
        assert "#00FF00" in prompt
        assert aspect == ("16:9" if preset["kind"] == "tram" else "1:1")


def test_brighter_window_and_tree_lights_boost_luminance(tmp_path: Path) -> None:
    project = ensure_default_project(tmp_path)
    pdir = tmp_path / project.id
    no_motion = project.model_copy(
        update={
            "lanes": [],
            "chimneys": [],
            "snow": project.snow.model_copy(update={"enabled": False}),
        }
    )

    lights_off = no_motion.model_copy(
        update={
            "lights": no_motion.lights.model_copy(
                update={"window_glow_enabled": False, "tree_enabled": False}
            )
        }
    )
    lights_zero = no_motion.model_copy(
        update={
            "lights": no_motion.lights.model_copy(
                update={
                    "window_glow_enabled": True,
                    "window_glow_intensity": 0.0,
                    "tree_enabled": True,
                    "tree_twinkle_intensity": 0.0,
                    "star_glint_intensity": 0.0,
                }
            )
        }
    )
    lights_on = no_motion.model_copy(
        update={
            "lights": no_motion.lights.model_copy(
                update={
                    "window_glow_enabled": True,
                    "window_glow_intensity": 1.50,
                    "tree_enabled": True,
                    "tree_twinkle_intensity": 1.35,
                    "star_glint_intensity": 1.25,
                }
            )
        }
    )

    f_off = SceneRenderer(lights_off, pdir, out_w=640, out_h=360).render_frame(0.20).astype(np.float32)
    f_zero = SceneRenderer(lights_zero, pdir, out_w=640, out_h=360).render_frame(0.20).astype(np.float32)
    f_on = SceneRenderer(lights_on, pdir, out_w=640, out_h=360).render_frame(0.20).astype(np.float32)

    # Zero intensity must match disabled identically
    assert np.array_equal(f_off, f_zero)

    # Enabled lights must measurably boost warm window region AND Christmas tree + star region
    diff = f_on - f_off
    assert float(diff.mean()) > 1.5
    # Left building window zone
    win_boost = float(diff[130:280, 10:120].mean())
    assert win_boost > 5.0
    # Christmas tree + treetop star zone
    tree_boost = float(diff[95:245, 370:470].mean())
    assert tree_boost > 3.5
