"""Google Drive CLI integration for Atelier (`Atelier/` and `Atelier/Library/`)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from atelier.config import DEFAULT_DRIVE_ROOT_ID


def _run_gdrive(args: list[str]) -> str:
    res = subprocess.run(["gdrive", *args], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(
            f"gdrive {' '.join(args)} failed (exit {res.returncode}): {res.stderr.strip() or res.stdout.strip()}"
        )
    return res.stdout.strip()


def _parse_id_from_output(output: str) -> str:
    # Handle JSON output first
    try:
        data = json.loads(output)
        if isinstance(data, dict) and data.get("id"):
            return str(data["id"])
    except json.JSONDecodeError:
        pass
    # Fallback regex for "(ID: <id>)" or "ID: <id>"
    match = re.search(r"ID:\s*([A-Za-z0-9_-]+)", output)
    if match:
        return match.group(1)
    raise RuntimeError(f"Could not parse Google Drive file ID from output: {output}")


def ensure_subfolder(name: str, parent_id: str = DEFAULT_DRIVE_ROOT_ID) -> str:
    """Return existing subfolder ID under `parent_id`, or create it if absent."""
    raw = _run_gdrive(
        [
            "readonly",
            "search",
            "--name-exact",
            name,
            "--parent-id",
            parent_id,
            "--type",
            "folder",
            "--json",
        ]
    )
    items = json.loads(raw) if raw else []
    if items:
        return str(items[0]["id"])
    out = _run_gdrive(["mutate", "mkdir", name, "--parent", parent_id])
    return _parse_id_from_output(out)


def upload_file(local_path: Path, parent_id: str = DEFAULT_DRIVE_ROOT_ID) -> tuple[str, str]:
    """Upload `local_path` to Google Drive folder `parent_id`. Returns `(file_id, web_url)`."""
    if not local_path.exists():
        raise FileNotFoundError(f"Cannot upload missing file: {local_path}")
    out = _run_gdrive(["mutate", "upload", str(local_path), "--parent", parent_id])
    file_id = _parse_id_from_output(out)
    web_url = f"https://drive.google.com/file/d/{file_id}/view"
    return file_id, web_url


def download_file(file_id: str, out_path: Path) -> Path:
    """Download a Google Drive file by ID to `out_path`."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    _run_gdrive(["readonly", "download", file_id, "--out", str(out_path)])
    return out_path
