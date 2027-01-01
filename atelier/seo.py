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

# Technical audio/video jargon that must never appear in public YouTube copy.
_FORBIDDEN_JARGON_PATTERNS = re.compile(
    r"(-?\d+(\.\d+)?\s*LUFS\b|\bLUFS\b|\d+(\.\d+)?\s*kHz\b|\b\d{3,4}p\b|\bH\.?26[45]\b|\bHEVC\b|\bAAC\b|\bffmpeg\b|\bbitrate\b|\bcodec\b)",
    re.IGNORECASE,
)

# Duration phrases that belong on the thumbnail badge, not in the title.
_TITLE_DURATION_PATTERN = re.compile(
    r"\b\d+(\.\d+)?\s*(h|hr|hrs|hour|hours|min|mins|minute|minutes)\b",
    re.IGNORECASE,
)

_HASHTAG_PATTERN = re.compile(r"(?<![\w#])#\w+")

_TITLE_RESOLUTION_PATTERN = re.compile(r"\b(4K|8K|UHD|Ultra HD|HD)\b", re.IGNORECASE)

MAX_TITLE_CHARS = 70
TARGET_HASHTAGS = 3

DEFAULT_TAGS = [
    "frame tv art",
    "tv frame art",
    "ambient tv art",
    "art screensaver",
    "living painting",
    "cozy ambience",
    "cozy ambiance",
    "vintage jazz",
]


class EpisodeSEO(BaseModel):
    title: str
    description: str
    tags: list[str] = Field(default_factory=list)
    duration_label: str = "1 Hour"


def assert_no_model_names(text: str) -> None:
    match = _FORBIDDEN_MODEL_PATTERNS.search(text)
    if match:
        raise ValueError(
            f"Published metadata must not contain model names (found '{match.group(0)}')."
        )


def assert_no_tech_jargon(text: str) -> None:
    match = _FORBIDDEN_JARGON_PATTERNS.search(text)
    if match:
        raise ValueError(
            f"Published metadata must not contain technical jargon (found '{match.group(0)}')."
        )


def lint_seo(seo: EpisodeSEO) -> list[str]:
    """Return human-readable warnings for copy that breaks the packaging guidelines."""
    warnings: list[str] = []
    if len(seo.title) > MAX_TITLE_CHARS:
        warnings.append(
            f"Title is {len(seo.title)} characters; keep it <= {MAX_TITLE_CHARS} (~60 show in mobile search)."
        )
    duration = _TITLE_DURATION_PATTERN.search(seo.title)
    if duration:
        warnings.append(
            f"Title contains a duration ('{duration.group(0)}'); YouTube already shows it on the thumbnail."
        )
    resolution = _TITLE_RESOLUTION_PATTERN.search(seo.title)
    if resolution:
        warnings.append(
            f"Title contains a resolution claim ('{resolution.group(0)}'); leave it out."
        )
    hashtags = _HASHTAG_PATTERN.findall(seo.description)
    if len(hashtags) != TARGET_HASHTAGS:
        warnings.append(
            f"Description has {len(hashtags)} hashtags; use exactly {TARGET_HASHTAGS} specific ones."
        )
    return warnings


def generate_seo_metadata(
    title: str,
    scene_summary: str,
    duration_label: str = "1 Hour",
    tags: list[str] | None = None,
) -> EpisodeSEO:
    """Build clean long-form YouTube metadata with zero model names or technical jargon.

    The title and description are published verbatim: the finisher writes the full,
    finished copy (see the atelier-finisher skill), so nothing is auto-appended.
    """
    clean_title = title.strip()
    description = scene_summary.strip() + "\n"
    cleaned_tags = [t.strip() for t in (tags or []) if t.strip()]
    merged_tags = list(dict.fromkeys(cleaned_tags or DEFAULT_TAGS))

    for field_text in (clean_title, description, " ".join(merged_tags)):
        assert_no_model_names(field_text)
        assert_no_tech_jargon(field_text)

    return EpisodeSEO(
        title=clean_title,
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
        f"DESCRIPTION:\n{seo.description}\n"
        f"TAGS:\n{', '.join(seo.tags)}\n"
    )
    txt_path.write_text(txt_content, encoding="utf-8")
    return json_path, txt_path
