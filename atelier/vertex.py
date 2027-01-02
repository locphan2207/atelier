"""
Vertex AI generative client for Atelier (Google Cloud project: atelier-living-art).
Handles:
  - Reference-image-guided full-bleed 16:9 painting generation (any art style)
  - Targeted scene editing while preserving layout and art style
  - Style-matched isolated asset generation on #00FF00 chroma backdrop
  - Alternate locked-camera living-painting loop generation (Omni / Veo)
"""

from __future__ import annotations

import base64
import io
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Literal

from PIL import Image

from atelier.config import (
    ALLOWED_IMAGE_SIZES,
    ALLOWED_VIDEO_RESOLUTIONS,
    DEFAULT_IMAGE_SIZE,
    DEFAULT_LOCATION,
    DEFAULT_PROJECT_ID,
    IMAGE_MODEL,
    VEO_MODEL,
    VIDEO_MODEL,
)


def _normalize_image_size(image_size: str) -> str:
    norm = image_size.strip().upper()
    if norm not in ALLOWED_IMAGE_SIZES:
        raise ValueError(
            f"Unsupported image_size={image_size!r}; use one of {ALLOWED_IMAGE_SIZES}."
        )
    return norm


def _get_access_token() -> str:
    """Resolve an OAuth access token from injected remote env vars or gcloud CLI."""
    direct_token = os.environ.get("CLOUDSDK_AUTH_ACCESS_TOKEN", "").strip()
    if direct_token:
        return direct_token

    token_file = os.environ.get("CLOUDSDK_AUTH_ACCESS_TOKEN_FILE", "").strip()
    if token_file and Path(token_file).exists():
        content = Path(token_file).read_text(encoding="utf-8").strip()
        if content:
            return content

    return subprocess.check_output(
        ["gcloud", "auth", "print-access-token", "--quiet"], text=True
    ).strip()


def _post_json(url: str, payload: dict, project_id: str, timeout: int = 180) -> dict:
    token = _get_access_token()
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "X-Goog-User-Project": project_id,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Vertex AI HTTP {exc.code}: {body[:600]}") from exc


def _get_json(url: str, project_id: str, timeout: int = 180) -> dict:
    token = _get_access_token()
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "X-Goog-User-Project": project_id,
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Vertex AI HTTP {exc.code}: {body[:600]}") from exc


