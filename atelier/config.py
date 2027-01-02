"""Configuration and defaults for the Atelier CLI toolkit."""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WORKSPACE = Path(os.environ.get("ATELIER_WORKSPACE", str(REPO_ROOT / "workspace")))
DEFAULT_CATALOG_PATH = REPO_ROOT / "library" / "catalog.json"

DEFAULT_PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "atelier-living-art")
DEFAULT_LOCATION = os.environ.get("GCP_LOCATION", "us-central1")

IMAGE_MODEL = os.environ.get("ATELIER_IMAGE_MODEL", "gemini-3.1-flash-image")
FAL_KLING_MODEL = os.environ.get("ATELIER_KLING_MODEL", "kling/v4/image-to-video")
FAL_SEEDANCE_MODEL = os.environ.get(
    "ATELIER_SEEDANCE_MODEL", "bytedance/seedance-2.6/flash/image-to-video"
)
VIDEO_MODEL = os.environ.get("ATELIER_VIDEO_MODEL", "gemini-omni-1.2-flash")
VEO_MODEL = os.environ.get("ATELIER_VEO_MODEL", "veo-3.1-generate-001")

ALLOWED_IMAGE_SIZES: tuple[str, ...] = ("1K", "2K", "4K")
DEFAULT_IMAGE_SIZE = os.environ.get("ATELIER_IMAGE_SIZE", "4K").upper()
ALLOWED_VIDEO_RESOLUTIONS: tuple[str, ...] = ("1080p", "4k")

DEFAULT_DRIVE_ROOT_ID = os.environ.get(
    "ATELIER_DRIVE_ROOT_ID", "1n-LaixohyLugnPA4MMIGi3Pn0ZKXdKWl"
)

DURATION_PRESETS_SEC: dict[str, float] = {
    "10m": 600.0,
    "1h": 3600.0,
    "3h": 10800.0,
}
