"""
FFmpeg, OpenCV & Pillow video utilities for Atelier:
  - Soft-crossfade seamless loop builder
  - Static clean-plate background lock-off stabilizer (ECC affine + exposure lock + motion mask)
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


def _ecc_affine_align_frames(
    frames: list[np.ndarray],
    ref_bgr: np.ndarray,
    downscale: int = 4,
) -> tuple[list[np.ndarray], float, float]:
    """Register every frame to `ref_bgr` via quarter-res ECC affine alignment."""
    import cv2

    h, w = ref_bgr.shape[:2]
    scale = max(1, min(downscale, w // 64, h // 64))
    sw, sh = max(32, w // scale), max(32, h // scale)
    ref_small = cv2.cvtColor(
        cv2.resize(ref_bgr, (sw, sh), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY
    ).astype(np.float32)

    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 80, 1e-5)
    aligned: list[np.ndarray] = []
    prev_warp = np.eye(2, 3, dtype=np.float32)
    max_dx, max_dy = 0.0, 0.0

    for frame in frames:
        f_small = cv2.cvtColor(
            cv2.resize(frame, (sw, sh), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY
        ).astype(np.float32)
        warp = prev_warp.copy()
        try:
            _, warp = cv2.findTransformECC(ref_small, f_small, warp, cv2.MOTION_AFFINE, crit)
            # Guard against degenerate warps on low-texture clips
            if abs(float(warp[0, 2]) * scale) > 12.0 or abs(float(warp[1, 2]) * scale) > 12.0:
                warp = np.eye(2, 3, dtype=np.float32)
            else:
                prev_warp = warp.copy()
        except cv2.error:
            warp = np.eye(2, 3, dtype=np.float32)

        full_warp = warp.copy()
        full_warp[0, 2] *= scale
        full_warp[1, 2] *= scale
        max_dx = max(max_dx, abs(float(full_warp[0, 2])))
        max_dy = max(max_dy, abs(float(full_warp[1, 2])))

        warped = cv2.warpAffine(
            frame,
            full_warp,
            (w, h),
            flags=cv2.INTER_CUBIC + cv2.WARP_INVERSE_MAP,
            borderMode=cv2.BORDER_REPLICATE,
        )
        aligned.append(warped)

    return aligned, max_dx, max_dy


def _normalize_frame_exposure(
    frames: list[np.ndarray],
    target_plate: np.ndarray,
) -> list[np.ndarray]:
    """Remove per-frame global brightness/color flicker relative to `target_plate`."""
    t_f = target_plate.astype(np.float32)
    t_mean = np.mean(t_f, axis=(0, 1), keepdims=True)
    t_std = np.std(t_f, axis=(0, 1), keepdims=True) + 1e-6

    normalized: list[np.ndarray] = []
    for frame in frames:
        ff = frame.astype(np.float32)
        f_mean = np.mean(ff, axis=(0, 1), keepdims=True)
        f_std = np.std(ff, axis=(0, 1), keepdims=True) + 1e-6
        matched = (ff - f_mean) * (t_std / f_std) + t_mean
        normalized.append(np.clip(matched, 0, 255).astype(np.uint8))
    return normalized


def lock_static_background(
    input_mp4: Path,
    output_mp4: Path,
    reference_image: Path | None = None,
    diff_threshold: float = 10.5,
    min_blob_area_half: int = 20,
    dilate_px_half: int = 21,
    feather_sigma_half: float = 9.0,
    circular_loop: bool = True,
    crf: int = 19,
    maxrate: str = "7.5M",
    bufsize: str = "15M",
    mask_debug_png: Path | None = None,
) -> dict[str, float]:
    """
    Eliminate frame-to-frame VAE shimmer, micro-vibration, and single-frame exposure
    flicker on static architecture/ground while preserving animated characters,
    animals, vehicles, steam, smoke, and falling leaves.

    Workflow:
      1. Quarter-res ECC affine alignment removes per-frame micro-pan/zoom/shake.
      2. Per-frame channel-wise exposure normalization removes global flicker dips.
      3. Builds a frequency-matched crisp clean plate (original painting's high-frequency
         brushwork paired with the video's low-frequency tone, or the temporal median
         plate if no `reference_image` is supplied).
      4. Computes a half-res low-pass blurred difference mask that cancels high-frequency
         static wall vibration while isolating coherent moving subjects and thin details.
      5. Composites smoothly onto the frozen plate and encodes a silent H.264 MP4.
    """
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError(
            "opencv-python-headless is required for clean-plate background lock-off. "
            "Install it with: pip install opencv-python-headless"
        ) from exc

    if not input_mp4.exists():
        raise FileNotFoundError(f"Input video not found: {input_mp4}")

    cap = cv2.VideoCapture(str(input_mp4))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
    frames: list[np.ndarray] = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()

    n = len(frames)
    if n < 2:
        raise RuntimeError(f"Need at least 2 frames to stabilize video: {input_mp4}")

    h, w = frames[0].shape[:2]
    raw_f2f = [
        float(np.mean(np.abs(frames[i].astype(np.float32) - frames[i + 1].astype(np.float32))))
        for i in range(n - 1)
    ]

    # 1. Sub-pixel ECC affine align all frames to frame[0]
    aligned, max_dx, max_dy = _ecc_affine_align_frames(frames, frames[0])

    # 2. Temporal median plate + global exposure normalization
    stride = max(1, n // 48)
    median_plate = np.median(np.stack(aligned[::stride], axis=0), axis=0).astype(np.uint8)
    aligned = _normalize_frame_exposure(aligned, median_plate)
    median_plate = np.median(np.stack(aligned[::stride], axis=0), axis=0).astype(np.uint8)
    med_f = median_plate.astype(np.float32)

    # 3. Frequency-matched crisp clean plate when original painting PNG is supplied
    if reference_image is not None and reference_image.exists():
        ref_bgr = cv2.imread(str(reference_image), cv2.IMREAD_COLOR)
        if ref_bgr is None:
            raise RuntimeError(f"Could not read reference image: {reference_image}")
        if ref_bgr.shape[:2] != (h, w):
            ref_bgr = cv2.resize(ref_bgr, (w, h), interpolation=cv2.INTER_LANCZOS4)
        ref_aligned_list, _, _ = _ecc_affine_align_frames([ref_bgr], median_plate)
        ref_aligned = ref_aligned_list[0].astype(np.float32)
        ref_low = cv2.GaussianBlur(ref_aligned, (0, 0), sigmaX=15.0)
        med_low = cv2.GaussianBlur(med_f, (0, 0), sigmaX=15.0)
        clean_plate = np.clip(ref_aligned - ref_low + med_low, 0, 255).astype(np.uint8)
    else:
        clean_plate = median_plate

    # 4. Half-res low-pass motion difference mask (cancels static high-freq shimmer)
    hw, hh = max(32, w // 2), max(32, h // 2)
    med_half = cv2.GaussianBlur(
        cv2.resize(med_f, (hw, hh), interpolation=cv2.INTER_AREA), (0, 0), sigmaX=2.2
    )

    k_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    close_sz = max(3, min(17, (min(hw, hh) // 20) | 1))
    dilate_sz = max(3, min(dilate_px_half, (min(hw, hh) // 12) | 1))
    if dilate_sz % 2 == 0:
        dilate_sz += 1
    k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (close_sz, close_sz))
    k_dilate = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (dilate_sz, dilate_sz))
    scaled_min_area = max(4, int(round(min_blob_area_half * ((hw * hh) / (960.0 * 540.0)))))

    raw_masks = np.zeros((n, hh, hw), dtype=np.float32)
    for i in range(n):
        f_half = cv2.GaussianBlur(
            cv2.resize(aligned[i].astype(np.float32), (hw, hh), interpolation=cv2.INTER_AREA),
            (0, 0),
            sigmaX=2.2,
        )
        diff = np.max(np.abs(f_half - med_half), axis=2)
        strong = (diff > diff_threshold).astype(np.uint8)
        strong = cv2.morphologyEx(strong, cv2.MORPH_OPEN, k_open)

        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(strong, connectivity=8)
        clean = np.zeros_like(strong)
        for lbl in range(1, num_labels):
            if stats[lbl, cv2.CC_STAT_AREA] >= scaled_min_area:
                clean[labels == lbl] = 1

        clean = cv2.morphologyEx(clean, cv2.MORPH_CLOSE, k_close)
        clean = cv2.dilate(clean, k_dilate, iterations=1)
        raw_masks[i] = clean.astype(np.float32)

    def _idx(pos: int) -> int:
        if circular_loop:
            return pos % n
        return max(0, min(n - 1, pos))

    # Short temporal max envelope prevents pulsing when actors pause briefly
    env_radius = min(4, max(1, n // 12))
    env_masks = np.zeros_like(raw_masks)
    for i in range(n):
        idxs = [_idx(i + k) for k in range(-env_radius, env_radius + 1)]
        env_masks[i] = np.max(raw_masks[idxs], axis=0)

    # Smooth temporal Gaussian blend + spatial feathering
    t_rad = min(3, max(1, n // 16))
    t_weights = np.exp(-0.5 * (np.arange(-t_rad, t_rad + 1) / max(0.8, t_rad / 2.0)) ** 2)
    t_weights /= t_weights.sum()
    sigma_spatial = max(1.5, feather_sigma_half * (min(hw, hh) / 540.0))

    final_masks = np.zeros_like(raw_masks)
    for i in range(n):
        acc = np.zeros((hh, hw), dtype=np.float32)
        for w_k, k in zip(t_weights, range(-t_rad, t_rad + 1)):
            acc += w_k * env_masks[_idx(i + k)]
        final_masks[i] = cv2.GaussianBlur(acc, (0, 0), sigmaX=sigma_spatial)

    if mask_debug_png is not None:
        mask_debug_png.parent.mkdir(parents=True, exist_ok=True)
        m_mean = (np.clip(np.mean(final_masks, axis=0), 0, 1) * 255).astype(np.uint8)
        m_full = cv2.resize(m_mean, (w, h), interpolation=cv2.INTER_LINEAR)
        overlay = clean_plate.copy()
        tint = np.zeros_like(overlay)
        tint[:, :, 2] = 255
        m3 = (m_full.astype(np.float32) / 255.0)[..., None] * 0.55
        overlay = np.clip(overlay * (1.0 - m3) + tint * m3, 0, 255).astype(np.uint8)
        cv2.imwrite(str(mask_debug_png), overlay)

    # 5. Composite onto frozen clean plate and encode silent H.264 MP4
    plate_f = clean_plate.astype(np.float32)
    out_frames: list[np.ndarray] = []
    for i in range(n):
        alpha = cv2.resize(final_masks[i], (w, h), interpolation=cv2.INTER_LINEAR)[..., None]
        comp = aligned[i].astype(np.float32) * alpha + plate_f * (1.0 - alpha)
        out_frames.append(np.clip(comp, 0, 255).astype(np.uint8))

    locked_f2f = [
        float(np.mean(np.abs(out_frames[i].astype(np.float32) - out_frames[i + 1].astype(np.float32))))
        for i in range(n - 1)
    ]

    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{w}x{h}",
        "-pix_fmt",
        "bgr24",
        "-r",
        f"{fps:.6f}",
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        str(crf),
        "-maxrate",
        maxrate,
        "-bufsize",
        bufsize,
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(output_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    for frame in out_frames:
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    stderr_bytes = proc.stderr.read() if proc.stderr else b""
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(
            f"Clean-plate lock-off encoding failed:\n{stderr_bytes.decode('utf-8', errors='replace')[-800:]}"
        )

    return {
        "frames": float(n),
        "fps": fps,
        "active_mask_pct": float(np.mean(final_masks > 0.05) * 100.0),
        "raw_f2f_mad": float(np.mean(raw_f2f)),
        "locked_f2f_mad": float(np.mean(locked_f2f)),
        "max_dx": max_dx,
        "max_dy": max_dy,
    }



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
