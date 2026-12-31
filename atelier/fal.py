"""
fal.ai video generation client for Atelier.
Supports:
  - Kling 4.0 image-to-video (`kling/v4/image-to-video`, default): 3–30s at 1080p/4K,
    native start + end frame looping, rock-solid raw background stability (~0.23–0.25 MAD).
  - Seedance 2.6 Flash image-to-video (`bytedance/seedance-2.6/flash/image-to-video`): 4–30s
    at 1080p, native start + end frame looping.
"""

from __future__ import annotations

import base64
import io
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Literal

from PIL import Image

from atelier.config import ALLOWED_VIDEO_RESOLUTIONS, FAL_KLING_MODEL, FAL_SEEDANCE_MODEL


def _get_fal_key() -> str:
    """Resolve fal.ai API key from environment (prefers raw env var for `Authorization: Key`)."""
    for var in ("FAL_RAW_KEY", "FAL_KEY", "FAL_API_KEY"):
        val = os.environ.get(var, "").strip()
        if val:
            return val
    raise RuntimeError(
        "Missing fal.ai API key. Set FAL_RAW_KEY (recommended for raw 'Authorization: Key id:secret') "
        "or FAL_KEY in your environment."
    )


def _fal_json(method: str, url: str, payload: dict | None = None, timeout: int = 120) -> dict:
    key = _get_fal_key()
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Authorization": f"Key {key}"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"fal.ai HTTP {exc.code} on {url}: {body[:800]}") from exc


def _download_bytes(url: str, timeout: int = 240) -> bytes:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _image_to_data_uri(image_path: Path, jpeg_quality: int = 95) -> str:
    """Encode a local painting as a crisp high-quality JPEG data URI for fal queue inputs."""
    im = Image.open(image_path).convert("RGB")
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=jpeg_quality, subsampling=0)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def build_living_painting_prompt(
    motion_prompt: str,
    mode: Literal["first-last", "crossfade"] = "first-last",
    duration_sec: int = 15,
    has_distinct_end_frame: bool = False,
) -> str:
    """Wrap motion instructions with locked-camera, style-preservation, and seamless-loop guardrails."""
    if mode == "first-last" and not has_distinct_end_frame:
        loop_note = (
            f"Animate smoothly from the opening frame back into the exact same final frame "
            f"as a seamless {duration_sec}-second living painting loop. "
        )
    elif mode == "first-last" and has_distinct_end_frame:
        loop_note = (
            f"Animate smoothly and continuously from the opening frame into the closing frame "
            f"over {duration_sec} seconds with consistent character identities and proportions. "
        )
    else:
        loop_note = f"Animate continuously from the opening frame over {duration_sec} seconds with calm pacing. "

    return (
        "Single continuous unbroken shot, strictly locked-off static tripod camera with zero pan, "
        "zero zoom, zero tilt, zero dolly, and zero camera shake. "
        f"{loop_note}"
        "Preserve the exact brushwork, medium texture, paper or canvas grain, palette, and "
        "illustration style on every frame. Keep all static architecture, roofs, windows, "
        "streetlamps, background trees, and ground texture completely steady and rock-solid throughout. "
        f"{motion_prompt.strip()}"
    )


