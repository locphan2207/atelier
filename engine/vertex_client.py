"""
Vertex AI generative client for Atelier (Google Cloud project: atelier-living-art).
Handles:
  - Empty-road vintage impasto oil painting generation
  - Style-matched vehicle & sidewalk walker chroma-key sprite generation
  - Instrumental vintage jazz soundtrack track generation
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "atelier-living-art")
DEFAULT_LOCATION = os.environ.get("GCP_LOCATION", "us-central1")
IMAGE_ENDPOINT_MODEL = os.environ.get("ATELIER_IMAGE_MODEL", "gemini-3.1-flash-image")
MUSIC_ENDPOINT_MODEL = os.environ.get("ATELIER_MUSIC_MODEL", "lyria-002")


def _get_access_token() -> str:
    # 1. On Cloud Run / GCE, fetch short-lived ADC token directly from the metadata server
    if os.environ.get("K_SERVICE") or os.environ.get("GOOGLE_CLOUD_WORKSTATIONS"):
        meta_req = urllib.request.Request(
            "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token",
            headers={"Metadata-Flavor": "Google"},
            method="GET",
        )
        with urllib.request.urlopen(meta_req, timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8"))["access_token"]
    # 2. Local developer workstation fallback via gcloud CLI
    return subprocess.check_output(
        ["gcloud", "auth", "print-access-token", "--quiet"], text=True
    ).strip()


def _post_json(url: str, payload: dict, project_id: str, timeout: int = 120) -> dict:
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
        raise RuntimeError(f"Vertex AI HTTP {exc.code}: {body[:500]}") from exc


def _guess_image_mime(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in (".jpg", ".jpeg"):
        return "image/jpeg"
    if ext == ".webp":
        return "image/webp"
    return "image/png"


def _load_image_part(path: Path) -> dict:
    return {
        "inlineData": {
            "mimeType": _guess_image_mime(path),
            "data": base64.b64encode(path.read_bytes()).decode("ascii"),
        }
    }


def generate_empty_boulevard(
    theme_prompt: str,
    out_path: Path,
    project_id: str = DEFAULT_PROJECT_ID,
    reference_image_path: Path | None = None,
    empty_foreground: bool = True,
) -> Path:
    """Generate a 16:9 full-bleed painterly scene canvas, optionally matching an attached reference artwork."""
    parts: list[dict] = []
    style_prefix = ""
    if reference_image_path is not None and reference_image_path.exists():
        parts.append(_load_image_part(reference_image_path))
        style_prefix = (
            "Create an ORIGINAL 16:9 full-bleed painting that closely matches the exact artistic medium, "
            "brushwork, texture, color temperature, patina, and lighting of the attached reference artwork "
            "(original composition, not a direct copy). Follow these scene instructions carefully:\n"
        )

    foreground_note = (
        " Keep the foreground road, sidewalk, or open snowy square completely EMPTY of people, pedestrians, "
        "dogs, and vehicles so animated subjects can be composited cleanly."
        if empty_foreground
        else ""
    )
    full_prompt = (
        f"{style_prefix}{theme_prompt.strip()}.{foreground_note} "
        f"Edge-to-edge full-bleed 16:9 composition, strictly NO white paper margin, NO picture frame border, "
        f"and NO watermarks."
    )
    parts.append({"text": full_prompt})

    url = (
        f"https://aiplatform.googleapis.com/v1/projects/{project_id}"
        f"/locations/global/publishers/google/models/{IMAGE_ENDPOINT_MODEL}:generateContent"
    )
    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {"aspectRatio": "16:9"},
        },
    }
    data = _post_json(url, payload, project_id=project_id)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    for cand in data.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            inline = part.get("inlineData")
            if inline and inline.get("data"):
                out_path.write_bytes(base64.b64decode(inline["data"]))
                return out_path
    raise RuntimeError("Vertex AI did not return an image payload.")


SPRITE_PRESETS: list[dict[str, str]] = [
    {
        "id": "delivery_van",
        "label": "Holiday Delivery Van",
        "kind": "car",
        "subtype": "delivery_van",
        "prompt": "1950s deep pine-green Parisian holiday delivery van with cream trim, crimson wreath on the grille, warm brass headlights, and snow-dusted roof",
    },
    {
        "id": "parisian_taxi",
        "label": "Classic Parisian Taxi",
        "kind": "car",
        "subtype": "parisian_taxi",
        "prompt": "1950s classic black-and-ochre Parisian taxi with glowing golden roof TAXI lantern, rounded fenders, chrome grille, and warm round headlights",
    },
    {
        "id": "holiday_bus",
        "label": "Festive Vintage Bus",
        "kind": "car",
        "subtype": "holiday_bus",
        "prompt": "1950s burgundy-and-cream European vintage city bus with warm glowing golden passenger windows, festive front garland, and snow-capped roof",
    },
    {
        "id": "horse_carriage",
        "label": "Horse-Drawn Carriage",
        "kind": "car",
        "subtype": "horse_carriage",
        "prompt": "vintage midnight-navy and antique-brass horse-drawn winter carriage with glowing warm side lanterns, spoked wheels, and harnessed chestnut horse",
    },
    {
        "id": "walker_couple",
        "label": "Strolling Winter Couple",
        "kind": "walker",
        "subtype": "walker_couple",
        "prompt": "cozy 1950s Parisian couple strolling arm-in-arm in tailored navy and teal wool winter overcoats, scarves, beret, and winter boots",
    },
    {
        "id": "walker_gentleman",
        "label": "Gentleman in Overcoat",
        "kind": "walker",
        "subtype": "walker_solo",
        "prompt": "1950s European gentleman strolling in a warm camel wool overcoat, burgundy scarf, dark fedora hat, leather satchel, and winter boots",
    },
    {
        "id": "walker_lady",
        "label": "Lady in Crimson Coat",
        "kind": "walker",
        "subtype": "walker_solo",
        "prompt": "1950s Parisian lady strolling in a flared crimson wool winter coat with cream fur collar, beret, handbag, and winter boots",
    },
    {
        "id": "vintage_tram",
        "label": "Crimson Vintage Tram",
        "kind": "tram",
        "subtype": "tram",
        "prompt": "1950s crimson-and-cream European vintage streetcar trolley with glowing golden passenger windows, brass headlight, snow-capped roof, and pantograph pole",
    },
]


def build_sprite_prompt(
    subject_prompt: str,
    kind: str,
    subtype: str | None = None,
) -> tuple[str, str]:
    """Build a style-matched chroma-key sprite prompt and aspect ratio for vehicles or walkers."""
    if kind == "walker" or subtype in ("walker_couple", "walker_solo"):
        angle_spec = (
            "elevated three-quarter front view walking calmly forward down-right in vintage 1950s winter coats "
            "and scarves, full body including boots, painted in thick opaque impasto oil brushwork"
        )
        aspect = "1:1"
    elif kind == "tram" or subtype == "tram":
        angle_spec = (
            "elevated three-quarter front-left view facing down-right with warm glowing golden passenger windows, "
            "snowy curved roof, brass headlight, and pantograph pole, thick opaque impasto oil brushwork"
        )
        aspect = "16:9"
    elif subtype == "delivery_van":
        angle_spec = (
            "high-angle elevated nearly front-on view (about 85% front grille and tall boxy cab, glowing round brass "
            "headlights, split windshield, festive grille wreath, snow-dusted roof, slight 15-degree side peek pointing "
            "down-right), thick opaque impasto oil brushwork"
        )
        aspect = "1:1"
    elif subtype == "parisian_taxi":
        angle_spec = (
            "high-angle elevated nearly front-on view (about 85% front grille, glowing yellow roof TAXI lantern, "
            "rounded vintage fenders, both warm round headlights, snow-dusted hood, slight 15-degree side peek pointing "
            "down-right), thick opaque impasto oil brushwork"
        )
        aspect = "1:1"
    elif subtype == "holiday_bus":
        angle_spec = (
            "high-angle elevated nearly front-on view (tall vintage coach front with illuminated destination board, "
            "wide warm glowing windshield and passenger windows, festive garland, snow-capped roof, slight 15-degree "
            "side peek pointing down-right), thick opaque impasto oil brushwork"
        )
        aspect = "1:1"
    elif subtype == "horse_carriage":
        angle_spec = (
            "high-angle elevated nearly front-on view (harnessed horse leading a vintage enclosed winter carriage with "
            "warm glowing brass side lanterns, spoked wheels, and snow-dusted roof, slight 15-degree side peek pointing "
            "down-right), thick opaque impasto oil brushwork"
        )
        aspect = "1:1"
    else:
        angle_spec = (
            "high-angle elevated nearly front-on view (about 85% front grille, both glowing round headlights, "
            "windshield, snow-dusted hood and roof, slight 15-degree side peek pointing down-right), "
            "thick opaque impasto oil brushwork"
        )
        aspect = "1:1"

    full_prompt = (
        f"A single {subject_prompt}, seen from a {angle_spec}. "
        f"Isolated centered on a 100% flat, uniform, solid pure bright neon green (#00FF00) background with "
        f"ZERO street, ZERO snow on the ground, ZERO cast shadow, ZERO buildings, and sharp clean outer edges."
    )
    return full_prompt, aspect


def generate_chroma_sprite(
    subject_prompt: str,
    kind: str,
    out_path: Path,
    project_id: str = DEFAULT_PROJECT_ID,
    subtype: str | None = None,
    reference_image_paths: list[Path] | None = None,
) -> Path:
    """Generate a style-matched isolated painterly vehicle or walker on pure #00FF00 chroma key."""
    full_prompt, aspect = build_sprite_prompt(subject_prompt, kind=kind, subtype=subtype)
    parts: list[dict] = []
    valid_refs = [p for p in (reference_image_paths or []) if p is not None and p.exists()]
    if valid_refs:
        for ref_path in valid_refs[:2]:
            parts.append(_load_image_part(ref_path))
        full_prompt = (
            "Match the EXACT artistic medium, brushwork, paper/canvas texture, muted color palette, "
            "soft hand-painted edges, and lighting of the attached reference artwork(s). "
            f"{full_prompt}"
        )
    parts.append({"text": full_prompt})

    url = (
        f"https://aiplatform.googleapis.com/v1/projects/{project_id}"
        f"/locations/global/publishers/google/models/{IMAGE_ENDPOINT_MODEL}:generateContent"
    )
    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {"aspectRatio": aspect},
        },
    }
    data = _post_json(url, payload, project_id=project_id)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    for cand in data.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            inline = part.get("inlineData")
            if inline and inline.get("data"):
                out_path.write_bytes(base64.b64decode(inline["data"]))
                return out_path
    raise RuntimeError("Vertex AI did not return a sprite payload.")


def generate_jazz_track(
    music_prompt: str,
    out_wav: Path,
    project_id: str = DEFAULT_PROJECT_ID,
    location: str = DEFAULT_LOCATION,
) -> Path:
    """Generate a cozy instrumental vintage jazz track via Vertex AI music endpoint."""
    url = (
        f"https://{location}-aiplatform.googleapis.com/v1/projects/{project_id}"
        f"/locations/{location}/publishers/google/models/{MUSIC_ENDPOINT_MODEL}:predict"
    )
    payload = {
        "instances": [
            {
                "prompt": music_prompt,
                "negative_prompt": "vocals, singing, lyrics, harsh distortion, rock, electronic",
            }
        ],
        "parameters": {"sample_count": 1},
    }
    data = _post_json(url, payload, project_id=project_id)
    preds = data.get("predictions", [])
    if not preds:
        raise RuntimeError("Vertex AI music endpoint returned no predictions.")
    audio_b64 = preds[0].get("bytesBase64Encoded") or preds[0].get("audioContent")
    if not audio_b64:
        raise RuntimeError("Vertex AI music prediction missing audio bytes.")
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    out_wav.write_bytes(base64.b64decode(audio_b64))
    return out_wav
