"""
Demo project bootstrapper for Atelier Web Studio.
If the local VM already has the verified Parisian Boulevard demo assets under /home/antigravity/atelier,
it links/copies them into workspace/parisian-boulevard; otherwise it synthesizes painterly
placeholder assets (street, diverse vintage vehicles, and strolling winter walkers) so the
Web Studio and test suite work out of the box on any fresh clone.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Callable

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
CHROMA_GREEN = (0, 255, 0)


def _make_synthetic_street(path: Path) -> None:
    img = Image.new("RGB", (1280, 720), (14, 24, 46))
    d = ImageDraw.Draw(img)
    # Midnight sky + warm glowing European facades + snowy sidewalk + snow avenue
    d.rectangle([0, 215, 1280, 720], fill=(38, 44, 62))
    # Left sidewalk & snowy boulevard road
    d.polygon([(260, 185), (140, 720), (470, 720), (282, 185)], fill=(162, 178, 206))
    d.polygon([(282, 185), (470, 720), (880, 720), (305, 185)], fill=(192, 206, 228))
    # Steel tram rails on right side of avenue
    d.line([(292, 188), (745, 720)], fill=(112, 124, 146), width=3)
    d.line([(298, 188), (835, 720)], fill=(112, 124, 146), width=3)
    # Warm glowing house & shopfront windows (left & right buildings)
    for wx in range(36, 225, 52):
        for wy in range(260, 560, 74):
            d.rectangle([wx, wy, wx + 30, wy + 44], fill=(255, 202, 102))
            d.rectangle([wx + 5, wy + 6, wx + 25, wy + 38], fill=(255, 224, 140))
    for wx in range(610, 1200, 62):
        for wy in range(245, 535, 74):
            if 740 <= wx <= 935:
                continue
            d.rectangle([wx, wy, wx + 34, wy + 46], fill=(255, 196, 92))
            d.rectangle([wx + 5, wy + 6, wx + 29, wy + 40], fill=(255, 222, 136))
    # Ornate plaza Christmas tree inside tree_box + rich fairy-light clusters + treetop star
    d.polygon([(840, 218), (758, 472), (922, 472)], fill=(20, 64, 38))
    tree_bulbs = [
        (840, 224),
        (825, 258), (855, 262),
        (812, 294), (842, 298), (868, 302),
        (802, 336), (830, 340), (858, 344), (882, 348),
        (792, 380), (822, 384), (850, 388), (878, 392),
        (782, 426), (814, 430), (846, 432), (876, 428), (900, 434),
    ]
    for idx, (lx, ly) in enumerate(tree_bulbs):
        col = (255, 238, 162) if idx % 3 != 2 else (255, 198, 118)
        d.ellipse([lx - 6, ly - 6, lx + 6, ly + 6], fill=col)
    # Treetop star highlight
    d.ellipse([831, 214, 849, 232], fill=(255, 246, 195))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def _make_synthetic_trolley(path: Path) -> None:
    size = (260, 280)
    img = Image.new("RGB", size, CHROMA_GREEN)
    d = ImageDraw.Draw(img)
    w, h = size
    # Pantograph pole
    d.line([(w * 0.50, h * 0.06), (w * 0.42, h * 0.16), (w * 0.58, h * 0.16), (w * 0.50, h * 0.06)], fill=(68, 62, 58), width=4)
    d.line([(w * 0.36, h * 0.06), (w * 0.64, h * 0.06)], fill=(86, 78, 72), width=4)
    # Snow-capped curved roof
    d.rounded_rectangle([w * 0.18, h * 0.15, w * 0.82, h * 0.25], radius=18, fill=(236, 240, 248))
    # Upper cream cabin + crimson lower body
    d.rounded_rectangle([w * 0.16, h * 0.22, w * 0.84, h * 0.86], radius=16, fill=(168, 34, 38))
    d.rectangle([w * 0.17, h * 0.23, w * 0.83, h * 0.52], fill=(238, 224, 196))
    # Warm glowing passenger windows
    for wx0, wx1 in [(0.22, 0.46), (0.54, 0.78)]:
        d.rounded_rectangle([w * wx0, h * 0.27, w * wx1, h * 0.49], radius=6, fill=(255, 208, 112))
        d.rectangle([w * (wx0 + 0.03), h * 0.30, w * (wx1 - 0.03), h * 0.46], fill=(255, 228, 152))
    # Brass gold belt stripe + center brass headlight + bumper
    d.rectangle([w * 0.16, h * 0.52, w * 0.84, h * 0.56], fill=(214, 174, 86))
    d.ellipse([w * 0.42, h * 0.63, w * 0.58, h * 0.77], fill=(255, 232, 148), outline=(188, 146, 62), width=3)
    d.rounded_rectangle([w * 0.14, h * 0.82, w * 0.86, h * 0.90], radius=6, fill=(56, 52, 54))
    # Dark bogie undercarriage
    d.rectangle([w * 0.22, h * 0.88, w * 0.34, h * 0.94], fill=(32, 32, 38))
    d.rectangle([w * 0.66, h * 0.88, w * 0.78, h * 0.94], fill=(32, 32, 38))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def _make_synthetic_sedan(path: Path, color: tuple[int, int, int]) -> None:
    size = (220, 200)
    img = Image.new("RGB", size, CHROMA_GREEN)
    d = ImageDraw.Draw(img)
    w, h = size
    # Tires
    d.rounded_rectangle([w * 0.16, h * 0.72, w * 0.30, h * 0.92], radius=6, fill=(30, 32, 38))
    d.rounded_rectangle([w * 0.70, h * 0.72, w * 0.84, h * 0.92], radius=6, fill=(30, 32, 38))
    # Rounded 1950s cabin + snow-dusted roof
    d.rounded_rectangle([w * 0.23, h * 0.20, w * 0.77, h * 0.56], radius=24, fill=color)
    d.rounded_rectangle([w * 0.27, h * 0.18, w * 0.73, h * 0.27], radius=10, fill=(235, 240, 248))
    # Lower fenders & hood
    d.rounded_rectangle([w * 0.14, h * 0.48, w * 0.86, h * 0.84], radius=20, fill=color)
    # Cozy warm windshield
    d.rounded_rectangle([w * 0.28, h * 0.29, w * 0.72, h * 0.49], radius=8, fill=(246, 198, 108))
    # Chrome grille + twin round headlights + bumper
    d.rounded_rectangle([w * 0.36, h * 0.64, w * 0.64, h * 0.75], radius=6, fill=(198, 204, 214))
    d.ellipse([w * 0.19, h * 0.58, w * 0.33, h * 0.72], fill=(255, 232, 142), outline=(210, 196, 160), width=2)
    d.ellipse([w * 0.67, h * 0.58, w * 0.81, h * 0.72], fill=(255, 232, 142), outline=(210, 196, 160), width=2)
    d.rounded_rectangle([w * 0.12, h * 0.78, w * 0.88, h * 0.85], radius=5, fill=(182, 188, 198))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def _make_synthetic_delivery_van(path: Path) -> None:
    """Vintage 1950s festive pine-emerald holiday delivery van with wreath and snowy roof."""
    size = (230, 230)
    img = Image.new("RGB", size, CHROMA_GREEN)
    d = ImageDraw.Draw(img)
    w, h = size
    # Tires
    d.rounded_rectangle([w * 0.16, h * 0.76, w * 0.30, h * 0.94], radius=6, fill=(28, 30, 36))
    d.rounded_rectangle([w * 0.70, h * 0.76, w * 0.84, h * 0.94], radius=6, fill=(28, 30, 36))
    # Tall boxy van body in deep pine-emerald (safe from chroma key: g - max(r, b) <= 28)
    body_col = (28, 78, 52)
    d.rounded_rectangle([w * 0.15, h * 0.15, w * 0.85, h * 0.86], radius=18, fill=body_col)
    # Snow-dusted roof + luggage rack
    d.rounded_rectangle([w * 0.19, h * 0.12, w * 0.81, h * 0.21], radius=10, fill=(238, 242, 248))
    # Cream belt trim
    d.rectangle([w * 0.15, h * 0.50, w * 0.85, h * 0.56], fill=(236, 224, 192))
    # Tall split vintage windshield
    d.rounded_rectangle([w * 0.22, h * 0.24, w * 0.78, h * 0.47], radius=8, fill=(248, 202, 114))
    d.line([(w * 0.50, h * 0.24), (w * 0.50, h * 0.47)], fill=body_col, width=4)
    # Festive crimson-and-gold holiday wreath on front grille
    d.ellipse([w * 0.41, h * 0.60, w * 0.59, h * 0.76], fill=(176, 36, 44), outline=(228, 186, 84), width=3)
    d.ellipse([w * 0.46, h * 0.65, w * 0.54, h * 0.71], fill=(42, 54, 48))
    # Warm brass headlights + bumper
    d.ellipse([w * 0.20, h * 0.61, w * 0.34, h * 0.74], fill=(255, 232, 146), outline=(196, 158, 72), width=2)
    d.ellipse([w * 0.66, h * 0.61, w * 0.80, h * 0.74], fill=(255, 232, 146), outline=(196, 158, 72), width=2)
    d.rounded_rectangle([w * 0.12, h * 0.80, w * 0.88, h * 0.87], radius=5, fill=(184, 190, 198))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def _make_synthetic_taxi(path: Path) -> None:
    """Classic 1950s two-tone Parisian taxi with glowing yellow roof TAXI lantern."""
    size = (220, 210)
    img = Image.new("RGB", size, CHROMA_GREEN)
    d = ImageDraw.Draw(img)
    w, h = size
    # Tires
    d.rounded_rectangle([w * 0.15, h * 0.74, w * 0.29, h * 0.93], radius=6, fill=(24, 26, 32))
    d.rounded_rectangle([w * 0.71, h * 0.74, w * 0.85, h * 0.93], radius=6, fill=(24, 26, 32))
    # Glowing TAXI roof lantern
    d.rounded_rectangle([w * 0.39, h * 0.10, w * 0.61, h * 0.20], radius=5, fill=(255, 214, 82), outline=(62, 48, 24), width=2)
    # Warm ochre-cream upper cabin
    d.rounded_rectangle([w * 0.22, h * 0.19, w * 0.78, h * 0.56], radius=22, fill=(224, 186, 112))
    # Classic charcoal-black lower body & rounded fenders
    d.rounded_rectangle([w * 0.13, h * 0.48, w * 0.87, h * 0.84], radius=20, fill=(36, 40, 50))
    # Golden checkered accent stripe
    for i in range(6):
        cx0 = w * (0.20 + i * 0.10)
        col = (242, 196, 78) if i % 2 == 0 else (28, 30, 38)
        d.rectangle([cx0, h * 0.52, cx0 + w * 0.09, h * 0.56], fill=col)
    # Warm windshield
    d.rounded_rectangle([w * 0.27, h * 0.28, w * 0.73, h * 0.47], radius=8, fill=(252, 206, 118))
    # Chrome grille + headlights + bumper
    d.rounded_rectangle([w * 0.37, h * 0.63, w * 0.63, h * 0.75], radius=6, fill=(196, 202, 212))
    d.ellipse([w * 0.18, h * 0.59, w * 0.32, h * 0.73], fill=(255, 234, 144), outline=(206, 192, 152), width=2)
    d.ellipse([w * 0.68, h * 0.59, w * 0.82, h * 0.73], fill=(255, 234, 144), outline=(206, 192, 152), width=2)
    d.rounded_rectangle([w * 0.11, h * 0.79, w * 0.89, h * 0.86], radius=5, fill=(186, 192, 202))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def _make_synthetic_bus(path: Path) -> None:
    """Festive vintage burgundy-and-cream European city bus with glowing passenger windows."""
    size = (250, 270)
    img = Image.new("RGB", size, CHROMA_GREEN)
    d = ImageDraw.Draw(img)
    w, h = size
    # Tires
    d.rounded_rectangle([w * 0.15, h * 0.80, w * 0.29, h * 0.95], radius=6, fill=(28, 30, 36))
    d.rounded_rectangle([w * 0.71, h * 0.80, w * 0.85, h * 0.95], radius=6, fill=(28, 30, 36))
    # Tall vintage bus chassis
    d.rounded_rectangle([w * 0.13, h * 0.12, w * 0.87, h * 0.88], radius=20, fill=(132, 34, 48))
    # Snow-capped roof + warm cream upper band
    d.rounded_rectangle([w * 0.17, h * 0.09, w * 0.83, h * 0.17], radius=10, fill=(238, 242, 250))
    d.rectangle([w * 0.14, h * 0.18, w * 0.86, h * 0.54], fill=(236, 222, 192))
    # Destination header sign
    d.rounded_rectangle([w * 0.28, h * 0.19, w * 0.72, h * 0.26], radius=4, fill=(44, 34, 32))
    d.rectangle([w * 0.33, h * 0.21, w * 0.67, h * 0.24], fill=(255, 212, 114))
    # Wide glowing split windshield
    d.rounded_rectangle([w * 0.19, h * 0.29, w * 0.48, h * 0.51], radius=6, fill=(255, 212, 120))
    d.rounded_rectangle([w * 0.52, h * 0.29, w * 0.81, h * 0.51], radius=6, fill=(255, 212, 120))
    # Festive gold garland & headlights
    d.arc([w * 0.24, h * 0.54, w * 0.76, h * 0.68], start=0, end=180, fill=(228, 188, 86), width=5)
    d.ellipse([w * 0.19, h * 0.66, w * 0.32, h * 0.78], fill=(255, 232, 146), outline=(198, 164, 78), width=2)
    d.ellipse([w * 0.68, h * 0.66, w * 0.81, h * 0.78], fill=(255, 232, 146), outline=(198, 164, 78), width=2)
    d.rounded_rectangle([w * 0.12, h * 0.82, w * 0.88, h * 0.89], radius=5, fill=(182, 188, 198))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def _make_synthetic_carriage(path: Path) -> None:
    """Vintage dark-navy & antique-brass horse-drawn winter carriage with glowing lanterns."""
    size = (230, 240)
    img = Image.new("RGB", size, CHROMA_GREEN)
    d = ImageDraw.Draw(img)
    w, h = size
    # Large spoked carriage wheels
    for cx in (w * 0.20, w * 0.80):
        d.ellipse([cx - 14, h * 0.58, cx + 14, h * 0.92], fill=(54, 40, 32), outline=(188, 148, 72), width=3)
    # Coach cabin in deep midnight navy with brass trim
    d.rounded_rectangle([w * 0.24, h * 0.16, w * 0.76, h * 0.74], radius=20, fill=(32, 44, 72), outline=(198, 162, 82), width=3)
    # Snow-dusted arched roof
    d.rounded_rectangle([w * 0.26, h * 0.12, w * 0.74, h * 0.21], radius=12, fill=(238, 242, 248))
    # Warm glowing interior coach window
    d.rounded_rectangle([w * 0.33, h * 0.26, w * 0.67, h * 0.50], radius=8, fill=(255, 212, 124))
    # Twin glowing brass side carriage lanterns
    d.ellipse([w * 0.15, h * 0.34, w * 0.27, h * 0.47], fill=(255, 232, 148), outline=(182, 142, 62), width=2)
    d.ellipse([w * 0.73, h * 0.34, w * 0.85, h * 0.47], fill=(255, 232, 148), outline=(182, 142, 62), width=2)
    # Harnessed chestnut horse silhouette in front
    d.rounded_rectangle([w * 0.40, h * 0.56, w * 0.60, h * 0.82], radius=14, fill=(116, 68, 42))
    d.ellipse([w * 0.43, h * 0.44, w * 0.57, h * 0.62], fill=(104, 58, 34))
    d.rectangle([w * 0.42, h * 0.78, w * 0.47, h * 0.94], fill=(82, 46, 28))
    d.rectangle([w * 0.53, h * 0.78, w * 0.58, h * 0.94], fill=(82, 46, 28))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def _make_synthetic_walker_couple(path: Path) -> None:
    """Painterly strolling vintage winter couple arm-in-arm on #00FF00 chroma key."""
    size = (190, 240)
    img = Image.new("RGB", size, CHROMA_GREEN)
    d = ImageDraw.Draw(img)
    w, h = size
    # Left figure: gentleman in deep navy overcoat, cream scarf, fedora
    d.ellipse([w * 0.26, h * 0.11, w * 0.44, h * 0.24], fill=(224, 184, 152))  # face
    d.rounded_rectangle([w * 0.22, h * 0.08, w * 0.48, h * 0.15], radius=6, fill=(44, 46, 56))  # fedora
    d.polygon([(w * 0.21, h * 0.26), (w * 0.49, h * 0.26), (w * 0.51, h * 0.74), (w * 0.19, h * 0.74)], fill=(34, 48, 76))  # navy coat
    d.rounded_rectangle([w * 0.27, h * 0.23, w * 0.44, h * 0.30], radius=4, fill=(238, 224, 194))  # cream scarf
    d.rectangle([w * 0.26, h * 0.74, w * 0.33, h * 0.93], fill=(42, 38, 42))  # left leg/boot
    d.rectangle([w * 0.38, h * 0.74, w * 0.45, h * 0.93], fill=(42, 38, 42))  # right leg/boot

    # Right figure: lady in slate-teal winter coat, crimson beret & scarf
    d.ellipse([w * 0.55, h * 0.15, w * 0.71, h * 0.27], fill=(232, 192, 162))  # face
    d.ellipse([w * 0.53, h * 0.11, w * 0.74, h * 0.19], fill=(168, 36, 46))  # crimson beret
    d.polygon([(w * 0.52, h * 0.29), (w * 0.75, h * 0.29), (w * 0.81, h * 0.77), (w * 0.48, h * 0.77)], fill=(42, 74, 92))  # slate-teal coat
    d.rounded_rectangle([w * 0.55, h * 0.26, w * 0.72, h * 0.33], radius=4, fill=(176, 38, 48))  # crimson scarf
    d.rectangle([w * 0.56, h * 0.77, w * 0.62, h * 0.93], fill=(52, 38, 36))  # left boot
    d.rectangle([w * 0.66, h * 0.77, w * 0.72, h * 0.93], fill=(52, 38, 36))  # right boot
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def _make_synthetic_walker_gentleman(path: Path) -> None:
    """Painterly vintage gentleman in warm camel overcoat, burgundy scarf, and fedora."""
    size = (150, 240)
    img = Image.new("RGB", size, CHROMA_GREEN)
    d = ImageDraw.Draw(img)
    w, h = size
    d.ellipse([w * 0.37, h * 0.10, w * 0.63, h * 0.24], fill=(226, 186, 154))  # face
    d.rounded_rectangle([w * 0.30, h * 0.06, w * 0.70, h * 0.14], radius=6, fill=(52, 44, 42))  # dark hat
    d.polygon([(w * 0.26, h * 0.26), (w * 0.74, h * 0.26), (w * 0.77, h * 0.76), (w * 0.23, h * 0.76)], fill=(184, 142, 92))  # camel coat
    d.rounded_rectangle([w * 0.36, h * 0.23, w * 0.64, h * 0.31], radius=5, fill=(142, 32, 44))  # burgundy scarf
    d.rounded_rectangle([w * 0.71, h * 0.55, w * 0.86, h * 0.72], radius=4, fill=(92, 56, 34))  # leather satchel
    d.rectangle([w * 0.34, h * 0.76, w * 0.45, h * 0.94], fill=(44, 38, 38))  # boots
    d.rectangle([w * 0.55, h * 0.76, w * 0.66, h * 0.94], fill=(44, 38, 38))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def _make_synthetic_walker_lady(path: Path) -> None:
    """Painterly vintage lady in crimson wool winter coat, cream fur collar, and beret."""
    size = (150, 240)
    img = Image.new("RGB", size, CHROMA_GREEN)
    d = ImageDraw.Draw(img)
    w, h = size
    d.ellipse([w * 0.38, h * 0.12, w * 0.62, h * 0.25], fill=(234, 194, 164))  # face
    d.ellipse([w * 0.33, h * 0.08, w * 0.68, h * 0.17], fill=(238, 226, 202))  # cream beret
    d.polygon([(w * 0.30, h * 0.27), (w * 0.70, h * 0.27), (w * 0.82, h * 0.79), (w * 0.18, h * 0.79)], fill=(166, 32, 46))  # crimson coat
    d.rounded_rectangle([w * 0.32, h * 0.24, w * 0.68, h * 0.32], radius=6, fill=(242, 232, 212))  # cream fur collar
    d.ellipse([w * 0.22, h * 0.55, w * 0.36, h * 0.68], fill=(104, 62, 42))  # handbag
    d.rectangle([w * 0.36, h * 0.79, w * 0.45, h * 0.94], fill=(48, 36, 36))  # boots
    d.rectangle([w * 0.55, h * 0.79, w * 0.64, h * 0.94], fill=(48, 36, 36))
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

    # Copy verified local assets if available; otherwise generate painterly synthetic cutouts
    seed_map: dict[str, tuple[Path, Callable[[Path], None]]] = {
        "bg_empty.png": (LOCAL_SEED_ROOT / "pathA_v2_assets/frameA_empty_boulevard.png", _make_synthetic_street),
        "trolley_red.png": (LOCAL_SEED_ROOT / "parade_assets/trolley_34.png", _make_synthetic_trolley),
        "car_cream.png": (
            LOCAL_SEED_ROOT / "parade_assets/car_cream_front.png",
            lambda p: _make_synthetic_sedan(p, (218, 198, 162)),
        ),
        "car_blue.png": (
            LOCAL_SEED_ROOT / "parade_assets/car_blue_front.png",
            lambda p: _make_synthetic_sedan(p, (46, 94, 168)),
        ),
        "car_burgundy.png": (
            LOCAL_SEED_ROOT / "parade_assets/car_burgundy_front.png",
            lambda p: _make_synthetic_sedan(p, (128, 32, 54)),
        ),
        "van_holiday.png": (LOCAL_SEED_ROOT / "parade_assets/van_holiday_front.png", _make_synthetic_delivery_van),
        "taxi_paris.png": (LOCAL_SEED_ROOT / "parade_assets/taxi_paris_front.png", _make_synthetic_taxi),
        "bus_festive.png": (LOCAL_SEED_ROOT / "parade_assets/bus_festive_front.png", _make_synthetic_bus),
        "carriage_vintage.png": (LOCAL_SEED_ROOT / "parade_assets/carriage_vintage_front.png", _make_synthetic_carriage),
        "walker_couple.png": (LOCAL_SEED_ROOT / "parade_assets/walker_couple.png", _make_synthetic_walker_couple),
        "walker_gentleman.png": (LOCAL_SEED_ROOT / "parade_assets/walker_gentleman.png", _make_synthetic_walker_gentleman),
        "walker_lady_crimson.png": (LOCAL_SEED_ROOT / "parade_assets/walker_lady_crimson.png", _make_synthetic_walker_lady),
    }
    for name, (src, synth_fn) in seed_map.items():
        dst = assets_dir / name
        if src.exists():
            shutil.copy2(src, dst)
        else:
            synth_fn(dst)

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
        description=(
            "Elevated 1950s European storybook boulevard with parallel tram rails, diverse vintage vehicles, "
            "strolling sidewalk walkers, twinkling Christmas tree, glowing golden windows, chimney smoke, and depth-sorted snow."
        ),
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
                # 4 distinct vehicle types with count=8 and slots_per_loop=4 -> exact loop-seam periodicity
                count=8,
                slots_per_loop=4,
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
                        id="van_holiday",
                        label="Vintage Holiday Delivery Van",
                        path="assets/van_holiday.png",
                        flip_x=False,
                        despill_windshield=True,
                        green_thresh=55.0,
                        headlight_offset_x=0.42,
                        headlight_offset_y=0.50,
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
                        id="taxi_paris",
                        label="Classic Parisian Taxi",
                        path="assets/taxi_paris.png",
                        flip_x=False,
                        despill_windshield=True,
                        green_thresh=55.0,
                        headlight_offset_x=0.42,
                        headlight_offset_y=0.48,
                    ),
                ],
            ),
            PerspectiveLane(
                id="left_sidewalk",
                label="Left Sidewalk Walkers",
                kind="walker",
                enabled=True,
                direction="toward",
                vp=Point2D(x=400 / 1920, y=275 / 1080),
                bottom=Point2D(x=360 / 1920, y=1.0),
                z_min=0.75,
                z_span=9.50,
                # 3 distinct walker sprites with count=9 and slots_per_loop=3 -> calm strolling & exact periodicity
                count=9,
                slots_per_loop=3,
                phase_offset=0.2,
                height_at_bottom_norm=165 / 1080,
                walk_bob_amp=0.018,
                walk_steps_per_loop=20,
                sprites=[
                    SpriteSpec(
                        id="walker_couple",
                        label="Strolling Winter Couple",
                        path="assets/walker_couple.png",
                        flip_x=False,
                        despill_windshield=False,
                        green_thresh=55.0,
                        has_headlights=False,
                    ),
                    SpriteSpec(
                        id="walker_gentleman",
                        label="Gentleman in Camel Overcoat",
                        path="assets/walker_gentleman.png",
                        flip_x=False,
                        despill_windshield=False,
                        green_thresh=55.0,
                        has_headlights=False,
                    ),
                    SpriteSpec(
                        id="walker_lady_crimson",
                        label="Lady in Crimson Winter Coat",
                        path="assets/walker_lady_crimson.png",
                        flip_x=False,
                        despill_windshield=False,
                        green_thresh=55.0,
                        has_headlights=False,
                    ),
                ],
            ),
        ],
        lights=LightsConfig(
            tree_enabled=True,
            tree_box=Rect2D(x0=1135 / 1920, y0=310 / 1080, x1=1390 / 1920, y1=710 / 1080),
            star_point=Point2D(x=1260 / 1920, y=335 / 1080),
            tree_clusters=16,
            tree_twinkle_intensity=1.35,
            star_glint_intensity=1.25,
            window_glow_enabled=True,
            window_glow_intensity=1.50,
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