def _guess_image_mime(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in (".jpg", ".jpeg"):
        return "image/jpeg"
    if ext == ".webp":
        return "image/webp"
    return "image/png"


def _load_image_part(
    path: Path,
    *,
    max_dim: int = 1024,
    jpeg_quality: int = 88,
    preserve_alpha: bool = True,
) -> dict:
    """
    Encode a local reference or source image as a compact inlineData part.

    Caps the longest edge at `max_dim` (without upscaling smaller style swatches) and
    encodes opaque images as JPEG to avoid sending multi-megabyte lossless PNG payloads
    to `gemini-3.1-flash-image`. Transparent RGBA assets keep optimized PNG encoding.
    """
    with Image.open(path) as raw_im:
        has_alpha_channel = raw_im.mode in ("RGBA", "LA") or (
            raw_im.mode == "P" and "transparency" in raw_im.info
        )
        actually_transparent = False
        if preserve_alpha and has_alpha_channel:
            im = raw_im.convert("RGBA")
            alpha_min, _ = im.getchannel("A").getextrema()
            actually_transparent = alpha_min < 255
        else:
            im = raw_im.convert("RGB")

        w, h = im.size
        longest = max(w, h)
        if max_dim > 0 and longest > max_dim:
            scale = max_dim / float(longest)
            new_size = (max(1, int(round(w * scale))), max(1, int(round(h * scale))))
            im = im.resize(new_size, Image.Resampling.LANCZOS)

        buf = io.BytesIO()
        if actually_transparent:
            im.save(buf, format="PNG", optimize=True)
            mime = "image/png"
        else:
            if im.mode != "RGB":
                im = im.convert("RGB")
            save_kwargs: dict = {"format": "JPEG", "quality": jpeg_quality, "optimize": True}
            if jpeg_quality >= 95:
                save_kwargs["subsampling"] = 0
            im.save(buf, **save_kwargs)
            mime = "image/jpeg"

    return {
        "inlineData": {
            "mimeType": mime,
            "data": base64.b64encode(buf.getvalue()).decode("ascii"),
        }
    }


def _extract_image_bytes(response: dict) -> bytes:
    for cand in response.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            inline = part.get("inlineData")
            if inline and inline.get("data"):
                return base64.b64decode(inline["data"])
    raise RuntimeError("Vertex AI did not return an image payload.")


def build_painting_prompt(
    scene_prompt: str,
    style: str | None = None,
    has_references: bool = False,
    image_size: str = DEFAULT_IMAGE_SIZE,
) -> str:
    """Build a style-agnostic full-bleed 16:9 painting prompt with automatic 6-foot TV brush-scale guardrails."""
    sections: list[str] = []
    if has_references:
        sections.append(
            "Create an ORIGINAL 16:9 full-bleed scene that closely matches the visual style, "
            "medium, rendering technique, texture, color palette, and lighting of the attached reference image(s) "
            "(original composition, never a copy). Integrate any attached character, house, or prop "
            "assets naturally into the scene's scale and lighting."
        )
    if style:
        sections.append(f"Visual style & medium: {style.strip()}.")
    if _normalize_image_size(image_size) == "4K":
        sections.append(
            "Physical scale & stroke realism: paint across a massive 6-foot-wide (185x105 cm) physical surface "
            "for 75 to 85 inch displays—use a natural variety of broad, medium, and fine artist brush or pen/nib "
            "sizes (never one uniform stroke width everywhere) where every brush size and paper or canvas grain "
            "makes physical sense at 6-foot scale (broader brushes for sky/drifts, medium for forms, fine for "
            "small details—never magnified oversized smears, giant paper pebbles, or chunky blown-up marker lines, "
            "while keeping authentic raw handmade texture rather than smooth digital airbrushing)."
        )
    sections.append(f"Scene: {scene_prompt.strip()}.")
    sections.append(
        "Edge-to-edge full-bleed 16:9 composition, strictly NO white margin, NO picture frame border, "
        "NO text, and NO watermarks."
    )
    return " ".join(sections)


def generate_painting(
    scene_prompt: str,
    out_path: Path,
    style: str | None = None,
    reference_images: list[Path] | None = None,
    aspect_ratio: str = "16:9",
    image_size: str = DEFAULT_IMAGE_SIZE,
    project_id: str = DEFAULT_PROJECT_ID,
    model: str = IMAGE_MODEL,
) -> Path:
    """Generate a full-bleed 16:9 painting in any art style, optionally guided by reference images."""
    norm_size = _normalize_image_size(image_size)
    valid_refs = [p for p in (reference_images or []) if p is not None and p.exists()]
    parts: list[dict] = [_load_image_part(ref, max_dim=1024, jpeg_quality=88) for ref in valid_refs[:4]]
    parts.append(
        {
            "text": build_painting_prompt(
                scene_prompt=scene_prompt,
                style=style,
                has_references=bool(valid_refs),
                image_size=norm_size,
            )
        }
    )

    url = (
        f"https://aiplatform.googleapis.com/v1/projects/{project_id}"
        f"/locations/global/publishers/google/models/{model}:generateContent"
    )
    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {
                "aspectRatio": aspect_ratio,
                "imageSize": norm_size,
            },
        },
    }
    data = _post_json(url, payload, project_id=project_id)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(_extract_image_bytes(data))
    return out_path


