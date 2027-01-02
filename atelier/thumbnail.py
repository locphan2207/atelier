"""
Editorial magazine-cover & travel-poster thumbnail generator for Atelier.

Renders place- and mood-matched designer typography onto 16:9 paintings or video
frames with optical tracking, adaptive top-edge sky scrim, multi-layer soft
shadow + hairline rim for Smart TV & small-card legibility, and subtle canvas
print grain — all locally at $0 cost with bundled SIL OFL designer fonts.
"""

from __future__ import annotations

import math
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from atelier.video import create_slim_gilded_frame_png

FONTS_DIR = Path(__file__).resolve().parent / "assets" / "fonts"
MAX_YOUTUBE_THUMBNAIL_BYTES = 2 * 1024 * 1024  # 2 MiB YouTube Studio / API limit

PositionMode = Literal["top", "center", "bottom-left"]
ScrimMode = Literal["auto", "none", "soft", "strong"]
CaseMode = Literal["preset", "upper", "title", "as-is"]

# Warm editorial ink palette inspired by fine-art magazines and vintage travel posters
INK_COLORS: dict[str, tuple[int, int, int]] = {
    "ivory": (250, 243, 227),      # Warm magazine cream (default)
    "cream": (255, 251, 240),      # Crisp warm white
    "parchment": (244, 232, 204),  # Aged paper cream
    "champagne": (245, 223, 178),  # Soft warm champagne gold
    "gold": (236, 206, 138),       # Antique poster gold
    "snow": (248, 250, 255),       # Cool winter alpine white
    "ink": (30, 25, 22),           # Deep espresso (for bright minimalist skies)
}


@dataclass(frozen=True)
class ThumbnailPreset:
    """Typography and layout recipe tuned for a setting or aesthetic mood."""

    name: str
    label: str
    places: str
    title_font: str
    eyebrow_font: str = "TenorSans-Regular.ttf"
    title_axes: tuple[tuple[str, float], ...] = ()
    eyebrow_axes: tuple[tuple[str, float], ...] = ()
    uppercase_title: bool = True
    title_tracking: float = 0.08
    eyebrow_tracking: float = 0.32
    default_ink: str = "ivory"
    eyebrow_rules: bool = False
    max_title_height_ratio: float = 0.118
    max_title_width_ratio: float = 0.78
    top_margin_ratio: float = 0.045
    shadow_strength: float = 0.80
    rim_opacity: float = 0.38
    grain_amount: float = 0.032


