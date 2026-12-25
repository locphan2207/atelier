"""
Atelier Audio Mastering (-15 LUFS 48 kHz AAC with 4s crossfades),
Instant Zero-Re-Encode 10m/1h/3h Stream-Copy Muxer, and 9:16 YouTube Shorts Exporter.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from pydantic import BaseModel, Field


class AudioMasteringConfig(BaseModel):
    target_lufs: float = Field(default=-15.0, ge=-24.0, le=-8.0)
    crossfade_sec: float = Field(default=4.0, ge=0.5, le=8.0)
    ambient_gain_db: float = Field(default=-24.0, ge=-48.0, le=0.0)
    sample_rate: int = 48000
    bitrate: str = "192k"


def probe_duration(media_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        text=True,
    ).strip()
    return float(out)


def master_soundtrack(
    track_paths: list[Path],
    output_m4a: Path,
    target_duration_sec: float,
    cfg: AudioMasteringConfig | None = None,
    ambient_sfx_path: Path | None = None,
) -> Path:
    """
    Build a loudness-normalized (-15 LUFS), 48 kHz stereo AAC master soundtrack from 1..N tracks
    with smooth equal-power crossfades and an optional ambient SFX bed.
    """
    if not track_paths:
        raise ValueError("At least one audio track is required to master a soundtrack.")
    cfg = cfg or AudioMasteringConfig()

    output_m4a.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y"]
    for tp in track_paths:
        cmd.extend(["-i", str(tp)])

    n = len(track_paths)
    filters: list[str] = []
    for i in range(n):
        filters.append(
            f"[{i}:a]aformat=sample_rates={cfg.sample_rate}:channel_layouts=stereo[a{i}]"
        )

    if n == 1:
        cur = "a0"
    else:
        cur = "a0"
        xf = max(0.5, min(cfg.crossfade_sec, 8.0))
        for i in range(1, n):
            nxt = f"m{i}"
            filters.append(f"[{cur}][a{i}]acrossfade=d={xf:.2f}:c1=tri:c2=tri[{nxt}]")
            cur = nxt

    filters.append(
        f"[{cur}]aloop=loop=-1:size=2000000000,atrim=0:{target_duration_sec:.2f},asetpts=PTS-STARTPTS[music]"
    )

    if ambient_sfx_path and ambient_sfx_path.exists():
        sfx_idx = n
        cmd.extend(["-stream_loop", "-1", "-i", str(ambient_sfx_path)])
        filters.append(
            f"[{sfx_idx}:a]aformat=sample_rates={cfg.sample_rate}:channel_layouts=stereo,"
            f"atrim=0:{target_duration_sec:.2f},volume={cfg.ambient_gain_db:.1f}dB[sfx]"
        )
        filters.append("[music][sfx]amix=inputs=2:duration=first:dropout_transition=2[mixed]")
        final_in = "mixed"
    else:
        final_in = "music"

    fade_out_dur = min(2.4, target_duration_sec * 0.25)
    fade_in_dur = min(1.2, target_duration_sec * 0.15)
    fade_out_st = max(0.0, target_duration_sec - fade_out_dur)
    filters.append(
        f"[{final_in}]loudnorm=I={cfg.target_lufs:.1f}:TP=-1.5:LRA=11,"
        f"afade=t=in:st=0:d={fade_in_dur:.2f},afade=t=out:st={fade_out_st:.2f}:d={fade_out_dur:.2f}[aout]"
    )

    cmd.extend(
        [
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[aout]",
            "-c:a",
            "aac",
            "-ar",
            str(cfg.sample_rate),
            "-b:a",
            cfg.bitrate,
            "-movflags",
            "+faststart",
            str(output_m4a),
        ]
    )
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
    """Instant zero-re-encode FFmpeg stream-copy muxer (assembles 10m/1h/3h MP4 in seconds)."""
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", str(loop_video_mp4)]
    if audio_m4a and audio_m4a.exists():
        cmd.extend(
            [
                "-i",
                str(audio_m4a),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-t",
                f"{target_duration_sec:.2f}",
                "-c:v",
                "copy",
                "-c:a",
                "copy",
            ]
        )
    else:
        cmd.extend(
            [
                "-map",
                "0:v:0",
                "-t",
                f"{target_duration_sec:.2f}",
                "-c:v",
                "copy",
            ]
        )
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
    """Export a 9:16 (1080x1920) vertical YouTube Short with a gentle cinematic horizontal pan."""
    output_short_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", str(loop_video_mp4)]
    if audio_m4a and audio_m4a.exists():
        cmd.extend(["-i", str(audio_m4a)])

    vf = (
        f"scale=-2:1920:flags=lanczos,"
        f"crop=1080:1920:x='(iw-1080)*0.30 + (iw-1080)*0.40*(t/{duration_sec:.2f})':y=0,"
        f"format=yuv420p"
    )
    cmd.extend(
        [
            "-vf",
            vf,
            "-t",
            f"{duration_sec:.2f}",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "19",
        ]
    )
    if audio_m4a and audio_m4a.exists():
        fade_out_dur = min(1.8, duration_sec * 0.2)
        fade_out_st = max(0.0, duration_sec - fade_out_dur)
        cmd.extend(
            [
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-af",
                f"atrim=0:{duration_sec:.2f},afade=t=in:st=0:d=0.8,afade=t=out:st={fade_out_st:.2f}:d={fade_out_dur:.2f}",
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-b:a",
                "192k",
            ]
        )
    cmd.extend(["-movflags", "+faststart", str(output_short_mp4)])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Shorts export failed:\n{res.stderr[-800:]}")
    return output_short_mp4