def generate_fal_loop(
    image_path: Path,
    motion_prompt: str,
    out_mp4: Path,
    provider: Literal["kling", "seedance"] = "kling",
    mode: Literal["first-last", "crossfade"] = "first-last",
    last_image_path: Path | None = None,
    duration_sec: int = 15,
    resolution: str = "1080p",
    model: str | None = None,
    poll_interval_sec: float = 10.0,
    timeout_sec: float = 900.0,
    meta_out: Path | None = None,
) -> Path:
    """
    Generate a locked-camera living-painting video clip via fal.ai Queue API.

    - provider='kling' (default): `kling/v4/image-to-video` (3–30s, 1080p/4k, ~$0.235/s at 1080p).
    - provider='seedance': `bytedance/seedance-2.6/flash/image-to-video` (4–30s, 1080p, ~$0.41/s at 1080p).
    """
    if not image_path.exists():
        raise FileNotFoundError(f"Source painting not found: {image_path}")

    resolution = resolution.lower()
    if resolution not in ALLOWED_VIDEO_RESOLUTIONS:
        raise ValueError(
            f"Unsupported resolution={resolution!r}. Low-res 720p video drafts are disabled; "
            f"use one of {ALLOWED_VIDEO_RESOLUTIONS}."
        )

    min_dur = 3 if provider == "kling" else 4
    if duration_sec < min_dur or duration_sec > 30:
        raise ValueError(
            f"duration_sec={duration_sec} out of range for provider={provider!r} (supported: {min_dur}..30s)."
        )

    start_uri = _image_to_data_uri(image_path)
    has_distinct_end = last_image_path is not None and last_image_path != image_path
    end_uri: str | None = None
    if mode == "first-last":
        if last_image_path is not None:
            if not last_image_path.exists():
                raise FileNotFoundError(f"Last-frame painting not found: {last_image_path}")
            end_uri = _image_to_data_uri(last_image_path)
        else:
            end_uri = start_uri

    prompt_text = build_living_painting_prompt(
        motion_prompt=motion_prompt,
        mode=mode,
        duration_sec=duration_sec,
        has_distinct_end_frame=has_distinct_end,
    )

    if provider == "kling":
        endpoint = model or FAL_KLING_MODEL
        payload: dict = {
            "start_image_url": start_uri,
            "prompt": prompt_text,
            "duration": int(duration_sec),
            "resolution": resolution,
            "hdr": False,
        }
        if end_uri is not None:
            payload["end_image_url"] = end_uri
    else:
        endpoint = model or FAL_SEEDANCE_MODEL
        payload = {
            "image_url": start_uri,
            "prompt": prompt_text,
            "duration": str(int(duration_sec)),
            "resolution": resolution,
            "aspect_ratio": "auto",
            "generate_audio": False,
            "bitrate_mode": "high",
        }
        if end_uri is not None:
            payload["end_image_url"] = end_uri

    submit_url = f"https://queue.fal.run/{endpoint}"
    sub = _fal_json("POST", submit_url, payload=payload, timeout=120)
    request_id = sub.get("request_id")
    status_url = sub.get("status_url")
    response_url = sub.get("response_url")
    if not status_url or not response_url:
        raise RuntimeError(f"fal.ai queue submit returned unexpected response: {sub}")

    deadline = time.monotonic() + timeout_sec
    while True:
        if time.monotonic() > deadline:
            raise TimeoutError(
                f"fal.ai video request timed out after {timeout_sec:.0f}s (request_id={request_id})"
            )
        st = _fal_json("GET", status_url, timeout=60)
        status = st.get("status")
        if status == "COMPLETED":
            break
        if status not in ("IN_QUEUE", "IN_PROGRESS"):
            raise RuntimeError(
                f"fal.ai video request {request_id} ended with status={status!r}: {st}"
            )
        if poll_interval_sec > 0:
            time.sleep(poll_interval_sec)

    res = _fal_json("GET", response_url, timeout=120)
    video_url = (res.get("video") or {}).get("url")
    if not video_url:
        raise RuntimeError(f"fal.ai completed without video.url in response: {res}")

    video_bytes = _download_bytes(video_url)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    out_mp4.write_bytes(video_bytes)

    if meta_out is not None:
        meta_out.parent.mkdir(parents=True, exist_ok=True)
        meta_payload = {
            "request_id": request_id,
            "endpoint": endpoint,
            "provider": provider,
            "video_url": video_url,
            "video_bytes": len(video_bytes),
        }
        meta_out.write_text(json.dumps(meta_payload, indent=2) + "\n", encoding="utf-8")

    return out_mp4
