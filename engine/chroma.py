"""Border-flood-fill chroma-key extraction & despill for painterly vehicle, walker, and frame assets."""

from __future__ import annotations

from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def extract_chroma_rgba(
    path: Path,
    flip_x: bool = False,
    despill_windshield: bool = False,
    green_thresh: float = 55.0,
) -> Image.Image:
    """
    Extract an impasto vehicle or walker sprite from a pure #00FF00 chroma-key backdrop.
    Uses 2x-downsampled border flood-fill so interior dark green paint / pine wreaths stay intact,
    and optionally tints stray interior windshield green into cozy warm dark-amber glass.
    """
    img = Image.open(path).convert("RGB")
    if flip_x:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    arr = np.asarray(img, dtype=np.float32)
    h, w, _ = arr.shape
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    max_rb = np.maximum(r, b)
    green_excess = g - max_rb

    cand_bg = (green_excess > green_thresh) & (g > 110.0)

    # Fast 2x-downsampled border BFS to identify exterior chroma backdrop
    dh, dw = max(1, h // 2), max(1, w // 2)
    small_cand = (
        np.asarray(
            Image.fromarray((cand_bg.astype(np.uint8) * 255), mode="L").resize(
                (dw, dh), Image.Resampling.NEAREST
            )
        )
        > 127
    )
    s_vis = np.zeros((dh, dw), dtype=bool)
    sq: deque[tuple[int, int]] = deque()
    for x in range(dw):
        if small_cand[0, x]:
            s_vis[0, x] = True
            sq.append((0, x))
        if small_cand[dh - 1, x]:
            s_vis[dh - 1, x] = True
            sq.append((dh - 1, x))
    for y in range(dh):
        if small_cand[y, 0] and not s_vis[y, 0]:
            s_vis[y, 0] = True
            sq.append((y, 0))
        if small_cand[y, dw - 1] and not s_vis[y, dw - 1]:
            s_vis[y, dw - 1] = True
            sq.append((y, dw - 1))

    while sq:
        cy, cx = sq.popleft()
        if cy > 0 and small_cand[cy - 1, cx] and not s_vis[cy - 1, cx]:
            s_vis[cy - 1, cx] = True
            sq.append((cy - 1, cx))
        if cy + 1 < dh and small_cand[cy + 1, cx] and not s_vis[cy + 1, cx]:
            s_vis[cy + 1, cx] = True
            sq.append((cy + 1, cx))
        if cx > 0 and small_cand[cy, cx - 1] and not s_vis[cy, cx - 1]:
            s_vis[cy, cx - 1] = True
            sq.append((cy, cx - 1))
        if cx + 1 < dw and small_cand[cy, cx + 1] and not s_vis[cy, cx + 1]:
            s_vis[cy, cx + 1] = True
            sq.append((cy, cx + 1))

    ext_img = Image.fromarray((s_vis.astype(np.uint8) * 255), mode="L").resize(
        (w, h), Image.Resampling.NEAREST
    )
    ext_near = np.asarray(ext_img.filter(ImageFilter.MaxFilter(9)), dtype=np.uint8) > 127
    neon_hole = (green_excess > 135.0) & (g > 200.0) & (r < 85.0) & (b < 85.0)

    arr_clean = arr.copy()
    if despill_windshield:
        inside_neon = (~ext_near) & (green_excess > 55.0) & (g > 135.0)
        arr_clean[inside_neon] = np.array([75.0, 58.0, 42.0], dtype=np.float32)
        bg_zone = ext_near
    else:
        bg_zone = ext_near | neon_hole

    bg_strength = np.clip((green_excess - (green_thresh - 25.0)) / 50.0, 0.0, 1.0) * np.clip(
        (g - 85.0) / 55.0, 0.0, 1.0
    )
    alpha = np.where(bg_zone, 1.0 - bg_strength, 1.0).astype(np.float32)

    a_u8 = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    a_eroded = np.asarray(Image.fromarray(a_u8).filter(ImageFilter.MinFilter(3)), dtype=np.float32) / 255.0
    edge = (alpha > 0.02) & (alpha < 0.98)
    alpha = np.where(edge, np.minimum(alpha, a_eroded * 0.7 + alpha * 0.3), alpha)

    despill_mask = bg_zone & (green_excess > 0)
    arr_clean[..., 1] = np.where(despill_mask, np.minimum(arr_clean[..., 1], max_rb * 1.01), arr_clean[..., 1])

    ys, xs = np.where(alpha > 0.15)
    if len(xs) == 0:
        raise ValueError(f"Chroma-key extraction produced an empty sprite for {path}")

    y0, y1 = max(0, int(ys.min()) - 2), min(h, int(ys.max()) + 3)
    x0, x1 = max(0, int(xs.min()) - 2), min(w, int(xs.max()) + 3)

    crop_rgb = arr_clean[y0:y1, x0:x1]
    crop_a = alpha[y0:y1, x0:x1]
    rgba = np.zeros((crop_a.shape[0], crop_a.shape[1], 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(crop_rgb, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(crop_a * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(rgba, mode="RGBA")


def prepare_slim_frame(
    frame_path: Path, out_w: int, out_h: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Extract a slim picture frame overlay + asymmetric gallery inner drop shadow.
    Supports transparent RGBA PNGs, #00FF00 green-screen interiors, and solid white cutouts.
    Returns (frame_rgb_f32, frame_alpha_f32, inner_shadow_f32).
    """
    raw = Image.open(frame_path)
    has_alpha = raw.mode in ("RGBA", "LA") or "transparency" in raw.info
    rgba_img = raw.convert("RGBA").resize((out_w, out_h), Image.Resampling.LANCZOS)
    rgba = np.asarray(rgba_img, dtype=np.float32)
    arr = rgba[..., :3]
    src_alpha = rgba[..., 3] / 255.0
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    green_excess = g - np.maximum(r, b)
    is_green = (green_excess > 35.0) & (g > 90.0)
    is_trans = has_alpha & (src_alpha < 0.25)
    is_white = (r > 240.0) & (g > 240.0) & (b > 240.0)

    if np.any(is_trans):
        cutout_mode = "alpha"
        ys, xs = np.where(is_trans)
    elif np.any(is_green):
        cutout_mode = "green"
        ys, xs = np.where(is_green)
    elif np.any(is_white):
        cutout_mode = "white"
        ys, xs = np.where(is_white)
    else:
        raise ValueError(f"Could not detect transparent, green, or white interior cutout in frame {frame_path}")

    x0, x1 = int(np.percentile(xs, 0.2)), int(np.percentile(xs, 99.8))
    y0, y1 = int(np.percentile(ys, 0.2)), int(np.percentile(ys, 99.8))

    arr_clean = arr.copy()
    if cutout_mode == "alpha":
        alpha = src_alpha.copy()
    elif cutout_mode == "green":
        alpha = np.ones((out_h, out_w), dtype=np.float32)
        key_strength = np.clip((green_excess - 16.0) / 42.0, 0.0, 1.0)
        pad = max(6, int(out_w * 0.004))
        interior = np.zeros((out_h, out_w), dtype=bool)
        interior[max(0, y0 - pad):min(out_h, y1 + pad), max(0, x0 - pad):min(out_w, x1 + pad)] = True
        alpha[interior] = 1.0 - key_strength[interior]
        alpha[y0 + 2:y1 - 2, x0 + 2:x1 - 2] = 0.0
        max_rb = np.maximum(r, b)
        arr_clean[..., 1] = np.where(interior & (green_excess > 0), np.minimum(g, max_rb * 1.01), g)
    else:
        alpha = np.ones((out_h, out_w), dtype=np.float32)
        min_rgb = np.minimum(np.minimum(r, g), b)
        key_strength = np.clip((min_rgb - 215.0) / 35.0, 0.0, 1.0)
        pad = max(4, int(out_w * 0.003))
        interior = np.zeros((out_h, out_w), dtype=bool)
        interior[max(0, y0 - pad):min(out_h, y1 + pad), max(0, x0 - pad):min(out_w, x1 + pad)] = True
        alpha[interior] = 1.0 - key_strength[interior]
        alpha[y0 + 2:y1 - 2, x0 + 2:x1 - 2] = 0.0

    shadow_mask = np.full((out_h, out_w), 255, dtype=np.uint8)
    shadow_mask[y0:y1, x0:x1] = 0
    blur_r = max(8, int(out_w * 0.008))
    sb = np.asarray(
        Image.fromarray(shadow_mask, mode="L").filter(ImageFilter.GaussianBlur(radius=blur_r)),
        dtype=np.float32,
    ) / 255.0
    sx, sy = max(3, int(out_w * 0.0025)), max(5, int(out_h * 0.0055))
    shifted = np.zeros_like(sb)
    shifted[sy:, sx:] = sb[:-sy, :-sx]
    inner_shadow = np.clip(sb * 0.40 + shifted * 0.50, 0.0, 1.0) * (1.0 - alpha)
    return arr_clean, alpha, inner_shadow
