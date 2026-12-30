"""YouTube SEO metadata generator for Atelier episodes (strictly zero model names)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from pydantic import BaseModel, Field

_FORBIDDEN_MODEL_PATTERNS = re.compile(
    r"\b(veo[\s\-0-9.]*|imagen[\s\-0-9.]*|gemini[\s\-0-9.]*|lyria[\s\-0-9.]*|claude[\s\-0-9.]*|gpt[\s\-0-9.]*|seedance[\s\-0-9.]*|kling[\s\-0-9.]*|magi[\s\-]?2|midjourney|sora|runway)\b",
    re.IGNORECASE,
)


class EpisodeSEO(BaseModel):
    title: str
    short_title: str
    description: str
    tags: list[str] = Field(default_factory=list)
    duration_label: str = "1 Hour"


def assert_no_model_names(text: str) -> None:
    match = _FORBIDDEN_MODEL_PATTERNS.search(text)
    if match:
        raise ValueError(
            f"Published metadata must not contain model names (found '{match.group(0)}')."
        )


def generate_seo_metadata(
    title: str,
    scene_summary: str,
    mood: str = "Cozy Vintage Jazz & Living Painting Ambience",
    duration_label: str = "1 Hour",
    tags: list[str] | None = None,
) -> EpisodeSEO:
    """Build clean YouTube long-form & Shorts SEO metadata with zero model names."""
    clean_title = f"{title.strip()} | {duration_label} {mood.strip()}"
    short_title = f"{title.strip()} #livingpainting #ambientart #cozyjazz"

    default_tags = [
        "living painting",
        "ambient tv art",
        "cozy vintage jazz",
        "relaxing art tv",
        "frame tv art",
        "background jazz",
        "study music",
        "cozy ambience",
    ]
    merged_tags = list(dict.fromkeys([*(tags or []), *default_tags]))

    description = (
        f"{scene_summary.strip()}\n\n"
        f"Designed for living room TVs, cozy evenings, reading, studying, and unwinding.\n"
        f"Enjoy {duration_label.lower()} of gentle animated painting ambience paired with warm, "
        f"loudness-normalized instrumental vintage jazz.\n\n"
        f"Audio mastered to -15 LUFS (48 kHz stereo) for comfortable all-evening listening.\n"
    )

    for field_text in (clean_title, short_title, description, " ".join(merged_tags)):
        assert_no_model_names(field_text)

    return EpisodeSEO(
        title=clean_title,
        short_title=short_title,
        description=description,
        tags=merged_tags,
        duration_label=duration_label,
    )


def write_seo_files(seo: EpisodeSEO, out_dir: Path) -> tuple[Path, Path]:
    """Write `metadata.json` and human-readable `metadata.txt`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "metadata.json"
    txt_path = out_dir / "metadata.txt"

    json_path.write_text(json.dumps(seo.model_dump(), indent=2) + "\n", encoding="utf-8")
    txt_content = (
        f"TITLE:\n{seo.title}\n\n"
        f"SHORTS TITLE:\n{seo.short_title}\n\n"
        f"DESCRIPTION:\n{seo.description}\n"
        f"TAGS:\n{', '.join(seo.tags)}\n"
    )
    txt_path.write_text(txt_content, encoding="utf-8")
    return json_path, txt_path
