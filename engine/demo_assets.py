"""
Demo project bootstrapper for Atelier Web Studio.
If the local VM already has the verified Parisian Boulevard demo assets under /home/antigravity/atelier,
it links/copies them into workspace/parisian-boulevard; otherwise it synthesizes lightweight painterly
placeholder assets so the Web Studio and test suite work out of the box on any fresh clone.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from PIL import Image, ImageDraw

from engine.scene_schema import (
    AudioConfig,
    ChimneySpec,
    FrameConfig,
    LightsConfig,
    PerspectiveLane,
    Point2D,
    Rect2D,
    SceneProject,
    SnowConfig,
    SpriteSpec,
)

LOCAL_SEED_ROOT = Path("/home/antigravity/atelier")


def _make_synthetic_street(path: Path):
    img = Image.new("RGB", (1280, 720), (14, 24, 46))
    d = ImageDraw.Draw(img)
    # Midnight sky + warm glowing buildings + snow avenue
    d.rectangle([0, 220, 1280, 720], fill=(38, 44, 62))
    d.polygon([(280, 185), (480, 720), (830, 720), (295, 185)], fill=(190, 204, 228))
    # Warm windows
    for wx in range(60, 240, 55):
        for wy in range(280, 560, 75):
            d.rectangle([wx, wy, wx + 28, wy + 42], fill=(255, 198, 95))
    for wx in range(620, 1180, 65):
        for wy in range(260, 520, 75):
            d.rectangle([wx, wy, wx + 32, wy + 44], fill=(255, 192, 88))
    # Christmas tree + lights
    d.polygon([(840, 210), (760, 470), (920, 470)], fill=(18, 62, 34))
    for lx, ly in [(840, 222), (820, 290), (860, 310), (805, 370), (870, 390), (835, 430)]:
        d.ellipse([lx - 6, ly - 6, lx + 6, ly + 6], fill=(255, 232, 140))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def _make_synthetic_sprite(path: Path, color: tuple[int, int, int], size: tuple[int, int] = (240, 200)):
    img = Image.new("RGB", size, (0, 255, 0))
    d = ImageDraw.Draw(img)
    w, h = size
    d.rounded_rectangle([w * 0.18, h * 0.18, w * 0.82, h * 0.86], radius=18, fill=color)
    d.rectangle([w * 0.26, h * 0.28, w * 0.74, h * 0.54], fill=(255, 205, 110))
    d.ellipse([w * 0.26, h * 0.65, w * 0.38, h * 0.77], fill=(255, 226, 130))
    d.ellipse([w * 0.62, h * 0.65, w * 0.74, h * 0.77], fill=(255, 226, 130))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def ensure_default_project(workspace_root: Path) -> SceneProject:
    proj_id = "parisian-boulevard"
    proj_dir = workspace_root / proj_id
    proj_file = proj_dir / "project.json"
    if proj_file.exists():
        return SceneProject.model_validate_json(proj_file.read_text())

    assets_dir = proj_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    # Copy verified local assets if available; otherwise generate lightweight synthetic ones
    seed_map = {
        "bg_empty.png": LOCAL_SEED_ROOT / "pathA_v2_assets/frameA_empty_boulevard.png",
        "trolley_red.png": LOCAL_SEED_ROOT / "parade_assets/trolley_34.png",
        "car_cream.png": LOCAL_SEED_ROOT / "parade_assets/car_cream_front.png",
        "car_blue.png": LOCAL_SEED_ROOT / "parade_assets/car_blue_front.png",
        "car_burgundy.png": LOCAL_SEED_ROOT / "parade_assets/car_burgundy_front.png",
    }
    for name, src in seed_map.items():
        dst = assets_dir / name
        if src.exists():
            shutil.copy2(src, dst)
        elif name == "bg_empty.png":
            _make_synthetic_street(dst)
        elif "trolley" in name:
            _make_synthetic_sprite(dst, (165, 32, 36), (260, 260))
        elif "cream" in name:
            _make_synthetic_sprite(dst, (215, 195, 160), (220, 200))
        elif "blue" in name:
            _make_synthetic_sprite(dst, (45, 92, 165), (220, 200))
        else:
            _make_synthetic_sprite(dst, (125, 30, 52), (220, 200))

    # Optional seed jazz preview track
    tracks: list[str] = []
    seed_wav = LOCAL_SEED_ROOT / "assets/atelier_jazz_preview.wav"
    if seed_wav.exists():
        dst_wav = assets_dir / "vintage_christmas_jazz_01.wav"
        shutil.copy2(seed_wav, dst_wav)
        tracks.append("assets/vintage_christmas_jazz_01.wav")

    project = SceneProject(
        id=proj_id,
        title="Parisian Christmas Boulevard — Endless Parade",
        description="Elevated 1950s European storybook boulevard with parallel tram rails, vintage cars, twinkling Christmas tree, shining windows, chimney smoke, and depth-sorted snow.",
        resolution="1080p",
        fps=24,
        loop_duration_sec=20.0,
        background_path="assets/bg_empty.png",
        lanes=[
            PerspectiveLane(
                id="tram_rail",
                label="Right Steel Tram Tracks",
                kind="tram",
                enabled=True,
                direction="toward",
                vp=Point2D(x=432 / 1920, y=275 / 1080),
                bottom=Point2D(x=1205 / 1920, y=1.0),
                z_min=0.66,
                z_span=10.80,
                count=5,
                slots_per_loop=2,
                phase_offset=0.0,
                height_at_bottom_norm=395 / 1080,
                sprites=[
                    SpriteSpec(
                        id="trolley_red",
                        label="Crimson Vintage Trolley",
                        path="assets/trolley_red.png",
                        flip_x=False,
                        despill_windshield=False,
                        green_thresh=42.0,
                        headlight_offset_x=0.48,
                        headlight_offset_y=0.56,
                        has_headlights=True,
                    )
                ],
            ),
            PerspectiveLane(
                id="car_lane",
                label="Left Vintage Avenue Lane",
                kind="car",
                enabled=True,
                direction="toward",
                vp=Point2D(x=416 / 1920, y=275 / 1080),
                bottom=Point2D(x=725 / 1920, y=1.0),
                z_min=0.66,
                z_span=10.80,
                count=6,
                slots_per_loop=3,
                phase_offset=0.45,
                height_at_bottom_norm=215 / 1080,
                sprites=[
                    SpriteSpec(
                        id="car_blue",
                        label="1950s Royal Blue Sedan",
                        path="assets/car_blue.png",
                        flip_x=True,
                        despill_windshield=True,
                        green_thresh=55.0,
                        headlight_offset_x=0.42,
                        headlight_offset_y=0.48,
                    ),
                    SpriteSpec(
                        id="car_cream",
                        label="1955 Cream French Sedan",
                        path="assets/car_cream.png",
                        flip_x=False,
                        despill_windshield=True,
                        green_thresh=55.0,
                        headlight_offset_x=0.42,
                        headlight_offset_y=0.48,
                    ),
                    SpriteSpec(
                        id="car_burgundy",
                        label="1950s Burgundy Coupe",
                        path="assets/car_burgundy.png",
                        flip_x=False,
                        despill_windshield=True,
                        green_thresh=50.0,
                        headlight_offset_x=0.42,
                        headlight_offset_y=0.48,
                    ),
                ],
            ),
            PerspectiveLane(
                id="left_sidewalk",
                label="Left Sidewalk Walkers (add walker sprites to enable)",
                kind="walker",
                enabled=False,
                direction="toward",
                vp=Point2D(x=400 / 1920, y=275 / 1080),
                bottom=Point2D(x=360 / 1920, y=1.0),
                z_min=0.75,
                z_span=9.50,
                count=4,
                slots_per_loop=1,
                phase_offset=0.2,
                height_at_bottom_norm=165 / 1080,
                walk_bob_amp=0.018,
                walk_steps_per_loop=20,
                sprites=[],
            ),
        ],
        lights=LightsConfig(
            tree_enabled=True,
            tree_box=Rect2D(x0=1135 / 1920, y0=310 / 1080, x1=1390 / 1920, y1=710 / 1080),
            star_point=Point2D(x=1260 / 1920, y=335 / 1080),
            tree_clusters=16,
            tree_twinkle_intensity=1.15,
            star_glint_intensity=1.0,
            window_glow_enabled=True,
            window_glow_intensity=1.20,
        ),
        chimneys=[
            ChimneySpec(x=208 / 1920, y=92 / 1080, rise_norm=100 / 1080, intensity=0.75),
            ChimneySpec(x=825 / 1920, y=130 / 1080, rise_norm=120 / 1080, intensity=0.85),
            ChimneySpec(x=928 / 1920, y=122 / 1080, rise_norm=120 / 1080, intensity=0.80),
            ChimneySpec(x=1108 / 1920, y=130 / 1080, rise_norm=125 / 1080, intensity=0.85),
            ChimneySpec(x=1408 / 1920, y=142 / 1080, rise_norm=125 / 1080, intensity=0.80),
            ChimneySpec(x=1622 / 1920, y=120 / 1080, rise_norm=115 / 1080, intensity=0.90),
            ChimneySpec(x=1825 / 1920, y=92 / 1080, rise_norm=100 / 1080, intensity=0.85),
        ],
        snow=SnowConfig(enabled=True, density=1.0, style="storybook"),
        frame=FrameConfig(enabled=False, path=None, shadow_strength=0.55),
        audio=AudioConfig(tracks=tracks, target_lufs=-15.0, crossfade_sec=4.0),
    )
    proj_file.write_text(project.model_dump_json(indent=2) + "\n")
    return project
