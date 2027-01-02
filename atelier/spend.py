"""Automatic per-episode spend ledger (`workspace/<slug>/spend.json`) for Atelier."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from atelier.config import DEFAULT_WORKSPACE

IMAGE_COST_USD_DEFAULT = 0.04
IMAGE_COST_BY_SIZE_USD: dict[str, float] = {
    "1K": 0.067,
    "2K": 0.101,
    "4K": 0.15,
}

VIDEO_COST_PER_SEC_USD: dict[str, dict[str, float]] = {
    "kling": {"1080p": 0.235, "4k": 0.549},
    "seedance": {"1080p": 0.41, "4k": 0.41},
    "omni": {"1080p": 0.10, "4k": 0.10},
    "veo": {"1080p": 0.40, "4k": 0.40},
}


def estimate_cost_usd(
    command: str,
    model: str,
    parameters: dict[str, Any] | None = None,
) -> float:
    """Estimate USD cost for a paid Atelier API call."""
    params = parameters or {}
    if command in ("painting", "edit", "extract-asset"):
        size = str(params.get("image_size", "")).strip().upper()
        if size in IMAGE_COST_BY_SIZE_USD:
            return round(IMAGE_COST_BY_SIZE_USD[size], 4)
        return round(IMAGE_COST_USD_DEFAULT, 4)

    if command in ("animate", "veo-loop"):
        duration_sec = float(params.get("duration_sec", 15))
        resolution = str(params.get("resolution", "1080p")).lower()
        backend = str(params.get("backend", "")).lower()
        model_low = model.lower()
        if not backend:
            if "kling" in model_low:
                backend = "kling"
            elif "seedance" in model_low:
                backend = "seedance"
            elif "omni" in model_low:
                backend = "omni"
            elif "veo" in model_low:
                backend = "veo"
        rates = VIDEO_COST_PER_SEC_USD.get(backend, VIDEO_COST_PER_SEC_USD["kling"])
        rate = rates.get(resolution, rates["1080p"])
        return round(duration_sec * rate, 4)

    return 0.0


def resolve_spend_log_path(
    out_path: Path,
    workspace_root: Path | None = None,
    explicit_path: Path | None = None,
) -> tuple[Path, str]:
    """
    Resolve the episode spend ledger path (`workspace/<slug>/spend.json`) and episode slug.

    Priority:
      1. `explicit_path` (from `--spend-log`)
      2. `ATELIER_SPEND_LOG` environment variable
      3. `workspace/<slug>/spend.json` when `out_path` lives under `workspace_root` (or any `workspace/<slug>/...` path)
      4. Fallback: `<out_path.parent>/spend.json`
    """
    if explicit_path is not None:
        return explicit_path, explicit_path.parent.name or "episode"

    env_override = os.environ.get("ATELIER_SPEND_LOG", "").strip()
    if env_override:
        p = Path(env_override)
        return p, p.parent.name or "episode"

    ws_root = (workspace_root or DEFAULT_WORKSPACE).resolve()
    out_resolved = out_path.resolve()

    try:
        rel = out_resolved.relative_to(ws_root)
        if len(rel.parts) >= 2:
            slug = rel.parts[0]
            return ws_root / slug / "spend.json", slug
    except ValueError:
        pass

    parts = out_resolved.parts
    if "workspace" in parts:
        ws_idx = len(parts) - 1 - parts[::-1].index("workspace")
        if ws_idx + 2 < len(parts):
            slug = parts[ws_idx + 1]
            ws_dir = Path(*parts[: ws_idx + 1])
            return ws_dir / slug / "spend.json", slug

    parent = out_path.parent
    return parent / "spend.json", parent.name or "episode"


def load_spend_ledger(spend_log_path: Path) -> dict[str, Any]:
    """Load an existing spend ledger JSON, or return an empty structure if absent."""
    if not spend_log_path.exists():
        return {
            "episode": spend_log_path.parent.name or "episode",
            "total_usd": 0.0,
            "entries": [],
        }
    return json.loads(spend_log_path.read_text(encoding="utf-8"))


def record_spend(
    command: str,
    provider: str,
    model: str,
    out_path: Path,
    parameters: dict[str, Any] | None = None,
    estimated_usd: float | None = None,
    spend_log_path: Path | None = None,
    workspace_root: Path | None = None,
) -> dict[str, Any]:
    """Append a paid API call entry to `workspace/<slug>/spend.json` and return updated summary."""
    log_path, slug = resolve_spend_log_path(
        out_path=out_path,
        workspace_root=workspace_root,
        explicit_path=spend_log_path,
    )
    params = dict(parameters or {})
    cost = round(
        float(estimated_usd)
        if estimated_usd is not None
        else estimate_cost_usd(command=command, model=model, parameters=params),
        4,
    )

    ledger = load_spend_ledger(log_path)
    entries: list[dict[str, Any]] = list(ledger.get("entries", []))
    entry: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "command": command,
        "provider": provider,
        "model": model,
        "output": str(out_path),
        "parameters": params,
        "estimated_usd": cost,
    }
    entries.append(entry)
    total_usd = round(sum(float(e.get("estimated_usd", 0.0)) for e in entries), 4)

    payload = {
        "episode": slug,
        "total_usd": total_usd,
        "entries": entries,
    }
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    return {
        "spend_log": log_path,
        "episode": slug,
        "entry": entry,
        "total_usd": total_usd,
        "entry_count": len(entries),
    }


def format_spend_summary(record: dict[str, Any]) -> str:
    """Format a concise one-line spend log summary for CLI stdout."""
    entry = record["entry"]
    count = int(record["entry_count"])
    noun = "call" if count == 1 else "calls"
    return (
        f"Spend logged: +${float(entry['estimated_usd']):.2f} "
        f"({entry['command']} / {entry['model']}) | "
        f"Episode '{record['episode']}' cumulative spend: "
        f"${float(record['total_usd']):.2f} ({count} {noun}) -> {record['spend_log']}"
    )
