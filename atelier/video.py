"""
FFmpeg & Pillow video utilities for Atelier:
  - Soft-crossfade seamless loop builder
  - Optional ~3% slim gilded picture frame overlay (with gallery inner drop shadow)
  - Sample frame extraction + contact sheet for visual quality inspection
  - YouTube thumbnail PNG export
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from atelier.audio import probe_duration


def build_crossfade_loop(
    input_mp4: Path,
    output_mp4: Path,
    crossfade_sec: float = 1.5,
) -> Path:
    """
    Convert a locked-camera clip into a seamless loop by crossfading its final
    `crossfade_sec` seconds into its opening `crossfade_sec` seconds.
    """
    dur = probe_duration(input_mp4)
    if crossfade_sec <= 0 or crossfade_sec * 2.2 >= dur:
        raise ValueError(
            f"crossfade_sec ({crossfade_sec}s) must be > 0 and < {dur / 2.2:.2f}s for a {dur:.2f}s clip."
        )

    body_dur = dur - crossfade_sec
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    fc = (
        f"[0:v]split=2[main][tail];"
        f"[main]trim=start={crossfade_sec:.3f}:end={dur:.3f},setpts=PTS-STARTPTS[v_main];"
        f"[tail]trim=start=0:end={crossfade_sec:.3f},setpts=PTS-STARTPTS[v_head];"
        f"[v_main][v_head]xfade=transition=fade:duration={crossfade_sec:.3f}:offset={body_dur - crossfade_sec:.3f},format=yuv420p[vout]"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_mp4),
        "-filter_complex",
        fc,
        "-map",
        "[vout]",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "17",
        "-movflags",
        "+faststart",
        str(output_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Crossfade loop build failed:\n{res.stderr[-800:]}")
    return output_mp4


def create_slim_gilded_frame_png(
    out_png: Path,
    width: int = 1920,
    height: int = 1080,
    border_ratio: float = 0.03,
) -> Path:
    """
    Generate a clean ~3% slim antique gilded frame RGBA PNG with subtle beveled
    gold moulding and an asymmetric inner gallery drop shadow.
    """
    border_px = max(12, int(round(min(width, height) * border_ratio)))
    x0, y0 = border_px, border_px
    x1, y1 = width - border_px, height - border_px

    yy, xx = np.mgrid[0:height, 0:width]
    in_interior = (xx >= x0) & (xx < x1) & (yy >= y0) & (yy < y1)

    # Distance from outer edge and inner rabbet edge for subtle 3D gold bevel profile
    d_outer = np.minimum(np.minimum(xx, width - 1 - xx), np.minimum(yy, height - 1 - yy))
    d_inner = np.minimum(np.minimum(xx - x0, x1 - 1 - xx), np.minimum(yy - y0, y1 - 1 - yy))
    t = np.clip(d_outer / max(1.0, float(border_px)), 0.0, 1.0)

    # Smooth antique brass/gold moulding luminance profile (subtle specular ridge + dark rabbet lip)
    ridge = np.sin(t * math.pi)
    inner_lip = np.exp(-((np.clip(t - 0.88, -1.0, 1.0)) ** 2) / 0.004)
    # Gentle directional gallery lighting from top-left
    light_grad = 0.90 + 0.14 * (1.0 - (xx / width) * 0.5 - (yy / height) * 0.5)
    shade = (0.48 + 0.44 * ridge + 0.16 * inner_lip) * light_grad

    # Subtle brushed patina texture
    rng = np.random.default_rng(42)
    grain = rng.normal(0.0, 0.015, size=(height, width)).astype(np.float32)
    shade = np.clip(shade + grain, 0.22, 1.15)

    # Warm antique gold base RGB (188, 152, 86)
    r = np.clip(188.0 * shade, 0, 255)
    g = np.clip(152.0 * shade, 0, 255)
    b = np.clip(86.0 * shade, 0, 255)

    rgba = np.zeros((height, width, 4), dtype=np.float32)
    rgba[..., 0] = r
    rgba[..., 1] = g
    rgba[..., 2] = b
    rgba[..., 3] = np.where(in_interior, 0.0, 255.0)

    # Asymmetric gallery inner drop shadow cast onto the painting canvas
    shadow_src = np.where(in_interior, 0, 255).astype(np.uint8)
    blur_r = max(6, int(width * 0.007))
    sb = (
        np.asarray(
            Image.fromarray(shadow_src, mode="L").filter(ImageFilter.GaussianBlur(radius=blur_r)),
            dtype=np.float32,
        )
        / 255.0
    )
    sx, sy = max(2, int(width * 0.002)), max(4, int(height * 0.0045))
    shifted = np.zeros_like(sb)
    shifted[sy:, sx:] = sb[:-sy, :-sx]
    shadow_alpha = np.clip(sb * 0.35 + shifted * 0.45, 0.0, 0.65) * in_interior.astype(np.float32)

    # Blend dark warm shadow into interior transparent region
    rgba[..., 0] = np.where(in_interior, 18.0, rgba[..., 0])
    rgba[..., 1] = np.where(in_interior, 14.0, rgba[..., 1])
    rgba[..., 2] = np.where(in_interior, 10.0, rgba[..., 2])
    rgba[..., 3] = np.where(in_interior, shadow_alpha * 255.0, rgba[..., 3])

    out_png.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), mode="RGBA").save(out_png, format="PNG")
    return out_png


def apply_slim_frame(
    input_mp4: Path,
    output_mp4: Path,
    frame_png: Path | None = None,
    border_ratio: float = 0.03,
) -> Path:
    """
    Overlay an optional ~3% slim gilded frame onto a video loop once before instant stream-copy muxing.
    If `frame_png` is not supplied, generates a clean procedural antique gilded frame matching the video resolution.
    """
    # Probe video dimensions
    dims = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "csv=p=0:s=x",
            str(input_mp4),
        ],
        text=True,
    ).strip()
    w_str, h_str = dims.split("x")
    width, height = int(w_str), int(h_str)

    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    generated_frame: Path | None = None
    if frame_png is None:
        generated_frame = output_mp4.parent / f".slim_frame_{width}x{height}.png"
        frame_png = create_slim_gilded_frame_png(
            generated_frame, width=width, height=height, border_ratio=border_ratio
        )

    fc = f"[1:v]scale={width}:{height}[frm];[0:v][frm]overlay=0:0:format=auto,format=yuv420p[vout]"
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_mp4),
        "-i",
        str(frame_png),
        "-filter_complex",
        fc,
        "-map",
        "[vout]",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "17",
        "-movflags",
        "+faststart",
        str(output_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if generated_frame and generated_frame.exists():
        generated_frame.unlink(missing_ok=True)
    if res.returncode != 0:
        raise RuntimeError(f"Slim frame overlay failed:\n{res.stderr[-800:]}")
    return output_mp4


def inspect_frames(
    video_mp4: Path,
    out_dir: Path,
    num_frames: int = 6,
) -> tuple[list[Path], Path]:
    """
    Extract evenly-spaced sample frames (always including start and near-end frames
    for loop-seam verification) and assemble a contact sheet PNG for visual inspection.
    """
    dur = probe_duration(video_mp4)
    out_dir.mkdir(parents=True, exist_ok=True)
    count = max(2, num_frames)
    end_t = max(0.0, dur - 0.08)
    timestamps = [end_t * (i / (count - 1)) for i in range(count)]

    frame_paths: list[Path] = []
    for idx, ts in enumerate(timestamps, start=1):
        out_png = out_dir / f"frame_{idx:02d}_{ts:.2f}s.png"
        cmd = [
            "ffmpeg",
            "-y",
            "-ss",
            f"{ts:.3f}",
            "-i",
            str(video_mp4),
            "-frames:v",
            "1",
            str(out_png),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0 or not out_png.exists():
            raise RuntimeError(f"Frame extraction failed at {ts:.2f}s:\n{res.stderr[-400:]}")
        frame_paths.append(out_png)

    # Assemble 3-column contact sheet for fast visual inspection
    cols = min(3, count)
    rows = math.ceil(count / cols)
    thumb_w, thumb_h = 640, 360
    sheet = Image.new("RGB", (cols * thumb_w, rows * thumb_h), (18, 18, 18))
    for idx, fp in enumerate(frame_paths):
        im = Image.open(fp).convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        r_idx, c_idx = divmod(idx, cols)
        sheet.paste(im, (c_idx * thumb_w, r_idx * thumb_h))

    contact_sheet = out_dir / "contact_sheet.png"
    sheet.save(contact_sheet, format="PNG")
    return frame_paths, contact_sheet


def inspect_painting(
    image_path: Path,
    out_dir: Path,
    crop_width: int = 1200,
    crop_height: int = 900,
) -> dict[str, object]:
    """
    Cut four 100% native-pixel crops (~15x11 inch physical patches on an 85-inch TV)
    plus a 2x2 full-pixel sheet to inspect brush/pen stroke scale and surface texture.
    """
    if not image_path.exists():
        raise FileNotFoundError(f"Painting not found: {image_path}")
    out_dir.mkdir(parents=True, exist_ok=True)

    with Image.open(image_path) as raw_im:
        im = raw_im.convert("RGB")
        w, h = im.size
        cw = min(crop_width, w)
        ch = min(crop_height, h)

        def _box(cx_frac: float, cy_frac: float) -> tuple[int, int, int, int]:
            x0 = max(0, min(w - cw, int(round(w * cx_frac - cw / 2))))
            y0 = max(0, min(h - ch, int(round(h * cy_frac - ch / 2))))
            return (x0, y0, x0 + cw, y0 + ch)

        regions = [
            ("crop_01_sky_upper.png", (0.50, 0.22)),
            ("crop_02_mid_left.png", (0.24, 0.55)),
            ("crop_03_mid_right.png", (0.76, 0.55)),
            ("crop_04_foreground.png", (0.50, 0.80)),
        ]

        crop_paths: list[Path] = []
        gap = 16
        sheet = Image.new("RGB", (cw * 2 + gap, ch * 2 + gap), (24, 24, 24))
        for idx, (fname, (cx, cy)) in enumerate(regions):
            crop = im.crop(_box(cx, cy))
            cp = out_dir / fname
            crop.save(cp, format="PNG")
            crop_paths.append(cp)
            r_idx, c_idx = divmod(idx, 2)
            sheet.paste(crop, (c_idx * (cw + gap), r_idx * (ch + gap)))

        sheet_path = out_dir / "painting_100pct_sheet.jpg"
        sheet.save(sheet_path, format="JPEG", quality=94, subsampling=0)

    return {
        "width": w,
        "height": h,
        "is_4k": w >= 3840 and h >= 2160,
        "crop_size": (cw, ch),
        "crops": crop_paths,
        "sheet": sheet_path,
    }


def export_thumbnail(
    source_path: Path,
    output_png: Path,
    width: int = 1920,
    height: int = 1080,
    frame_png: Path | None = None,
    slim_frame: bool = False,
) -> Path:
    """Export a YouTube thumbnail PNG from a painting image or video clip."""
    output_png.parent.mkdir(parents=True, exist_ok=True)
    if source_path.suffix.lower() in (".mp4", ".mov", ".mkv"):
        tmp_frame = output_png.parent / ".thumb_src.png"
        cmd = [
            "ffmpeg",
            "-y",
            "-ss",
            "0.5",
            "-i",
            str(source_path),
            "-frames:v",
            "1",
            str(tmp_frame),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0 or not tmp_frame.exists():
            raise RuntimeError(f"Thumbnail frame extraction failed:\n{res.stderr[-400:]}")
        img = Image.open(tmp_frame).convert("RGBA")
        tmp_frame.unlink(missing_ok=True)
    else:
        img = Image.open(source_path).convert("RGBA")

    img = img.resize((width, height), Image.Resampling.LANCZOS)

    if frame_png and frame_png.exists():
        overlay = Image.open(frame_png).convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)
        img = Image.alpha_composite(img, overlay)
    elif slim_frame:
        tmp_frm = output_png.parent / ".thumb_slim_frame.png"
        create_slim_gilded_frame_png(tmp_frm, width=width, height=height)
        overlay = Image.open(tmp_frm).convert("RGBA")
        img = Image.alpha_composite(img, overlay)
        tmp_frm.unlink(missing_ok=True)

    img.convert("RGB").save(output_png, format="PNG")
    return output_png