def edit_painting(
    source_image: Path,
    edit_instructions: str,
    out_path: Path,
    aspect_ratio: str = "16:9",
    image_size: str = DEFAULT_IMAGE_SIZE,
    project_id: str = DEFAULT_PROJECT_ID,
    model: str = IMAGE_MODEL,
) -> Path:
    """Apply targeted visual edits to an existing 16:9 scene while preserving its exact layout and art style."""
    if not source_image.exists():
        raise FileNotFoundError(f"Source painting not found: {source_image}")
    norm_size = _normalize_image_size(image_size)

    prompt = (
        "Edit the attached 16:9 illustration carefully. Faithfully preserve the exact composition, "
        "camera angle, architecture, perspective, color palette, lighting, and painted medium/texture "
        "of the original image everywhere except the specific changes requested below. "
        f"Requested edits: {edit_instructions.strip()}. "
        "Keep edge-to-edge full-bleed 16:9 framing with no white margin, no border, no text, and no watermarks."
    )
    parts: list[dict] = [
        _load_image_part(source_image, max_dim=4096, jpeg_quality=95),
        {"text": prompt},
    ]
    url = (
        f"https://aiplatform.googleapis.com/v1/projects/{project_id}"
        f"/locations/global/publishers/google/models/{model}:generateContent"
    )
    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {
                "aspectRatio": aspect_ratio,
                "imageSize": norm_size,
            },
        },
    }
    data = _post_json(url, payload, project_id=project_id)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(_extract_image_bytes(data))
    return out_path


def generate_isolated_asset(
    subject_prompt: str,
    category: Literal["characters", "houses", "props"],
    out_path: Path,
    style: str | None = None,
    reference_images: list[Path] | None = None,
    aspect_ratio: str = "1:1",
    project_id: str = DEFAULT_PROJECT_ID,
    model: str = IMAGE_MODEL,
) -> Path:
    """Generate a single isolated reusable asset on a pure #00FF00 backdrop for RGBA extraction."""
    valid_refs = [p for p in (reference_images or []) if p is not None and p.exists()]
    parts: list[dict] = [_load_image_part(ref, max_dim=1024, jpeg_quality=88) for ref in valid_refs[:3]]

    ref_note = (
        "Match the exact visual style, medium, rendering technique, texture, color palette, and lighting of the "
        "attached reference image(s). "
        if valid_refs
        else ""
    )
    style_note = f"Visual style: {style.strip()}. " if style else ""
    cat_hint = {
        "characters": "Full-body character subject with crisp silhouette and feet visible.",
        "houses": "Complete architectural facade/building with roof and clean base edge.",
        "props": "Complete standalone object/prop with clean outer silhouette.",
    }[category]

    prompt = (
        f"{ref_note}{style_note}A single isolated {subject_prompt.strip()}. {cat_hint} "
        "Centered on a 100% flat, uniform, solid pure bright neon green (#00FF00) background with "
        "ZERO ground, ZERO cast shadow, ZERO scenery, and clean sharp outer edges."
    )
    parts.append({"text": prompt})

    url = (
        f"https://aiplatform.googleapis.com/v1/projects/{project_id}"
        f"/locations/global/publishers/google/models/{model}:generateContent"
    )
    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {"aspectRatio": aspect_ratio},
        },
    }
    data = _post_json(url, payload, project_id=project_id)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(_extract_image_bytes(data))
    return out_path


def build_omni_motion_prompt(
    motion_prompt: str,
    mode: Literal["first-last", "crossfade"] = "first-last",
    has_distinct_end_frame: bool = False,
) -> str:
    """Wrap motion instructions with strict single-shot, locked-tripod living-painting guardrails."""
    if mode == "first-last" and not has_distinct_end_frame:
        transition_note = (
            "Animate smoothly from the opening frame back into the exact same closing frame "
            "as a seamless ambient loop. "
        )
    elif mode == "first-last" and has_distinct_end_frame:
        transition_note = (
            "Animate smoothly and continuously from the opening frame into the closing frame "
            "along natural paths with consistent identities and proportions. "
        )
    else:
        transition_note = "Animate continuously from the opening frame with steady calm pacing. "

    return (
        "Single continuous unbroken shot, NO scene cuts, strictly locked-off static tripod camera "
        "with ZERO pan, ZERO zoom, ZERO tilt, ZERO dolly, and ZERO camera drift. "
        f"{transition_note}"
        "Preserve the exact visual style, brushwork, paper or canvas texture, color palette, "
        "and composition of the source artwork on every frame. Keep all static buildings, roofs, "
        "windows, streetlamps, trees, hills, and ground surfaces completely frozen and rock-solid "
        "with zero warping, zero ground shifting, and zero texture shimmer. "
        f"Motion: {motion_prompt.strip()}."
    )