THUMBNAIL_PRESETS: dict[str, ThumbnailPreset] = {
    "magazine": ThumbnailPreset(
        name="magazine",
        label="Magazine Cover (Art Deco Editorial)",
        places="NYC, Manhattan, Jazz Cities, Holiday Avenues, Vintage Metropolitan",
        title_font="Forum-Regular.ttf",
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=True,
        title_tracking=0.06,
        eyebrow_tracking=0.34,
        default_ink="ivory",
        eyebrow_rules=False,
        max_title_height_ratio=0.125,
        top_margin_ratio=0.042,
        shadow_strength=0.84,
        rim_opacity=0.44,
    ),
    "art-deco": ThumbnailPreset(
        name="art-deco",
        label="1920s Art Deco Marquee",
        places="Manhattan, Chicago, Jazz Lounges, New Year's Eve, Broadway",
        title_font="Limelight-Regular.ttf",
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=True,
        title_tracking=0.07,
        eyebrow_tracking=0.34,
        default_ink="champagne",
        eyebrow_rules=True,
        max_title_height_ratio=0.112,
        top_margin_ratio=0.046,
        shadow_strength=0.82,
        rim_opacity=0.40,
    ),
    "europe": ThumbnailPreset(
        name="europe",
        label="Old-World European Editorial",
        places="Paris, Prague, Vienna, Venice, Amsterdam, London, Bruges",
        title_font="PlayfairDisplay[wght].ttf",
        title_axes=(("wght", 700.0),),
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=True,
        title_tracking=0.09,
        eyebrow_tracking=0.34,
        default_ink="ivory",
        eyebrow_rules=False,
        max_title_height_ratio=0.116,
        top_margin_ratio=0.046,
        shadow_strength=0.80,
        rim_opacity=0.36,
    ),
    "alpine": ThumbnailPreset(
        name="alpine",
        label="Alpine & Mountain Travel Poster",
        places="Swiss Alps, Zermatt, Rockies, Scottish Highlands, Nordic Fjords, Winter Chalets",
        title_font="Cinzel[wght].ttf",
        title_axes=(("wght", 680.0),),
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=True,
        title_tracking=0.16,
        eyebrow_tracking=0.36,
        default_ink="snow",
        eyebrow_rules=True,
        max_title_height_ratio=0.108,
        top_margin_ratio=0.048,
        shadow_strength=0.82,
        rim_opacity=0.38,
    ),
    "mediterranean": ThumbnailPreset(
        name="mediterranean",
        label="Sunlit Mediterranean & Coastal",
        places="Amalfi Coast, Tuscany, Provence, Lake Como, Santorini, Cinque Terre",
        title_font="DMSerifDisplay-Italic.ttf",
        eyebrow_font="Marcellus-Regular.ttf",
        uppercase_title=False,
        title_tracking=0.02,
        eyebrow_tracking=0.30,
        default_ink="cream",
        eyebrow_rules=False,
        max_title_height_ratio=0.148,
        top_margin_ratio=0.042,
        shadow_strength=0.82,
        rim_opacity=0.38,
    ),
    "storybook": ThumbnailPreset(
        name="storybook",
        label="Cozy Storybook & Illustrated Village",
        places="Christmas Villages, Snowy Canals, Autumn Cottages, Rainy Bookstore Cafés",
        title_font="Fraunces[SOFT,WONK,opsz,wght].ttf",
        title_axes=(("opsz", 144.0), ("wght", 680.0), ("SOFT", 55.0), ("WONK", 1.0)),
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=False,
        title_tracking=0.02,
        eyebrow_tracking=0.28,
        default_ink="parchment",
        eyebrow_rules=False,
        max_title_height_ratio=0.132,
        top_margin_ratio=0.044,
        shadow_strength=0.82,
        rim_opacity=0.40,
    ),
    "kyoto": ThumbnailPreset(
        name="kyoto",
        label="Quiet Gallery Monograph (East Asia)",
        places="Kyoto, Mount Fuji, Tokyo Rain, Tea Houses, Zen Gardens, Autumn Temples",
        title_font="Prata-Regular.ttf",
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=True,
        title_tracking=0.18,
        eyebrow_tracking=0.36,
        default_ink="ivory",
        eyebrow_rules=False,
        max_title_height_ratio=0.118,
        top_margin_ratio=0.048,
        shadow_strength=0.82,
        rim_opacity=0.38,
    ),
    "vintage-poster": ThumbnailPreset(
        name="vintage-poster",
        label="Golden-Age Travel Poster",
        places="Riviera Trains, Grand Hotels, Coastal Sunsets, Vintage Seaside Resorts",
        title_font="AbrilFatface-Regular.ttf",
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=True,
        title_tracking=0.06,
        eyebrow_tracking=0.32,
        default_ink="champagne",
        eyebrow_rules=True,
        max_title_height_ratio=0.124,
        top_margin_ratio=0.044,
        shadow_strength=0.84,
        rim_opacity=0.42,
    ),
    "grand-deco": ThumbnailPreset(
        name="grand-deco",
        label="Grand Ornamental & Classical Hall",
        places="Vienna Opera, Winter Palaces, Baroque Libraries, Classical Salons",
        title_font="CinzelDecorative-Bold.ttf",
        eyebrow_font="Marcellus-Regular.ttf",
        uppercase_title=True,
        title_tracking=0.08,
        eyebrow_tracking=0.32,
        default_ink="gold",
        eyebrow_rules=False,
        max_title_height_ratio=0.138,
        top_margin_ratio=0.044,
        shadow_strength=0.86,
        rim_opacity=0.44,
    ),
    "national-park": ThumbnailPreset(
        name="national-park",
        label="National Park & Mountain Lodge Poster",
        places="Yosemite, Banff, Rockies, Pacific Northwest Cabins, Autumn Parks",
        title_font="NationalPark[wght].ttf",
        title_axes=(("wght", 700.0),),
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=True,
        title_tracking=0.12,
        eyebrow_tracking=0.34,
        default_ink="snow",
        eyebrow_rules=True,
        max_title_height_ratio=0.118,
        top_margin_ratio=0.046,
        shadow_strength=0.84,
        rim_opacity=0.42,
    ),
    "art-nouveau": ThumbnailPreset(
        name="art-nouveau",
        label="Parisian Belle Époque Art Nouveau",
        places="Montmartre, Paris Cafés, Vintage Bistros, Brasseries, Belle Époque",
        title_font="Amarante-Regular.ttf",
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=True,
        title_tracking=0.08,
        eyebrow_tracking=0.34,
        default_ink="champagne",
        eyebrow_rules=False,
        max_title_height_ratio=0.122,
        top_margin_ratio=0.044,
        shadow_strength=0.82,
        rim_opacity=0.40,
    ),
    "gallery-book": ThumbnailPreset(
        name="gallery-book",
        label="Modern Art Book & Quiet Gallery",
        places="Rainy Paris, Minimalist Cities, Museum Galleries, Quiet Windows",
        title_font="InstrumentSerif-Regular.ttf",
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=True,
        title_tracking=0.06,
        eyebrow_tracking=0.34,
        default_ink="ivory",
        eyebrow_rules=False,
        max_title_height_ratio=0.126,
        top_margin_ratio=0.044,
        shadow_strength=0.82,
        rim_opacity=0.38,
    ),
    "gallery-italic": ThumbnailPreset(
        name="gallery-italic",
        label="Poetic Editorial Italic",
        places="Venice at Dusk, Romantic Canals, Autumn Gardens, Rainy Boulevards",
        title_font="InstrumentSerif-Italic.ttf",
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=False,
        title_tracking=0.02,
        eyebrow_tracking=0.32,
        default_ink="cream",
        eyebrow_rules=False,
        max_title_height_ratio=0.145,
        top_margin_ratio=0.042,
        shadow_strength=0.82,
        rim_opacity=0.38,
    ),
    "central-europe": ThumbnailPreset(
        name="central-europe",
        label="Central & Eastern European Monograph",
        places="Budapest, Prague, Vienna Winter, Kraków, Old Town Squares",
        title_font="Oranienbaum-Regular.ttf",
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=True,
        title_tracking=0.10,
        eyebrow_tracking=0.34,
        default_ink="ivory",
        eyebrow_rules=False,
        max_title_height_ratio=0.122,
        top_margin_ratio=0.046,
        shadow_strength=0.82,
        rim_opacity=0.38,
    ),
    "milan-fashion": ThumbnailPreset(
        name="milan-fashion",
        label="Italian Luxury Magazine (Bodoni)",
        places="Milan, Rome, Florence, Grand Hotel Lobbies, Luxury Jazz Nights",
        title_font="BodoniModa[opsz,wght].ttf",
        title_axes=(("wght", 700.0), ("opsz", 96.0)),
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=True,
        title_tracking=0.10,
        eyebrow_tracking=0.34,
        default_ink="cream",
        eyebrow_rules=False,
        max_title_height_ratio=0.122,
        top_margin_ratio=0.046,
        shadow_strength=0.84,
        rim_opacity=0.40,
    ),
    "holiday-swash": ThumbnailPreset(
        name="holiday-swash",
        label="Whimsical Holiday & Patisserie",
        places="Christmas Markets, Parisian Patisseries, Spring Blossoms, Winter Bakeries",
        title_font="ElsieSwashCaps-Regular.ttf",
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=False,
        title_tracking=0.04,
        eyebrow_tracking=0.32,
        default_ink="parchment",
        eyebrow_rules=False,
        max_title_height_ratio=0.140,
        top_margin_ratio=0.044,
        shadow_strength=0.82,
        rim_opacity=0.40,
    ),
    "cozy-cottage": ThumbnailPreset(
        name="cozy-cottage",
        label="Cozy Cottage & Vintage Bookshop",
        places="Cotswolds, English Villages, Autumn Bookshops, Rainy Country Cabins",
        title_font="YoungSerif-Regular.ttf",
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=False,
        title_tracking=0.03,
        eyebrow_tracking=0.30,
        default_ink="parchment",
        eyebrow_rules=False,
        max_title_height_ratio=0.132,
        top_margin_ratio=0.044,
        shadow_strength=0.82,
        rim_opacity=0.40,
    ),
    "lantern-east": ThumbnailPreset(
        name="lantern-east",
        label="East & Southeast Asian Lantern Display",
        places="Hoi An, Kyoto, Tea Houses, Lantern Streets, Misty Bamboo Pavilions",
        title_font="ViaodaLibre-Regular.ttf",
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=True,
        title_tracking=0.14,
        eyebrow_tracking=0.34,
        default_ink="champagne",
        eyebrow_rules=False,
        max_title_height_ratio=0.122,
        top_margin_ratio=0.046,
        shadow_strength=0.82,
        rim_opacity=0.38,
    ),
    "vintage-script": ThumbnailPreset(
        name="vintage-script",
        label="1940s Coastal Postcard Script",
        places="Amalfi Coast, Riviera Sunsets, Lake Como, Vintage Seaside Postcards",
        title_font="Yesteryear-Regular.ttf",
        eyebrow_font="TenorSans-Regular.ttf",
        uppercase_title=False,
        title_tracking=0.0,
        eyebrow_tracking=0.32,
        default_ink="cream",
        eyebrow_rules=False,
        max_title_height_ratio=0.148,
        top_margin_ratio=0.042,
        shadow_strength=0.84,
        rim_opacity=0.40,
    ),
    "highlands": ThumbnailPreset(
        name="highlands",
        label="Highlands, Castles & Folklore",
        places="Scottish Highlands, Misty Castles, Nordic Winter Legends, Old Abbeys",
        title_font="Almendra-Bold.ttf",
        eyebrow_font="Marcellus-Regular.ttf",
        uppercase_title=False,
        title_tracking=0.05,
        eyebrow_tracking=0.34,
        default_ink="parchment",
        eyebrow_rules=True,
        max_title_height_ratio=0.136,
        top_margin_ratio=0.044,
        shadow_strength=0.84,
        rim_opacity=0.42,
    ),
}

