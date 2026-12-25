"""Transparent RGBA asset extraction via border-flood-fill chroma keying & despill."""

from __future__ import annotations

from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def extract_transparent_asset(
    input_path: Path,
    output_png: Path | None = None,
    flip_x: bool = False,
    green_thresh: float = 55.0,
) -> Image.Image:
    """
    Extract a reusable painterly subject (character, house, or prop) from a solid
    #00FF00 chroma-key backdrop into a cropped transparent RGBA PNG.

    Uses 2x-downsampled border flood-fill so interior greens (pine foliage, wreaths,
    emerald coats) remain intact while exterior green spill is cleanly removed.
    """
    img = Image.open(input_path).convert("RGB")
    if flip_x:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    arr = np.asarray(img, dtype=np.float32)
    h, w, _ = arr.shape
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    max_rb = np.maximum(r, b)
    green_excess = g - max_rb

    cand_bg = (green_excess > green_thresh) & (g > 110.0)

    # 2x-downsampled border BFS to identify exterior chroma backdrop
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
        if small_cand[dh - 1, x] and not s_vis[dh - 1, x]:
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
    bg_zone = ext_near | neon_hole

    bg_strength = np.clip((green_excess - (green_thresh - 25.0)) / 50.0, 0.0, 1.0) * np.clip(
        (g - 85.0) / 55.0, 0.0, 1.0
    )
    alpha = np.where(bg_zone, 1.0 - bg_strength, 1.0).astype(np.float32)

    a_u8 = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    a_eroded = np.asarray(Image.fromarray(a_u8).filter(ImageFilter.MinFilter(3)), dtype=np.float32) / 255.0
    edge = (alpha > 0.02) & (alpha < 0.98)
    alpha = np.where(edge, np.minimum(alpha, a_eroded * 0.7 + alpha * 0.3), alpha)

    arr_clean = arr.copy()
    despill_mask = bg_zone & (green_excess > 0)
    arr_clean[..., 1] = np.where(
        despill_mask, np.minimum(arr_clean[..., 1], max_rb * 1.01), arr_clean[..., 1]
    )

    ys, xs = np.where(alpha > 0.15)
    if len(xs) == 0:
        raise ValueError(f"Transparent extraction produced an empty asset for {input_path}")

    y0, y1 = max(0, int(ys.min()) - 2), min(h, int(ys.max()) + 3)
    x0, x1 = max(0, int(xs.min()) - 2), min(w, int(xs.max()) + 3)

    crop_rgb = arr_clean[y0:y1, x0:x1]
    crop_a = alpha[y0:y1, x0:x1]
    rgba = np.zeros((crop_a.shape[0], crop_a.shape[1], 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(crop_rgb, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(crop_a * 255.0, 0, 255).astype(np.uint8)
    result = Image.fromarray(rgba, mode="RGBA")

    if output_png is not None:
        output_png.parent.mkdir(parents=True, exist_ok=True)
        result.save(output_png, format="PNG")
    return result