def _extract_interaction_video_bytes(response: dict) -> bytes:
    """Extract base64-encoded MP4 video bytes from a completed Interactions API response."""
    for step in response.get("steps", []):
        if step.get("type") == "model_output":
            for item in step.get("content", []):
                if item.get("type") == "video" and item.get("data"):
                    return base64.b64decode(item["data"])
    raise RuntimeError(
        "Interactions API completed without an inline video payload. "
        f"Status={response.get('status')}, keys={list(response.keys())}"
    )


def _poll_interaction(
    base_url: str,
    interaction_id: str,
    project_id: str,
    poll_interval_sec: float = 8.0,
    timeout_sec: float = 600.0,
) -> dict:
    """Poll a background Interactions API job until it reaches a terminal state."""
    poll_url = f"{base_url}/{interaction_id}"
    deadline = time.monotonic() + timeout_sec
    while True:
        if time.monotonic() > deadline:
            raise TimeoutError(
                f"Video interaction timed out after {timeout_sec:.0f}s: {interaction_id}"
            )
        if poll_interval_sec > 0:
            time.sleep(poll_interval_sec)
        result = _get_json(poll_url, project_id=project_id, timeout=300)
        status = result.get("status")
        if status == "completed":
            return result
        if status not in ("in_progress", "queued", "pending", None):
            raise RuntimeError(
                f"Video interaction {interaction_id} ended with status={status!r}: "
                f"{result.get('errors') or result.get('error') or result}"
            )