DEFAULT_PRESET = "europe"


def get_preset(name: str) -> ThumbnailPreset:
    """Resolve a preset by name (case-insensitive)."""
    key = name.strip().lower()
    if key not in THUMBNAIL_PRESETS:
        valid = ", ".join(THUMBNAIL_PRESETS)
        raise ValueError(f"Unknown thumbnail preset '{name}'. Choose one of: {valid}")
    return THUMBNAIL_PRESETS[key]


def parse_ink_color(color: str) -> tuple[int, int, int]:
    """Parse a named editorial ink color or #RRGGBB hex string."""
    raw = color.strip().lower()
    if raw in INK_COLORS:
        return INK_COLORS[raw]
    if raw.startswith("#"):
        hex_str = raw[1:]
        if len(hex_str) == 3:
            hex_str = "".join(ch * 2 for ch in hex_str)
        if len(hex_str) == 6:
            try:
                return (int(hex_str[0:2], 16), int(hex_str[2:4], 16), int(hex_str[4:6], 16))
            except ValueError:
                pass
    valid = ", ".join(INK_COLORS)
    raise ValueError(f"Unknown ink color '{color}'. Use a hex code (#FAF3E3) or one of: {valid}")


def _load_font(
    font_ref: str | Path,
    size_px: int,
    axes: tuple[tuple[str, float], ...] = (),
) -> ImageFont.FreeTypeFont:
    path = Path(font_ref)
    if not path.is_absolute() and not path.exists():
        path = FONTS_DIR / font_ref
    if not path.exists():
        raise FileNotFoundError(f"Font file not found: {path}")
    font = ImageFont.truetype(str(path), max(8, int(round(size_px))))
    if axes:
        try:
            avail = font.get_variation_axes()
            axis_map = dict(axes)
            # Match by OpenType tag (e.g. wght, opsz) or human name
            # Pillow expects values ordered by the font's declared axes.
            tag_aliases = {
                "weight": "wght",
                "optical size": "opsz",
                "softness": "SOFT",
                "wonky": "WONK",
            }
            ordered_vals: list[float] = []
            for ax in avail:
                name_key = ax["name"].decode("utf-8", errors="ignore").lower()
                tag = tag_aliases.get(name_key, name_key)
                if tag in axis_map:
                    val = axis_map[tag]
                elif name_key in axis_map:
                    val = axis_map[name_key]
                else:
                    val = float(ax["default"])
                ordered_vals.append(max(float(ax["minimum"]), min(float(ax["maximum"]), float(val))))
            font.set_variation_by_axes(ordered_vals)
        except Exception:
            pass
    return font


