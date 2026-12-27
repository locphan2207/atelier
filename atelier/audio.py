"""
Atelier Audio Mastering (-15 LUFS 48 kHz AAC with 4s crossfades),
Instant Zero-Re-Encode 10m/1h/3h Stream-Copy Muxer, and 9:16 YouTube Shorts Exporter.
"""

from __future__ import annotations

import math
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


def _plan_whole_track_sequence(
    durations: list[float],
    target_duration_sec: float,
    crossfade_sec: float,
) -> tuple[int, int, float]:
    """
    Plan how many full cycles and trailing prefix tracks are needed so total
    duration is >= target_duration_sec and always ends cleanly at the natural
    end of the last song (never cutting mid-song).

    Returns (full_cycles, tail_count, estimated_duration_sec).
    When full_cycles == 0, play only tracks[:tail_count] (1 <= tail_count <= n).
    When full_cycles >= 1, play `full_cycles` full cycles plus `tail_count`
    trailing tracks (0 <= tail_count < n) crossfaded onto the end.
    """
    n = len(durations)
    if n == 1:
        cycles = max(1, math.ceil(target_duration_sec / durations[0]))
        return cycles, 0, cycles * durations[0]

    cycle_dur = sum(durations) - (n - 1) * crossfade_sec
    if target_duration_sec <= cycle_dur + 1e-3:
        acc = 0.0
        for k in range(1, n + 1):
            acc = durations[0] if k == 1 else acc + durations[k - 1] - crossfade_sec
            if acc >= target_duration_sec - 1e-3:
                return 0, k, acc
        return 0, n, cycle_dur

    full_cycles = int(target_duration_sec // cycle_dur)
    covered = full_cycles * cycle_dur
    remaining = target_duration_sec - covered
    if remaining <= 1e-3:
        return full_cycles, 0, covered

    acc_tail = 0.0
    for k in range(1, n):
        acc_tail += durations[k - 1] - crossfade_sec
        if acc_tail >= remaining - 1e-3:
            return full_cycles, k, covered + acc_tail

    return full_cycles + 1, 0, (full_cycles + 1) * cycle_dur


def master_soundtrack(
    track_paths: list[Path],
    output_m4a: Path,
    target_duration_sec: float,
    cfg: AudioMasteringConfig | None = None,
    ambient_sfx_path: Path | None = None,
    finish_last_track: bool = True,
) -> Path:
    """
    Build a loudness-normalized (-15 LUFS), 48 kHz stereo AAC master soundtrack from 1..N tracks
    with smooth equal-power crossfades and an optional ambient SFX bed.

    When `finish_last_track=True` (default), never cuts mid-song: reaches at least
    `target_duration_sec` and lets the final song play to its natural ending.
    """
    if not track_paths:
        raise ValueError("At least one audio track is required to master a soundtrack.")
    cfg = cfg or AudioMasteringConfig()

    output_m4a.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y"]
    filters: list[str] = []

    if finish_last_track:
        durs = [probe_duration(tp) for tp in track_paths]
        min_dur = min(durs)
        xf = max(0.5, min(cfg.crossfade_sec, 8.0))
        if min_dur > 0:
            xf = min(xf, max(0.1, min_dur * 0.4))

        full_cycles, tail_count, actual_duration_sec = _plan_whole_track_sequence(
            durs, target_duration_sec, xf
        )

        if full_cycles == 0:
            used_tracks = track_paths[:tail_count]
            for i, tp in enumerate(used_tracks):
                cmd.extend(["-i", str(tp)])
                filters.append(
                    f"[{i}:a]aformat=sample_rates={cfg.sample_rate}:channel_layouts=stereo[a{i}]"
                )
            cur = "a0"
            for i in range(1, len(used_tracks)):
                nxt = f"m{i}"
                filters.append(f"[{cur}][a{i}]acrossfade=d={xf:.2f}:c1=tri:c2=tri[{nxt}]")
                cur = nxt
            filters.append(f"[{cur}]asetpts=PTS-STARTPTS[music]")
            next_input_idx = len(used_tracks)
        else:
            n = len(track_paths)
            for i, tp in enumerate(track_paths):
                cmd.extend(["-i", str(tp)])
                filters.append(
                    f"[{i}:a]aformat=sample_rates={cfg.sample_rate}:channel_layouts=stereo[a{i}]"
                )
            cur = "a0"
            for i in range(1, n):
                nxt = f"m{i}"
                filters.append(f"[{cur}][a{i}]acrossfade=d={xf:.2f}:c1=tri:c2=tri[{nxt}]")
                cur = nxt

            if full_cycles == 1:
                body_lbl = cur
            else:
                cycle_dur = durs[0] if n == 1 else sum(durs) - (n - 1) * xf
                loop_size = max(1, int(math.ceil(cycle_dur * cfg.sample_rate)) + cfg.sample_rate)
                filters.append(
                    f"[{cur}]aloop=loop={full_cycles - 1}:size={loop_size},asetpts=PTS-STARTPTS[body]"
                )
                body_lbl = "body"

            next_input_idx = n
            if tail_count == 0:
                filters.append(f"[{body_lbl}]asetpts=PTS-STARTPTS[music]")
            else:
                cur_tail = body_lbl
                for j in range(tail_count):
                    inp_idx = next_input_idx + j
                    cmd.extend(["-i", str(track_paths[j])])
                    filters.append(
                        f"[{inp_idx}:a]aformat=sample_rates={cfg.sample_rate}:channel_layouts=stereo[t{j}]"
                    )
                    nxt = f"mt{j}"
                    filters.append(
                        f"[{cur_tail}][t{j}]acrossfade=d={xf:.2f}:c1=tri:c2=tri[{nxt}]"
                    )
                    cur_tail = nxt
                filters.append(f"[{cur_tail}]asetpts=PTS-STARTPTS[music]")
                next_input_idx += tail_count
    else:
        actual_duration_sec = target_duration_sec
        for tp in track_paths:
            cmd.extend(["-i", str(tp)])
        n = len(track_paths)
        for i in range(n):
            filters.append(
                f"[{i}:a]aformat=sample_rates={cfg.sample_rate}:channel_layouts=stereo[a{i}]"
            )
        cur = "a0"
        if n > 1:
            xf = max(0.5, min(cfg.crossfade_sec, 8.0))
            for i in range(1, n):
                nxt = f"m{i}"
                filters.append(f"[{cur}][a{i}]acrossfade=d={xf:.2f}:c1=tri:c2=tri[{nxt}]")
                cur = nxt
        filters.append(
            f"[{cur}]aloop=loop=-1:size=2000000000,atrim=0:{target_duration_sec:.2f},asetpts=PTS-STARTPTS[music]"
        )
        next_input_idx = n

    if ambient_sfx_path and ambient_sfx_path.exists():
        sfx_idx = next_input_idx
        cmd.extend(["-stream_loop", "-1", "-i", str(ambient_sfx_path)])
        sfx_fade_out = min(2.4, actual_duration_sec * 0.25)
        sfx_fade_st = max(0.0, actual_duration_sec - sfx_fade_out)
        filters.append(
            f"[{sfx_idx}:a]aformat=sample_rates={cfg.sample_rate}:channel_layouts=stereo,"
            f"atrim=0:{actual_duration_sec:.2f},volume={cfg.ambient_gain_db:.1f}dB,"
            f"afade=t=out:st={sfx_fade_st:.2f}:d={sfx_fade_out:.2f}[sfx]"
        )
        filters.append("[music][sfx]amix=inputs=2:duration=first:dropout_transition=2[mixed]")
        final_in = "mixed"
    else:
        final_in = "music"

    fade_in_dur = min(1.2, actual_duration_sec * 0.15)
    if finish_last_track:
        filters.append(
            f"[{final_in}]loudnorm=I={cfg.target_lufs:.1f}:TP=-1.5:LRA=11,"
            f"afade=t=in:st=0:d={fade_in_dur:.2f}[aout]"
        )
    else:
        fade_out_dur = min(2.4, actual_duration_sec * 0.25)
        fade_out_st = max(0.0, actual_duration_sec - fade_out_dur)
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
    target_duration_sec: float | None = None,
) -> Path:
    """
    Instant zero-re-encode FFmpeg stream-copy muxer (assembles 10m/1h/3h MP4 in seconds).

    When `audio_m4a` is provided and `target_duration_sec` is None (recommended),
    loops the video until the full soundtrack finishes naturally (`-shortest`) so
    the last song is never cut off.
    """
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
            ]
        )
        if target_duration_sec is not None:
            cmd.extend(["-t", f"{target_duration_sec:.2f}"])
        else:
            cmd.append("-shortest")
        cmd.extend(["-c:v", "copy", "-c:a", "copy"])
    else:
        if target_duration_sec is None:
            raise ValueError("target_duration_sec is required when muxing without audio.")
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