def generate_omni_loop(
    image_path: Path,
    motion_prompt: str,
    out_mp4: Path,
    mode: Literal["first-last", "crossfade"] = "first-last",
    last_image_path: Path | None = None,
    duration_sec: int = 8,
    resolution: str = "1080p",
    seed: int | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
    model: str = VIDEO_MODEL,
    poll_interval_sec: float = 8.0,
    timeout_sec: float = 600.0,
    meta_out: Path | None = None,
) -> Path:
    """
    Generate a locked-camera living-painting video clip via Vertex AI Interactions API
    (default model: gemini-omni-1.2-flash).

    - mode='first-last': pins both start and end frames (3–10s) for native loops or A->B transitions.
    - mode='crossfade': pins only the start frame (3–15s) for open-ended clips or crossfading.
    """
    if not image_path.exists():
        raise FileNotFoundError(f"Source painting not found: {image_path}")

    resolution = resolution.lower()
    if resolution not in ALLOWED_VIDEO_RESOLUTIONS:
        raise ValueError(
            f"Unsupported resolution={resolution!r}. Low-res 720p video drafts are disabled; "
            f"use one of {ALLOWED_VIDEO_RESOLUTIONS}."
        )

    max_dur = 10 if mode == "first-last" else 15
    if duration_sec < 3 or duration_sec > max_dur:
        raise ValueError(
            f"duration_sec={duration_sec} out of range for mode={mode!r} (supported: 3..{max_dur}s)."
        )

    start_b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    start_mime = _guess_image_mime(image_path)
    has_distinct_end = last_image_path is not None and last_image_path != image_path

    input_blocks: list[dict] = [
        {
            "type": "text",
            "text": build_omni_motion_prompt(
                motion_prompt,
                mode=mode,
                has_distinct_end_frame=has_distinct_end,
            ),
        },
        {"type": "image", "mime_type": start_mime, "data": start_b64},
    ]

    if mode == "first-last":
        if last_image_path is not None:
            if not last_image_path.exists():
                raise FileNotFoundError(f"Last-frame painting not found: {last_image_path}")
            end_b64 = base64.b64encode(last_image_path.read_bytes()).decode("ascii")
            end_mime = _guess_image_mime(last_image_path)
            input_blocks.append({"type": "image", "mime_type": end_mime, "data": end_b64})
        else:
            input_blocks.append({"type": "image", "mime_type": start_mime, "data": start_b64})

    gen_config: dict = {"video_config": {"task": "image_to_video"}}
    if seed is not None:
        gen_config["seed"] = int(seed)

    base_url = (
        f"https://aiplatform.googleapis.com/v1beta1/projects/{project_id}"
        f"/locations/global/interactions"
    )
    payload = {
        "model": model,
        "store": True,
        "background": True,
        "input": input_blocks,
        "response_format": [
            {
                "type": "video",
                "delivery": "inline",
                "aspect_ratio": "16:9",
                "resolution": resolution,
                "duration": f"{int(duration_sec)}s",
            }
        ],
        "generation_config": gen_config,
    }

    created = _post_json(base_url, payload, project_id=project_id, timeout=300)
    interaction_id = created.get("id")
    status = created.get("status")
    if status == "completed":
        result = created
    else:
        if not interaction_id:
            raise RuntimeError(f"Interactions API returned no interaction id: {created}")
        result = _poll_interaction(
            base_url=base_url,
            interaction_id=interaction_id,
            project_id=project_id,
            poll_interval_sec=poll_interval_sec,
            timeout_sec=timeout_sec,
        )

    video_bytes = _extract_interaction_video_bytes(result)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    out_mp4.write_bytes(video_bytes)

    if meta_out is not None:
        meta_out.parent.mkdir(parents=True, exist_ok=True)
        meta_payload = {
            "interaction_id": result.get("id") or interaction_id,
            "model": result.get("model", model),
            "status": result.get("status"),
            "usage": result.get("usage"),
            "video_bytes": len(video_bytes),
        }
        meta_out.write_text(json.dumps(meta_payload, indent=2) + "\n", encoding="utf-8")

    return out_mp4


def edit_omni_video(
    previous_interaction_id: str,
    edit_instructions: str,
    out_mp4: Path,
    duration_sec: int = 8,
    resolution: str = "1080p",
    project_id: str = DEFAULT_PROJECT_ID,
    model: str = VIDEO_MODEL,
    poll_interval_sec: float = 8.0,
    timeout_sec: float = 600.0,
) -> Path:
    """Apply a conversational multi-turn refinement to a stored video interaction."""
    base_url = (
        f"https://aiplatform.googleapis.com/v1beta1/projects/{project_id}"
        f"/locations/global/interactions"
    )
    payload = {
        "model": model,
        "previous_interaction_id": previous_interaction_id,
        "store": True,
        "background": True,
        "input": [{"type": "text", "text": edit_instructions.strip()}],
        "response_format": [
            {
                "type": "video",
                "delivery": "inline",
                "aspect_ratio": "16:9",
                "resolution": resolution,
                "duration": f"{int(duration_sec)}s",
            }
        ],
        "generation_config": {"video_config": {"task": "edit"}},
    }
    created = _post_json(base_url, payload, project_id=project_id, timeout=300)
    interaction_id = created.get("id")
    if created.get("status") == "completed":
        result = created
    else:
        if not interaction_id:
            raise RuntimeError(f"Interactions edit API returned no interaction id: {created}")
        result = _poll_interaction(
            base_url=base_url,
            interaction_id=interaction_id,
            project_id=project_id,
            poll_interval_sec=poll_interval_sec,
            timeout_sec=timeout_sec,
        )

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    out_mp4.write_bytes(_extract_interaction_video_bytes(result))
    return out_mp4