def _glyph_positions(text: str, font: ImageFont.FreeTypeFont, tracking_px: float) -> tuple[list[tuple[str, float]], float]:
    """Compute optically kerned x-offsets for each character plus total advance width."""
    positions: list[tuple[str, float]] = []
    for idx, ch in enumerate(text):
        # Exact native pen position for char `idx` including kerning against `text[idx - 1]`
        native_x = font.getlength(text[: idx + 1]) - font.getlength(ch)
        positions.append((ch, native_x + idx * tracking_px))
    total_adv = font.getlength(text) + max(0, len(text) - 1) * tracking_px
    return positions, total_adv


def _render_tracked_line_mask_ss(
    text: str,
    font_ref: str | Path,
    size_px: float,
    axes: tuple[tuple[str, float], ...],
    tracking_em: float,
    supersample: int = 2,
) -> tuple[Image.Image, int]:
    """Supersampled tracked-line alpha mask (2x render -> LANCZOS downsample)."""
    ss = max(1, supersample)
    hi_font = _load_font(font_ref, int(round(size_px * ss)), axes=axes)
    tracking_px = hi_font.size * tracking_em
    positions, total_adv = _glyph_positions(text, hi_font, tracking_px)
    ascent, descent = hi_font.getmetrics()
    pad = max(16, int(math.ceil(hi_font.size * 0.35)))
    canvas_w = max(4, int(math.ceil(total_adv + pad * 2)))
    canvas_h = max(4, int(math.ceil(ascent + descent + pad * 2)))

    mask = Image.new("L", (canvas_w, canvas_h), 0)
    draw = ImageDraw.Draw(mask)
    baseline_y = pad + ascent
    if abs(tracking_em) < 1e-4:
        draw.text((pad, baseline_y), text, fill=255, font=hi_font, anchor="ls")
    else:
        for ch, gx in positions:
            draw.text((pad + gx, baseline_y), ch, fill=255, font=hi_font, anchor="ls")

    bbox = mask.getbbox()
    if not bbox:
        return Image.new("L", (1, 1), 0), 0
    cropped = mask.crop(bbox)
    out_w = max(1, int(round(cropped.width / ss)))
    out_h = max(1, int(round(cropped.height / ss)))
    if ss > 1:
        cropped = cropped.resize((out_w, out_h), Image.Resampling.LANCZOS)
    return cropped, int(round((baseline_y - bbox[1]) / ss))


def _apply_case(text: str, uppercase_default: bool, case_mode: CaseMode) -> str:
    if case_mode == "upper":
        return text.upper()
    if case_mode == "title":
        return text.title()
    if case_mode == "as-is":
        return text
    return text.upper() if uppercase_default else text


def _fit_title_masks(
    lines: list[str],
    font_ref: str | Path,
    axes: tuple[tuple[str, float], ...],
    tracking_em: float,
    max_width: int,
    target_line_height: int,
    min_size: int = 36,
) -> tuple[list[Image.Image], float]:
    """Scale title font so all lines fit within `max_width` and `target_line_height`."""
    # Start near the editorial cap height target and binary/step-fit if needed
    size = float(target_line_height) * 1.18
    for _ in range(14):
        masks = [
            _render_tracked_line_mask_ss(line, font_ref, size, axes, tracking_em)[0]
            for line in lines
        ]
        widest = max(m.width for m in masks)
        tallest = max(m.height for m in masks)
        w_ratio = max_width / max(1, widest)
        h_ratio = target_line_height / max(1, tallest)
        scale = min(w_ratio, h_ratio)
        if 0.96 <= scale <= 1.03:
            return masks, size
        next_size = max(float(min_size), size * scale)
        if abs(next_size - size) < 0.75:
            return masks, size
        size = next_size
    masks = [
        _render_tracked_line_mask_ss(line, font_ref, size, axes, tracking_em)[0]
        for line in lines
    ]
    return masks, size


def _sample_deep_tint(img_rgb: np.ndarray) -> tuple[int, int, int]:
    """Sample a harmonious deep shadow tint from the darkest 6% of the painting."""
    lum = 0.299 * img_rgb[..., 0] + 0.587 * img_rgb[..., 1] + 0.114 * img_rgb[..., 2]
    thresh = float(np.percentile(lum, 6))
    dark_pixels = img_rgb[lum <= max(thresh, 18.0)]
    if dark_pixels.size == 0:
        return (14, 15, 22)
    med = np.median(dark_pixels, axis=0)
    # Deepen slightly so shadows always stay rich and authoritative
    return (
        int(np.clip(med[0] * 0.45, 6, 36)),
        int(np.clip(med[1] * 0.45, 6, 34)),
        int(np.clip(med[2] * 0.48, 8, 44)),
    )


