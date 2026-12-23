"""
Atelier Audio Mastering, Fast Zero-Re-Encode 1h/3h Muxer, and 9:16 YouTube Shorts Exporter.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from engine.scene_schema import AudioConfig


def probe_duration(media_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        text=True,
    ).strip()
    return float(out)


def master_soundtrack(
    track_paths: list[Path],
    output_m4a: Path,
    target_duration_sec: float,
    cfg: AudioConfig,
    ambient_sfx_path: Path | None = None,
) -> Path:
    """
    Build a loudness-normalized (-15 LUFS), 48 kHz stereo AAC master soundtrack from 1..N tracks
    with smooth equal-power crossfades and an optional ambient SFX bed.
    """
    if not track_paths:
        raise ValueError("At least one audio track is required to master a soundtrack.")

    output_m4a.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y"]
    for tp in track_paths:
        cmd.extend(["-i", str(tp)])

    n = len(track_paths)
    filters: list[str] = []
    for i in range(n):
        filters.append(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo[a{i}]")

    if n == 1:
        cur = "a0"
    else:
        cur = "a0"
        xf = max(0.5, min(cfg.crossfade_sec, 6.0))
        for i in range(1, n):
            nxt = f"m{i}"
            filters.append(f"[{cur}][a{i}]acrossfade=d={xf:.2f}:c1=tri:c2=tri[{nxt}]")
            cur = nxt

    # Loop playlist cleanly if target_duration exceeds combined unique track length
    filters.append(f"[{cur}]aloop=loop=-1:size=2000000000,atrim=0:{target_duration_sec:.2f},asetpts=PTS-STARTPTS[music]")

    if ambient_sfx_path and ambient_sfx_path.exists():
        sfx_idx = n
        cmd.extend(["-stream_loop", "-1", "-i", str(ambient_sfx_path)])
        filters.append(
            f"[{sfx_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
            f"atrim=0:{target_duration_sec:.2f},volume={cfg.ambient_gain_db:.1f}dB[sfx]"
        )
        filters.append("[music][sfx]amix=inputs=2:duration=first:dropout_transition=2[mixed]")
        final_in = "mixed"
    else:
        final_in = "music"

    fade_out_st = max(0.0, target_duration_sec - 2.5)
    filters.append(
        f"[{final_in}]loudnorm=I={cfg.target_lufs:.1f}:TP=-1.5:LRA=11,"
        f"afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_st:.2f}:d=2.4[aout]"
    )

    cmd.extend([
        "-filter_complex", ";".join(filters),
        "-map", "[aout]",
        "-c:a", "aac",
        "-ar", "48000",
        "-b:a", "192k",
        "-movflags", "+faststart",
        str(output_m4a),
    ])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Audio mastering failed:\n{res.stderr[-800:]}")
    return output_m4a


def mux_long_form(
    loop_video_mp4: Path,
    audio_m4a: Path | None,
    output_mp4: Path,
    target_duration_sec: float,
) -> Path:
    """Zero-re-encode FFmpeg stream-copy muxer (assembles 1h-3h 1080p/4K MP4 in ~1-2 min)."""
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", str(loop_video_mp4)]
    if audio_m4a and audio_m4a.exists():
        cmd.extend([
            "-i", str(audio_m4a),
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-t", f"{target_duration_sec:.2f}",
            "-c:v", "copy",
            "-c:a", "copy",
        ])
    else:
        cmd.extend([
            "-map", "0:v:0",
            "-t", f"{target_duration_sec:.2f}",
            "-c:v", "copy",
        ])
    cmd.extend(["-movflags", "+faststart", str(output_mp4)])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Long-form mux failed:\n{res.stderr[-800:]}")
    return output_mp4


def export_vertical_short(
    loop_video_mp4: Path,
    audio_m4a: Path | None,
    output_short_mp4: Path,
    duration_sec: float = 18.0,
) -> Path:
    """Export a 9:16 (1080x1920) vertical YouTube Short with a gentle cinematic pan across the boulevard."""
    output_short_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", str(loop_video_mp4)]
    if audio_m4a and audio_m4a.exists():
        cmd.extend(["-i", str(audio_m4a)])

    # Crop 9:16 window out of 16:9 frame with slow smooth horizontal pan across center
    vf = (
        f"scale=-2:1920:flags=lanczos,"
        f"crop=1080:1920:x='(iw-1080)*0.30 + (iw-1080)*0.40*(t/{duration_sec:.2f})':y=0,"
        f"format=yuv420p"
    )
    cmd.extend(["-vf", vf, "-t", f"{duration_sec:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "19"])
    if audio_m4a and audio_m4a.exists():
        fade_out_st = max(0.0, duration_sec - 2.0)
        cmd.extend([
            "-map", "0:v:0", "-map", "1:a:0",
            "-af", f"atrim=0:{duration_sec:.2f},afade=t=in:st=0:d=0.8,afade=t=out:st={fade_out_st:.2f}:d=1.8",
            "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
        ])
    cmd.extend(["-movflags", "+faststart", str(output_short_mp4)])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Shorts export failed:\n{res.stderr[-800:]}")
    return output_short_mp4