def build_veo_motion_prompt(motion_prompt: str) -> str:
    """Wrap motion instructions with strict locked-camera seamless ambient-loop guardrails."""
    return (
        "Completely locked-off static tripod camera with ZERO pan, ZERO zoom, ZERO tilt, "
        "ZERO dolly, and ZERO camera shake. Preserve the exact visual style, medium, texture, "
        "architecture, and composition of the source image with zero morphing or warping. "
        f"Subtle, calm, seamless ambient motion only: {motion_prompt.strip()}."
    )


def generate_veo_loop(
    image_path: Path,
    motion_prompt: str,
    out_mp4: Path,
    mode: Literal["first-last", "crossfade"] = "first-last",
    last_image_path: Path | None = None,
    duration_sec: int = 8,
    resolution: str = "1080p",
    project_id: str = DEFAULT_PROJECT_ID,
    location: str = DEFAULT_LOCATION,
    model: str = VEO_MODEL,
    poll_interval_sec: float = 10.0,
    timeout_sec: float = 600.0,
) -> Path:
    """
    Generate a locked-camera living-painting video clip via Vertex AI Veo.

    - mode='first-last': pins `lastFrame` to `last_image_path` (if provided) or `image_path` (native loop).
    - mode='crossfade': pins `image` only (no `lastFrame`), useful for open-ended clips or crossfading.
    """
    if not image_path.exists():
        raise FileNotFoundError(f"Source painting not found: {image_path}")

    resolution = resolution.lower()
    if resolution not in ALLOWED_VIDEO_RESOLUTIONS:
        raise ValueError(
            f"Unsupported resolution={resolution!r}. Low-res 720p video drafts are disabled; "
            f"use one of {ALLOWED_VIDEO_RESOLUTIONS}."
        )

    img_b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    mime = _guess_image_mime(image_path)
    image_obj = {"bytesBase64Encoded": img_b64, "mimeType": mime}

    instance: dict = {
        "prompt": build_veo_motion_prompt(motion_prompt),
        "image": image_obj,
    }
    if mode == "first-last":
        if last_image_path is not None:
            if not last_image_path.exists():
                raise FileNotFoundError(f"Last-frame painting not found: {last_image_path}")
            last_b64 = base64.b64encode(last_image_path.read_bytes()).decode("ascii")
            last_mime = _guess_image_mime(last_image_path)
            instance["lastFrame"] = {
                "bytesBase64Encoded": last_b64,
                "mimeType": last_mime,
            }
        else:
            instance["lastFrame"] = image_obj

    base_url = (
        f"https://{location}-aiplatform.googleapis.com/v1/projects/{project_id}"
        f"/locations/{location}/publishers/google/models/{model}"
    )
    payload = {
        "instances": [instance],
        "parameters": {
            "aspectRatio": "16:9",
            "durationSeconds": duration_sec,
            "resolution": resolution,
            "sampleCount": 1,
            "generateAudio": False,
        },
    }

    op = _post_json(f"{base_url}:predictLongRunning", payload, project_id=project_id)
    op_name = op.get("name")
    if not op_name:
        raise RuntimeError(f"Veo predictLongRunning returned no operation name: {op}")

    deadline = time.monotonic() + timeout_sec
    result: dict = op
    while not result.get("done"):
        if time.monotonic() > deadline:
            raise TimeoutError(f"Veo operation timed out after {timeout_sec:.0f}s: {op_name}")
        time.sleep(poll_interval_sec)
        result = _post_json(
            f"{base_url}:fetchPredictOperation",
            {"operationName": op_name},
            project_id=project_id,
        )

    if "error" in result:
        raise RuntimeError(f"Veo generation failed: {result['error']}")

    videos = result.get("response", {}).get("videos", [])
    if not videos:
        raise RuntimeError(f"Veo completed with no videos in response: {result}")

    video_entry = videos[0]
    video_b64 = video_entry.get("bytesBase64Encoded")
    if not video_b64:
        raise RuntimeError(
            "Veo returned a video without inline bytesBase64Encoded payload."
        )

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    out_mp4.write_bytes(base64.b64decode(video_b64))
    return out_mp4