def _apply_atmospheric_scrim(
    canvas: Image.Image,
    band_height_px: int,
    position: PositionMode,
    scrim_mode: ScrimMode,
    deep_tint: tuple[int, int, int],
    ink_rgb: tuple[int, int, int],
) -> Image.Image:
    """
    Apply a smooth, color-harmonized atmospheric gradient behind the text region
    so light editorial lettering stays effortlessly legible on bright or busy skies.
    """
    if scrim_mode == "none":
        return canvas

    # Skip dark scrim when using dark ink on a light background unless explicitly forced
    ink_lum = 0.299 * ink_rgb[0] + 0.587 * ink_rgb[1] + 0.114 * ink_rgb[2]
    if ink_lum < 110 and scrim_mode == "auto":
        return canvas

    w, h = canvas.size
    arr = np.asarray(canvas.convert("RGB"), dtype=np.float32)

    if position == "bottom-left":
        region = arr[max(0, h - band_height_px) : h, : int(w * 0.72)]
    elif position == "center":
        y0 = max(0, (h - band_height_px) // 2)
        region = arr[y0 : min(h, y0 + band_height_px), int(w * 0.1) : int(w * 0.9)]
    else:
        region = arr[: min(h, band_height_px), int(w * 0.1) : int(w * 0.9)]

    lum = 0.299 * region[..., 0] + 0.587 * region[..., 1] + 0.114 * region[..., 2]
    mean_lum = float(np.mean(lum)) / 255.0
    busyness = float(np.std(lum)) / 255.0

    if scrim_mode == "soft":
        peak_alpha = 0.28
    elif scrim_mode == "strong":
        peak_alpha = 0.54
    else:
        # Adaptive: minimal on deep night skies, stronger on bright snow/daylight or busy skies
        peak_alpha = float(np.clip(0.10 + 0.40 * mean_lum + 0.35 * busyness, 0.12, 0.52))

    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    if position == "top":
        grad_end = min(0.55, (band_height_px * 1.45) / max(1, h))
        t = np.clip(1.0 - yy / max(0.05, grad_end), 0.0, 1.0)
        alpha_map = (t ** 2.1) * peak_alpha
    elif position == "bottom-left":
        grad_end = min(0.55, (band_height_px * 1.55) / max(1, h))
        t = np.clip(1.0 - (1.0 - yy) / max(0.05, grad_end), 0.0, 1.0)
        alpha_map = (t ** 2.1) * peak_alpha
    else:
        # Gentle horizontal vignette band around vertical center
        dist = np.abs(yy - 0.5) / max(0.12, (band_height_px * 0.95) / max(1, h))
        t = np.clip(1.0 - dist, 0.0, 1.0)
        alpha_map = (t ** 2.0) * (peak_alpha * 0.85)

    scrim_rgba = np.zeros((h, w, 4), dtype=np.uint8)
    scrim_rgba[..., 0] = deep_tint[0]
    scrim_rgba[..., 1] = deep_tint[1]
    scrim_rgba[..., 2] = deep_tint[2]
    scrim_rgba[..., 3] = np.clip(alpha_map * 255.0, 0, 255).astype(np.uint8)
    return Image.alpha_composite(canvas, Image.fromarray(scrim_rgba, mode="RGBA"))


def _composite_editorial_mask(
    canvas: Image.Image,
    glyph_mask: Image.Image,
    ink_rgb: tuple[int, int, int],
    deep_tint: tuple[int, int, int],
    shadow_strength: float,
    rim_opacity: float,
    grain_amount: float,
) -> Image.Image:
    """
    Composite a full-canvas typography mask onto the painting with:
      1. Wide, soft ambient atmospheric drop shadow
      2. Tight contact shadow + subtle 1px dark rim for 320px thumbnail clarity
      3. Warm editorial ink with delicate canvas-print grain
    """
    w, h = canvas.size
    ink_lum = 0.299 * ink_rgb[0] + 0.587 * ink_rgb[1] + 0.114 * ink_rgb[2]
    is_light_ink = ink_lum >= 110

    shadow_rgb = deep_tint if is_light_ink else (248, 244, 236)

    # 1. Wide soft ambient drop shadow
    ambient_r = max(4, int(round(h * 0.015)))
    ambient_dy = max(2, int(round(h * 0.0045)))
    ambient_shifted = Image.new("L", (w, h), 0)
    ambient_shifted.paste(glyph_mask, (0, ambient_dy))
    ambient_blur = ambient_shifted.filter(ImageFilter.GaussianBlur(radius=ambient_r))
    ambient_a = np.asarray(ambient_blur, dtype=np.float32) * (0.62 * shadow_strength)

    # 2. Tight contact shadow + crisp rim for small mobile/sidebar YouTube cards
    contact_r = max(1.5, h * 0.0028)
    contact_dy = max(1, int(round(h * 0.0018)))
    contact_shifted = Image.new("L", (w, h), 0)
    contact_shifted.paste(glyph_mask, (0, contact_dy))
    contact_blur = contact_shifted.filter(ImageFilter.GaussianBlur(radius=contact_r))
    contact_a = np.asarray(contact_blur, dtype=np.float32) * (0.58 * shadow_strength)

    rim_dilated = glyph_mask.filter(ImageFilter.MaxFilter(size=3))
    rim_a = np.asarray(rim_dilated, dtype=np.float32) * rim_opacity

    # Combine shadow layers smoothly (screen-like alpha union)
    a1 = np.clip(ambient_a / 255.0, 0.0, 1.0)
    a2 = np.clip(contact_a / 255.0, 0.0, 1.0)
    a3 = np.clip(rim_a / 255.0, 0.0, 1.0)
    shadow_alpha = 1.0 - (1.0 - a1) * (1.0 - a2) * (1.0 - a3)

    shadow_layer = np.zeros((h, w, 4), dtype=np.uint8)
    shadow_layer[..., 0] = shadow_rgb[0]
    shadow_layer[..., 1] = shadow_rgb[1]
    shadow_layer[..., 2] = shadow_rgb[2]
    shadow_layer[..., 3] = np.clip(shadow_alpha * 255.0, 0, 255).astype(np.uint8)
    out = Image.alpha_composite(canvas, Image.fromarray(shadow_layer, mode="RGBA"))

    # 3. Warm editorial ink fill with subtle seeded printed-paper grain
    rng = np.random.default_rng(2027)
    if grain_amount > 0:
        grain = rng.normal(1.0, grain_amount, size=(h, w, 1)).astype(np.float32)
    else:
        grain = np.ones((h, w, 1), dtype=np.float32)

    ink_layer = np.zeros((h, w, 4), dtype=np.uint8)
    ink_layer[..., 0] = np.clip(ink_rgb[0] * grain[..., 0], 0, 255).astype(np.uint8)
    ink_layer[..., 1] = np.clip(ink_rgb[1] * grain[..., 0], 0, 255).astype(np.uint8)
    ink_layer[..., 2] = np.clip(ink_rgb[2] * grain[..., 0], 0, 255).astype(np.uint8)
    ink_layer[..., 3] = np.asarray(glyph_mask, dtype=np.uint8)
    return Image.alpha_composite(out, Image.fromarray(ink_layer, mode="RGBA"))


def _load_source_image(
    source_path: Path,
    width: int,
    height: int,
    timestamp_sec: float = 0.5,
) -> Image.Image:
    """Load and resize a painting image or extracted video frame to RGBA."""
    if not source_path.exists():
        raise FileNotFoundError(f"Thumbnail source not found: {source_path}")

    if source_path.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm"):
        tmp_frame = source_path.parent / f".thumb_frame_{source_path.stem}.png"
        cmd = [
            "ffmpeg",
            "-y",
            "-ss",
            f"{max(0.0, timestamp_sec):.3f}",
            "-i",
            str(source_path),
            "-frames:v",
            "1",
            str(tmp_frame),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0 or not tmp_frame.exists():
            raise RuntimeError(f"Thumbnail frame extraction failed:\n{res.stderr[-400:]}")
        try:
            img = Image.open(tmp_frame).convert("RGBA")
        finally:
            tmp_frame.unlink(missing_ok=True)
    else:
        img = Image.open(source_path).convert("RGBA")

    if img.size != (width, height):
        # Center-crop to target aspect ratio if needed so paintings never stretch
        src_w, src_h = img.size
        target_aspect = width / height
        src_aspect = src_w / src_h
        if abs(src_aspect - target_aspect) > 0.01:
            if src_aspect > target_aspect:
                new_w = int(round(src_h * target_aspect))
                x0 = (src_w - new_w) // 2
                img = img.crop((x0, 0, x0 + new_w, src_h))
            else:
                new_h = int(round(src_w / target_aspect))
                y0 = (src_h - new_h) // 2
                img = img.crop((0, y0, src_w, y0 + new_h))
        img = img.resize((width, height), Image.Resampling.LANCZOS)
    return img


def render_editorial_thumbnail(
    source_path: Path,
    title: str,
    *,
    eyebrow: str | None = None,
    preset: str = DEFAULT_PRESET,
    font_path: Path | None = None,
    ink_color: str | None = None,
    position: PositionMode = "top",
    scrim: ScrimMode = "auto",
    case: CaseMode = "preset",
    tracking: float | None = None,
    scale: float = 1.0,
    eyebrow_rules: bool | None = None,
    width: int = 1920,
    height: int = 1080,
    timestamp_sec: float = 0.5,
    frame_png: Path | None = None,
    slim_frame: bool = False,
    border_ratio: float = 0.03,
) -> Image.Image:
    """
    Render an editorial magazine-cover / travel-poster YouTube thumbnail and
    return the finished RGB PIL Image.
    """
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Thumbnail title must not be empty.")
    if scale <= 0.2 or scale > 2.5:
        raise ValueError(f"Thumbnail scale must be between 0.2 and 2.5 (got {scale}).")

    spec = get_preset(preset)
    ink_rgb = parse_ink_color(ink_color if ink_color else spec.default_ink)
    title_tracking = spec.title_tracking if tracking is None else float(tracking)
    use_rules = spec.eyebrow_rules if eyebrow_rules is None else eyebrow_rules

    canvas = _load_source_image(source_path, width=width, height=height, timestamp_sec=timestamp_sec)
    rgb_arr = np.asarray(canvas.convert("RGB"), dtype=np.float32)
    deep_tint = _sample_deep_tint(rgb_arr)

    # Reserve extra margin if a slim gilded frame will be applied
    frame_inset = int(round(min(width, height) * border_ratio)) if (slim_frame or frame_png) else 0
    usable_w = width - 2 * frame_inset
    usable_h = height - 2 * frame_inset

    # Support explicit multi-line titles (via "\n" or literal "\\n")
    raw_lines = [ln.strip() for ln in clean_title.replace("\\n", "\n").splitlines() if ln.strip()]
    title_lines = [_apply_case(ln, spec.uppercase_title, case) for ln in raw_lines]

    title_font_ref: str | Path = font_path if font_path else spec.title_font
    title_axes = () if font_path else spec.title_axes

    max_title_w = int(round(usable_w * spec.max_title_width_ratio))
    # Slightly reduce per-line height when stacking 2+ title lines
    multi_factor = 0.80 if len(title_lines) > 1 else 1.0
    target_line_h = int(round(usable_h * spec.max_title_height_ratio * multi_factor * scale))

    title_masks, fitted_title_size = _fit_title_masks(
        title_lines,
        font_ref=title_font_ref,
        axes=title_axes,
        tracking_em=title_tracking,
        max_width=max_title_w,
        target_line_height=target_line_h,
    )

    line_gap = max(8, int(round(fitted_title_size * 0.22)))
    title_block_h = sum(m.height for m in title_masks) + line_gap * max(0, len(title_masks) - 1)
    title_block_w = max(m.width for m in title_masks)

    # Optional eyebrow line (e.g., "THE", "WINTER IN", "EVENING IN")
    eyebrow_mask: Image.Image | None = None
    eyebrow_gap = 0
    if eyebrow and eyebrow.strip():
        eyebrow_text = eyebrow.strip().upper()
        eyebrow_size = max(22.0, min(fitted_title_size * 0.34, usable_h * 0.045 * scale))
        eyebrow_mask, _ = _render_tracked_line_mask_ss(
            eyebrow_text,
            font_ref=spec.eyebrow_font,
            size_px=eyebrow_size,
            axes=spec.eyebrow_axes,
            tracking_em=spec.eyebrow_tracking,
        )
        max_eb_w = int(round(usable_w * 0.65))
        if eyebrow_mask.width > max_eb_w:
            eb_scale = max_eb_w / eyebrow_mask.width
            eyebrow_mask = eyebrow_mask.resize(
                (max(1, int(round(eyebrow_mask.width * eb_scale))), max(1, int(round(eyebrow_mask.height * eb_scale)))),
                Image.Resampling.LANCZOS,
            )
        eyebrow_gap = max(10, int(round(eyebrow_mask.height * 0.52)))

    total_block_h = title_block_h + ((eyebrow_mask.height + eyebrow_gap) if eyebrow_mask else 0)

    # Compute block anchor coordinates
    if position == "top":
        top_margin = frame_inset + int(round(usable_h * spec.top_margin_ratio))
        start_y = top_margin
        align = "center"
        left_x = frame_inset + int(round(usable_w * 0.06))
    elif position == "bottom-left":
        bottom_margin = frame_inset + int(round(usable_h * 0.07))
        start_y = max(frame_inset + 20, height - bottom_margin - total_block_h)
        align = "left"
        left_x = frame_inset + int(round(usable_w * 0.055))
    else:  # center
        start_y = max(frame_inset + 20, (height - total_block_h) // 2)
        align = "center"
        left_x = frame_inset + int(round(usable_w * 0.06))

    # Build full-canvas typography alpha mask
    full_mask = Image.new("L", (width, height), 0)
    mask_draw = ImageDraw.Draw(full_mask)
    cursor_y = start_y

    if eyebrow_mask is not None:
        if align == "center":
            eb_x = (width - eyebrow_mask.width) // 2
        else:
            eb_x = left_x
        full_mask.paste(eyebrow_mask, (eb_x, cursor_y), eyebrow_mask)

        if use_rules and align == "center":
            rule_h = max(1, int(round(height * 0.0022)))
            rule_gap = max(14, int(round(eyebrow_mask.height * 0.75)))
            desired_rule_w = max(24, min(int(round(title_block_w * 0.22)), int(round(width * 0.09))))
            rule_y = cursor_y + eyebrow_mask.height // 2 - rule_h // 2
            left_end = eb_x - rule_gap
            left_start = max(frame_inset + 32, left_end - desired_rule_w)
            right_start = eb_x + eyebrow_mask.width + rule_gap
            right_end = min(width - frame_inset - 32, right_start + desired_rule_w)
            if left_end - left_start >= 16:
                mask_draw.rectangle([left_start, rule_y, left_end, rule_y + rule_h - 1], fill=215)
            if right_end - right_start >= 16:
                mask_draw.rectangle([right_start, rule_y, right_end, rule_y + rule_h - 1], fill=215)

        cursor_y += eyebrow_mask.height + eyebrow_gap

    for mask in title_masks:
        tx = (width - mask.width) // 2 if align == "center" else left_x
        full_mask.paste(mask, (tx, cursor_y), mask)
        cursor_y += mask.height + line_gap

    # Apply adaptive atmospheric sky scrim, then composite the typography mask
    scrim_band = (start_y + total_block_h) if position == "top" else (
        (height - start_y) if position == "bottom-left" else total_block_h
    )
    canvas = _apply_atmospheric_scrim(
        canvas,
        band_height_px=max(int(height * 0.20), scrim_band + int(height * 0.05)),
        position=position,
        scrim_mode=scrim,
        deep_tint=deep_tint,
        ink_rgb=ink_rgb,
    )
    canvas = _composite_editorial_mask(
        canvas,
        glyph_mask=full_mask,
        ink_rgb=ink_rgb,
        deep_tint=deep_tint,
        shadow_strength=spec.shadow_strength,
        rim_opacity=spec.rim_opacity,
        grain_amount=spec.grain_amount,
    )

    # Optional slim gilded frame overlay
    if frame_png and frame_png.exists():
        overlay = Image.open(frame_png).convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)
        canvas = Image.alpha_composite(canvas, overlay)
    elif slim_frame:
        tmp_frm = source_path.parent / f".thumb_slim_frame_{width}x{height}.png"
        try:
            create_slim_gilded_frame_png(tmp_frm, width=width, height=height, border_ratio=border_ratio)
            overlay = Image.open(tmp_frm).convert("RGBA")
            canvas = Image.alpha_composite(canvas, overlay)
        finally:
            tmp_frm.unlink(missing_ok=True)

    return canvas.convert("RGB")


def save_thumbnail_image(
    img: Image.Image,
    output_path: Path,
    *,
    jpeg_quality: int = 94,
    max_bytes: int = MAX_YOUTUBE_THUMBNAIL_BYTES,
) -> Path:
    """
    Save a thumbnail to JPEG (preferred for YouTube < 2 MiB limit) or PNG.
    For JPEG, automatically steps down quality only if needed to stay under `max_bytes`.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = output_path.suffix.lower()
    rgb = img.convert("RGB")

    if suffix in (".jpg", ".jpeg"):
        quality = jpeg_quality
        while quality >= 72:
            rgb.save(
                output_path,
                format="JPEG",
                quality=quality,
                subsampling=0 if quality >= 88 else 1,
                optimize=True,
                progressive=True,
            )
            if output_path.stat().st_size <= max_bytes:
                return output_path
            quality -= 4
        return output_path

    rgb.save(output_path, format="PNG", optimize=True)
    return output_path


def create_editorial_thumbnail(
    source_path: Path,
    output_path: Path,
    title: str,
    *,
    eyebrow: str | None = None,
    preset: str = DEFAULT_PRESET,
    font_path: Path | None = None,
    ink_color: str | None = None,
    position: PositionMode = "top",
    scrim: ScrimMode = "auto",
    case: CaseMode = "preset",
    tracking: float | None = None,
    scale: float = 1.0,
    eyebrow_rules: bool | None = None,
    width: int = 1920,
    height: int = 1080,
    timestamp_sec: float = 0.5,
    frame_png: Path | None = None,
    slim_frame: bool = False,
    border_ratio: float = 0.03,
) -> Path:
    """Render and save a YouTube-ready editorial thumbnail image."""
    img = render_editorial_thumbnail(
        source_path,
        title,
        eyebrow=eyebrow,
        preset=preset,
        font_path=font_path,
        ink_color=ink_color,
        position=position,
        scrim=scrim,
        case=case,
        tracking=tracking,
        scale=scale,
        eyebrow_rules=eyebrow_rules,
        width=width,
        height=height,
        timestamp_sec=timestamp_sec,
        frame_png=frame_png,
        slim_frame=slim_frame,
        border_ratio=border_ratio,
    )
    return save_thumbnail_image(img, output_path)


def render_preset_comparison_sheet(
    source_path: Path,
    output_path: Path,
    title: str,
    *,
    eyebrow: str | None = None,
    presets: list[str] | None = None,
    ink_color: str | None = None,
    position: PositionMode = "top",
    scrim: ScrimMode = "auto",
    case: CaseMode = "preset",
    scale: float = 1.0,
    timestamp_sec: float = 0.5,
    tile_width: int = 640,
    tile_height: int = 360,
) -> Path:
    """
    Render a labeled 3-column contact sheet comparing multiple typography presets
    on the same artwork so the owner can pick the best vibe at a glance ($0).
    """
    names = presets if presets else list(THUMBNAIL_PRESETS.keys())
    cols = min(3, max(1, len(names)))
    rows = math.ceil(len(names) / cols)
    label_h = 34
    pad = 14
    cell_w = tile_width
    cell_h = tile_height + label_h

    sheet_w = cols * cell_w + (cols + 1) * pad
    sheet_h = rows * cell_h + (rows + 1) * pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (20, 20, 24))
    draw = ImageDraw.Draw(sheet)
    label_font = _load_font("TenorSans-Regular.ttf", 18)

    for idx, name in enumerate(names):
        spec = get_preset(name)
        thumb = render_editorial_thumbnail(
            source_path,
            title,
            eyebrow=eyebrow,
            preset=name,
            ink_color=ink_color,
            position=position,
            scrim=scrim,
            case=case,
            scale=scale,
            width=1280,
            height=720,
            timestamp_sec=timestamp_sec,
        ).resize((tile_width, tile_height), Image.Resampling.LANCZOS)

        r_idx, c_idx = divmod(idx, cols)
        x = pad + c_idx * (cell_w + pad)
        y = pad + r_idx * (cell_h + pad)
        sheet.paste(thumb, (x, y))
        caption = f"{spec.name}  —  {spec.label}"
        draw.text((x + 6, y + tile_height + 7), caption, fill=(235, 230, 220), font=label_font)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.suffix.lower() in (".jpg", ".jpeg"):
        sheet.save(output_path, format="JPEG", quality=92, optimize=True)
    else:
        sheet.save(output_path, format="PNG", optimize=True)
    return output_path
