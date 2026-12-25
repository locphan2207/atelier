"""Reusable asset library catalog (`library/catalog.json`) backed by Google Drive `Atelier/Library/`."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from atelier.config import DEFAULT_CATALOG_PATH
from atelier.drive import download_file

AssetCategory = Literal["characters", "houses", "props", "music"]


class DriveFolders(BaseModel):
    root: str
    library: str
    characters: str
    houses: str
    props: str
    music: str

    def folder_id_for(self, category: AssetCategory) -> str:
        return getattr(self, category)


class LibraryAsset(BaseModel):
    id: str
    category: AssetCategory
    name: str
    filename: str
    style: str = ""
    tags: list[str] = Field(default_factory=list)
    prompt: str = ""
    drive_file_id: str
    drive_url: str
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    notes: str = ""


class LibraryCatalog(BaseModel):
    version: int = 1
    drive_folders: DriveFolders
    assets: list[LibraryAsset] = Field(default_factory=list)


def load_catalog(catalog_path: Path = DEFAULT_CATALOG_PATH) -> LibraryCatalog:
    data = json.loads(catalog_path.read_text(encoding="utf-8"))
    return LibraryCatalog.model_validate(data)


def save_catalog(catalog: LibraryCatalog, catalog_path: Path = DEFAULT_CATALOG_PATH) -> Path:
    catalog_path.parent.mkdir(parents=True, exist_ok=True)
    catalog_path.write_text(
        json.dumps(catalog.model_dump(), indent=2) + "\n", encoding="utf-8"
    )
    return catalog_path


def register_asset(
    asset: LibraryAsset,
    catalog_path: Path = DEFAULT_CATALOG_PATH,
) -> LibraryCatalog:
    """Upsert an asset entry by `id` in `library/catalog.json`."""
    catalog = load_catalog(catalog_path)
    catalog.assets = [a for a in catalog.assets if a.id != asset.id]
    catalog.assets.append(asset)
    save_catalog(catalog, catalog_path)
    return catalog


def list_assets(
    catalog_path: Path = DEFAULT_CATALOG_PATH,
    category: AssetCategory | None = None,
    style: str | None = None,
    tag: str | None = None,
) -> list[LibraryAsset]:
    catalog = load_catalog(catalog_path)
    results = catalog.assets
    if category:
        results = [a for a in results if a.category == category]
    if style:
        s_low = style.lower()
        results = [a for a in results if s_low in a.style.lower()]
    if tag:
        t_low = tag.lower()
        results = [a for a in results if any(t_low == t.lower() for t in a.tags)]
    return results


def get_asset(asset_id: str, catalog_path: Path = DEFAULT_CATALOG_PATH) -> LibraryAsset:
    catalog = load_catalog(catalog_path)
    for asset in catalog.assets:
        if asset.id == asset_id:
            return asset
    raise KeyError(f"Asset '{asset_id}' not found in {catalog_path}")


def download_asset(
    asset_id: str,
    dest_dir: Path,
    catalog_path: Path = DEFAULT_CATALOG_PATH,
) -> Path:
    asset = get_asset(asset_id, catalog_path=catalog_path)
    out_path = dest_dir / asset.filename
    return download_file(asset.drive_file_id, out_path)
