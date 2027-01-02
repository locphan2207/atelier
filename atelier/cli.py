"""Command-line interface for Atelier (Chat-First Living Painting Pipeline)."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from atelier.assets import extract_transparent_asset
from atelier.audio import (
    AudioMasteringConfig,
    export_vertical_short,
    master_soundtrack,
    mux_long_form,
    probe_duration,
)
from atelier.catalog import (
    LibraryAsset,
    download_asset,
    list_assets,
    load_catalog,
    register_asset,
)
from PIL import Image

from atelier.config import (
    ALLOWED_IMAGE_SIZES,
    ALLOWED_VIDEO_RESOLUTIONS,
    DEFAULT_CATALOG_PATH,
    DEFAULT_DRIVE_ROOT_ID,
    DEFAULT_IMAGE_SIZE,
    DEFAULT_LOCATION,
    DEFAULT_PROJECT_ID,
    DEFAULT_WORKSPACE,
    DURATION_PRESETS_SEC,
    FAL_KLING_MODEL,
    FAL_SEEDANCE_MODEL,
    IMAGE_MODEL,
    VEO_MODEL,
    VIDEO_MODEL,
)
from atelier.drive import (
    download_file,
    ensure_subfolder,
    find_subfolder,
    list_folder,
    update_file,
    upload_file,
)
from atelier.fal import generate_fal_loop
from atelier.seo import EpisodeSEO, generate_seo_metadata, lint_seo, write_seo_files
from atelier.spend import format_spend_summary, record_spend
from atelier.thumbnail import (
    DEFAULT_PRESET,
    INK_COLORS,
    MAX_YOUTUBE_THUMBNAIL_BYTES,
    THUMBNAIL_PRESETS,
    create_editorial_thumbnail,
    render_preset_comparison_sheet,
)
from atelier.vertex import (
    edit_painting,
    generate_isolated_asset,
    generate_omni_loop,
    generate_painting,
    generate_veo_loop,
)
from atelier.video import (
    apply_slim_frame,
    build_crossfade_loop,
    export_thumbnail,
    inspect_frames,
    inspect_painting,
)
from atelier.youtube import (
    CATEGORY_MUSIC,
    DEFAULT_CHUNK_BYTES,
    PRIVACY_CHOICES,
    YouTubeClient,
    YouTubeError,
    build_video_body,
    upload_video,
)


def parse_duration_sec(value: str) -> float:
    """Parse duration presets ('10m', '1h', '3h') or numeric seconds."""
    low = value.strip().lower()
    if low in DURATION_PRESETS_SEC:
        return DURATION_PRESETS_SEC[low]
    if low.endswith("h"):
        return float(low[:-1]) * 3600.0
    if low.endswith("m"):
        return float(low[:-1]) * 60.0
    if low.endswith("s"):
        return float(low[:-1])
    return float(low)


def _duration_label(sec: float) -> str:
    if sec >= 3600 and abs(sec % 3600) < 1.0:
        hrs = int(round(sec / 3600))
        return "1 Hour" if hrs == 1 else f"{hrs} Hours"
    if sec >= 60 and abs(sec % 60) < 1.0:
        mins = int(round(sec / 60))
        return f"{mins} Minutes"
    return f"{int(round(sec))} Seconds"


def _parse_tags(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [t.strip() for t in raw.split(",") if t.strip()]


def _image_dimensions_label(path: Path) -> str:
    try:
        with Image.open(path) as im:
            return f"{im.width}x{im.height}"
    except Exception:
        return "unknown"


def _print_painting_inspection(info: dict[str, object]) -> None:
    status = "OK (>=4K)" if info["is_4k"] else "WARNING (<4K)"
    print(
        f"Painting 100% TV-scale QA ({info['width']}x{info['height']} — {status}): "
        f"sheet={info['sheet']}"
    )
    for cp in info["crops"]:  # type: ignore[union-attr]
        print(f"  - {cp}")


def cmd_painting(args: argparse.Namespace) -> int:
    refs = [Path(r) for r in (args.ref or [])]
    out = generate_painting(
        scene_prompt=args.prompt,
        out_path=Path(args.out),
        style=args.style,
        reference_images=refs,
        aspect_ratio=args.aspect_ratio,
        image_size=args.size,
        project_id=args.project_id,
    )
    dims = _image_dimensions_label(out)
    print(f"Painting saved: {out} ({dims}, requested {args.size})")
    if getattr(args, "inspect_dir", None):
        _print_painting_inspection(inspect_painting(out, Path(args.inspect_dir)))
    rec = record_spend(
        command="painting",
        provider="vertex",
        model=IMAGE_MODEL,
        out_path=out,
        parameters={
            "aspect_ratio": args.aspect_ratio,
            "image_size": args.size,
            "dimensions": dims,
            "ref_count": len(refs),
            "style": args.style,
        },
        spend_log_path=Path(args.spend_log) if args.spend_log else None,
    )
    print(format_spend_summary(rec))
    return 0


def cmd_edit(args: argparse.Namespace) -> int:
    source_image = Path(args.image)
    out = edit_painting(
        source_image=source_image,
        edit_instructions=args.instructions,
        out_path=Path(args.out),
        aspect_ratio=args.aspect_ratio,
        image_size=args.size,
        project_id=args.project_id,
    )
    dims = _image_dimensions_label(out)
    print(f"Edited painting saved: {out} ({dims}, requested {args.size})")
    if getattr(args, "inspect_dir", None):
        _print_painting_inspection(inspect_painting(out, Path(args.inspect_dir)))
    rec = record_spend(
        command="edit",
        provider="vertex",
        model=IMAGE_MODEL,
        out_path=out,
        parameters={
            "source_image": str(source_image),
            "aspect_ratio": args.aspect_ratio,
            "image_size": args.size,
            "dimensions": dims,
        },
        spend_log_path=Path(args.spend_log) if args.spend_log else None,
    )
    print(format_spend_summary(rec))
    return 0


def cmd_extract_asset(args: argparse.Namespace) -> int:
    out_png = Path(args.out)
    paid_generation = False
    if args.input:
        raw_path = Path(args.input)
    elif args.prompt:
        raw_path = out_png.with_name(f"{out_png.stem}_raw_chroma.png")
        generate_isolated_asset(
            subject_prompt=args.prompt,
            category=args.category,
            out_path=raw_path,
            style=args.style,
            reference_images=[Path(r) for r in (args.ref or [])],
            aspect_ratio=args.aspect_ratio,
            project_id=args.project_id,
        )
        paid_generation = True
    else:
        raise ValueError("Provide either --input <existing_chroma_image> or --prompt <subject>.")

    extract_transparent_asset(
        input_path=raw_path,
        output_png=out_png,
        flip_x=args.flip_x,
        green_thresh=args.green_thresh,
    )
    print(f"Transparent asset saved: {out_png}")

    if paid_generation:
        rec = record_spend(
            command="extract-asset",
            provider="vertex",
            model=IMAGE_MODEL,
            out_path=out_png,
            parameters={
                "category": args.category,
                "aspect_ratio": args.aspect_ratio,
                "ref_count": len(args.ref or []),
            },
            spend_log_path=Path(args.spend_log) if args.spend_log else None,
        )
        print(format_spend_summary(rec))

    if args.upload_library:
        if not args.id or not args.name:
            raise ValueError("--upload-library requires --id and --name.")
        catalog_path = Path(args.catalog)
        catalog = load_catalog(catalog_path)
        folder_id = catalog.drive_folders.folder_id_for(args.category)
        file_id, web_url = upload_file(out_png, parent_id=folder_id)
        asset = LibraryAsset(
            id=args.id,
            category=args.category,
            name=args.name,
            filename=out_png.name,
            style=args.style or "",
            tags=_parse_tags(args.tags),
            prompt=args.prompt or "",
            drive_file_id=file_id,
            drive_url=web_url,
            notes=args.notes or "",
        )
        register_asset(asset, catalog_path=catalog_path)
        print(f"Uploaded to Atelier/Library/{args.category.title()}: {web_url}")
    return 0


def cmd_veo_loop(args: argparse.Namespace) -> int:
    out_mp4 = Path(args.out)
    image_path = Path(args.image)
    last_image_path = Path(args.last_image) if args.last_image else None
    backend = getattr(args, "backend", "kling")

    needs_post = args.mode == "crossfade"
    raw_mp4 = out_mp4.with_name(f"{out_mp4.stem}_raw.mp4") if needs_post else out_mp4
    meta_out = (
        out_mp4.with_name(f"{out_mp4.stem}_meta.json")
        if backend in ("kling", "seedance", "omni")
        else None
    )

    if backend in ("kling", "seedance"):
        generate_fal_loop(
            image_path=image_path,
            motion_prompt=args.motion,
            out_mp4=raw_mp4,
            provider=backend,
            mode=args.mode,
            last_image_path=last_image_path,
            duration_sec=args.duration,
            resolution=args.resolution,
            meta_out=meta_out,
        )
        provider_name = "fal.ai"
        model_name = FAL_KLING_MODEL if backend == "kling" else FAL_SEEDANCE_MODEL
    elif backend == "omni":
        generate_omni_loop(
            image_path=image_path,
            motion_prompt=args.motion,
            out_mp4=raw_mp4,
            mode=args.mode,
            last_image_path=last_image_path,
            duration_sec=args.duration,
            resolution=args.resolution,
            seed=getattr(args, "seed", None),
            project_id=args.project_id,
            meta_out=meta_out,
        )
        provider_name = "vertex"
        model_name = VIDEO_MODEL
    else:
        generate_veo_loop(
            image_path=image_path,
            motion_prompt=args.motion,
            out_mp4=raw_mp4,
            mode=args.mode,
            last_image_path=last_image_path,
            duration_sec=args.duration,
            resolution=args.resolution,
            project_id=args.project_id,
            location=args.location,
        )
        provider_name = "vertex"
        model_name = VEO_MODEL

    if args.mode == "crossfade":
        build_crossfade_loop(raw_mp4, out_mp4, crossfade_sec=args.crossfade_sec)
        print(f"Crossfaded {backend} loop saved: {out_mp4}")
    else:
        print(f"First-Last {backend} loop saved: {out_mp4}")

    rec = record_spend(
        command="animate",
        provider=provider_name,
        model=model_name,
        out_path=out_mp4,
        parameters={
            "backend": backend,
            "mode": args.mode,
            "duration_sec": args.duration,
            "resolution": args.resolution,
            "has_last_image": bool(last_image_path),
        },
        spend_log_path=Path(args.spend_log) if getattr(args, "spend_log", None) else None,
    )
    print(format_spend_summary(rec))

    if args.inspect_dir:
        frames, sheet = inspect_frames(out_mp4, Path(args.inspect_dir), num_frames=6)
        print(f"Extracted {len(frames)} sample frames + contact sheet: {sheet}")
    return 0


def cmd_loop_smooth(args: argparse.Namespace) -> int:
    out = build_crossfade_loop(
        Path(args.input), Path(args.out), crossfade_sec=args.crossfade_sec
    )
    print(f"Seamless crossfade loop saved: {out}")
    return 0


def cmd_inspect_frames(args: argparse.Namespace) -> int:
    frames, sheet = inspect_frames(
        Path(args.input), Path(args.out_dir), num_frames=args.count
    )
    print(f"Contact sheet: {sheet}")
    for f in frames:
        print(f"  - {f}")
    return 0


def cmd_inspect_painting(args: argparse.Namespace) -> int:
    info = inspect_painting(
        Path(args.image),
        Path(args.out_dir),
        crop_width=args.crop_width,
        crop_height=args.crop_height,
    )
    _print_painting_inspection(info)
    return 0


def cmd_apply_frame(args: argparse.Namespace) -> int:
    out = apply_slim_frame(
        input_mp4=Path(args.input),
        output_mp4=Path(args.out),
        frame_png=Path(args.frame_png) if args.frame_png else None,
        border_ratio=args.border_ratio,
    )
    print(f"Slim-framed loop saved: {out}")
    return 0


def cmd_thumbnail(args: argparse.Namespace) -> int:
    if getattr(args, "list_presets", False):
        print("Available editorial thumbnail presets:")
        for spec in THUMBNAIL_PRESETS.values():
            print(f"  - {spec.name:15s} {spec.label}")
            print(f"      Places: {spec.places}")
            print(f"      Font:   {spec.title_font} | Default ink: {spec.default_ink}")
        print(f"\nNamed inks: {', '.join(INK_COLORS.keys())} (or any #RRGGBB hex)")
        return 0

    if not args.input or not args.title or not args.out:
        print("Pass --input, --title, and --out (or --list-presets).", file=sys.stderr)
        return 2

    src = Path(args.input)
    out_path = Path(args.out)

    if getattr(args, "compare_presets", False):
        preset_list = _parse_tags(args.presets) if getattr(args, "presets", None) else None
        sheet = render_preset_comparison_sheet(
            src,
            out_path,
            title=args.title,
            eyebrow=args.eyebrow,
            presets=preset_list,
            ink_color=args.ink,
            position=args.position,
            scrim=args.scrim,
            case=args.case,
            scale=args.scale,
            timestamp_sec=args.timestamp,
        )
        print(f"Thumbnail preset comparison sheet saved: {sheet}")
        return 0

    eyebrow_rules: bool | None = None
    if getattr(args, "eyebrow_rules", False):
        eyebrow_rules = True
    elif getattr(args, "no_eyebrow_rules", False):
        eyebrow_rules = False

    thumb = create_editorial_thumbnail(
        src,
        out_path,
        title=args.title,
        eyebrow=args.eyebrow,
        preset=args.preset,
        font_path=Path(args.font) if args.font else None,
        ink_color=args.ink,
        position=args.position,
        scrim=args.scrim,
        case=args.case,
        tracking=args.tracking,
        scale=args.scale,
        eyebrow_rules=eyebrow_rules,
        width=args.width,
        height=args.height,
        timestamp_sec=args.timestamp,
        frame_png=Path(args.frame_png) if args.frame_png else None,
        slim_frame=args.slim_frame and not args.frame_png,
        border_ratio=args.border_ratio,
    )
    size_bytes = thumb.stat().st_size
    size_kb = size_bytes / 1024.0
    print(f"Editorial thumbnail saved: {thumb} ({size_kb:.0f} KB, preset={args.preset})")
    if size_bytes > MAX_YOUTUBE_THUMBNAIL_BYTES:
        print(
            f"WARNING: thumbnail is {size_bytes / (1024 * 1024):.2f} MiB (exceeds YouTube's 2 MiB cap). "
            "Save as .jpg instead of .png.",
            file=sys.stderr,
        )

    if getattr(args, "upload_drive", False):
        parent_id = args.drive_folder_id or DEFAULT_DRIVE_ROOT_ID
        if args.drive_subfolder:
            parent_id = ensure_subfolder(args.drive_subfolder, parent_id=parent_id)
        fid, url = upload_file(thumb, parent_id=parent_id)
        print(f"Uploaded to Drive: {thumb.name} (id={fid}) -> {url}")
    return 0


def cmd_master_audio(args: argparse.Namespace) -> int:
    duration_sec = parse_duration_sec(args.duration)
    cfg = AudioMasteringConfig(
        target_lufs=args.lufs,
        crossfade_sec=args.crossfade,
        ambient_gain_db=args.ambient_gain,
    )
    finish_last_track = not getattr(args, "exact_duration", False)
    out = master_soundtrack(
        track_paths=[Path(p) for p in args.tracks],
        output_m4a=Path(args.out),
        target_duration_sec=duration_sec,
        cfg=cfg,
        ambient_sfx_path=Path(args.ambient) if args.ambient else None,
        finish_last_track=finish_last_track,
    )
    actual_sec = probe_duration(out)
    print(f"Mastered soundtrack ({actual_sec:.1f}s, {cfg.target_lufs:.1f} LUFS): {out}")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    duration_sec = parse_duration_sec(args.duration)
    dur_label = _duration_label(duration_sec)
    slug = args.slug or args.title.lower().replace(" ", "_")
    slug = "".join(c for c in slug if c.isalnum() or c in ("_", "-")).strip("_-") or "episode"

    loop_path = Path(args.loop)
    if args.slim_frame or args.frame_png:
        framed_loop = out_dir / f"{slug}_framed_loop.mp4"
        apply_slim_frame(
            input_mp4=loop_path,
            output_mp4=framed_loop,
            frame_png=Path(args.frame_png) if args.frame_png else None,
            border_ratio=args.border_ratio,
        )
        loop_for_mux = framed_loop
    else:
        loop_for_mux = loop_path

    audio_path = Path(args.audio) if args.audio else None
    long_mp4 = out_dir / f"{slug}_{args.duration}.mp4"
    mux_dur = (
        duration_sec
        if (audio_path is None or getattr(args, "exact_duration", False))
        else None
    )
    mux_long_form(loop_for_mux, audio_path, long_mp4, target_duration_sec=mux_dur)

    deliverables: list[Path] = [long_mp4]

    if getattr(args, "with_short", False) and not getattr(args, "no_short", False):
        short_mp4 = out_dir / f"{slug}_short_9x16.mp4"
        export_vertical_short(
            loop_for_mux, audio_path, short_mp4, duration_sec=args.short_duration
        )
        deliverables.append(short_mp4)

    custom_thumb = getattr(args, "thumbnail", None)
    thumb_title = getattr(args, "thumbnail_title", None)
    if custom_thumb:
        thumb_path = Path(custom_thumb)
        if not thumb_path.exists():
            raise FileNotFoundError(f"Custom thumbnail not found: {thumb_path}")
        deliverables.append(thumb_path)
    elif thumb_title:
        thumb_src = Path(args.painting) if args.painting else loop_path
        thumb_jpg = out_dir / f"{slug}_thumbnail.jpg"
        create_editorial_thumbnail(
            thumb_src,
            thumb_jpg,
            title=thumb_title,
            eyebrow=getattr(args, "thumbnail_eyebrow", None),
            preset=getattr(args, "thumbnail_preset", DEFAULT_PRESET),
            ink_color=getattr(args, "thumbnail_ink", None),
            position=getattr(args, "thumbnail_position", "top"),
            scrim=getattr(args, "thumbnail_scrim", "auto"),
            scale=getattr(args, "thumbnail_scale", 1.0),
            frame_png=Path(args.frame_png) if args.frame_png else None,
            slim_frame=args.slim_frame and not args.frame_png,
            border_ratio=args.border_ratio,
        )
        deliverables.append(thumb_jpg)
    elif getattr(args, "with_thumbnail", False) and not getattr(args, "no_thumbnail", False):
        thumb_src = Path(args.painting) if args.painting else loop_path
        thumb_png = out_dir / f"{slug}_thumbnail.png"
        export_thumbnail(
            thumb_src,
            thumb_png,
            frame_png=Path(args.frame_png) if args.frame_png else None,
            slim_frame=args.slim_frame and not args.frame_png,
        )
        deliverables.append(thumb_png)

    seo = generate_seo_metadata(
        title=args.title,
        scene_summary=args.summary,
        duration_label=dur_label,
        tags=_parse_tags(args.tags),
    )
    for warning in lint_seo(seo):
        print(f"SEO warning: {warning}", file=sys.stderr)
    meta_json, meta_txt = write_seo_files(seo, out_dir)
    deliverables.extend([meta_txt, meta_json])
    print("Export complete:")
    for d in deliverables:
        print(f"  - {d}")

    if args.upload_drive:
        parent_id = args.drive_folder_id or DEFAULT_DRIVE_ROOT_ID
        if args.drive_subfolder:
            parent_id = ensure_subfolder(args.drive_subfolder, parent_id=parent_id)
        print("Uploading deliverables to Google Drive:")
        for d in deliverables:
            _, url = upload_file(d, parent_id=parent_id)
            print(f"  - {d.name}: {url}")
    return 0


def cmd_library(args: argparse.Namespace) -> int:
    catalog_path = Path(args.catalog)
    if args.lib_action == "list":
        items = list_assets(
            catalog_path=catalog_path,
            category=args.category,
            style=args.style,
            tag=args.tag,
        )
        if args.json:
            print(json.dumps([a.model_dump() for a in items], indent=2))
        else:
            if not items:
                print("Library catalog is empty (no matching assets).")
            for a in items:
                tags_str = ", ".join(a.tags)
                print(f"[{a.category}] {a.id} — {a.name} ({a.style or 'unspecified'}) [{tags_str}] {a.drive_url}")
        return 0

    if args.lib_action == "add":
        file_path = Path(args.file)
        catalog = load_catalog(catalog_path)
        folder_id = catalog.drive_folders.folder_id_for(args.category)
        file_id, web_url = upload_file(file_path, parent_id=folder_id)
        asset = LibraryAsset(
            id=args.id,
            category=args.category,
            name=args.name,
            filename=file_path.name,
            style=args.style or "",
            tags=_parse_tags(args.tags),
            prompt=args.prompt or "",
            drive_file_id=file_id,
            drive_url=web_url,
            notes=args.notes or "",
        )
        register_asset(asset, catalog_path=catalog_path)
        print(f"Added {asset.id} to library/catalog.json -> {web_url}")
        return 0

    if args.lib_action == "download":
        out = download_asset(args.id, Path(args.out_dir), catalog_path=catalog_path)
        print(f"Downloaded {args.id} -> {out}")
        return 0

    raise ValueError(f"Unknown library action: {args.lib_action}")


def cmd_drive(args: argparse.Namespace) -> int:
    parent_id = args.folder_id or DEFAULT_DRIVE_ROOT_ID
    if args.subfolder:
        parent_id = ensure_subfolder(args.subfolder, parent_id=parent_id)
    file_id, web_url = upload_file(Path(args.file), parent_id=parent_id)
    print(f"Uploaded (ID: {file_id}): {web_url}")
    return 0


YOUTUBE_RECEIPT = "youtube.json"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "episode"


def _drive_retry(fn, *args, attempts: int = 3, pause_sec: float = 20.0):
    """Run a gdrive helper, pausing and retrying on transient failures (e.g. rate limits)."""
    for attempt in range(attempts):
        try:
            return fn(*args)
        except RuntimeError as exc:
            if attempt == attempts - 1:
                raise
            print(f"Drive call failed ({exc}); retrying in {pause_sec:.0f}s...", file=sys.stderr)
            time.sleep(pause_sec)
    return None


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _print_receipt(path: Path) -> None:
    receipt = json.loads(path.read_text(encoding="utf-8"))
    print(f"Already uploaded (receipt {path}); pass --force to upload again.")
    for key in ("title", "url", "studio_url", "privacy", "publish_at", "processing_state"):
        if receipt.get(key):
            print(f"  {key}: {receipt[key]}")


def _save_receipt(
    receipt: dict, path: Path, folder_id: str | None, drive_id: str | None
) -> str | None:
    """Write the receipt locally and mirror it into the episode's Drive folder."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if not folder_id:
        return drive_id
    try:
        if drive_id:
            _drive_retry(update_file, drive_id, path)
        else:
            drive_id, _ = _drive_retry(upload_file, path, folder_id)
    except RuntimeError as exc:
        print(f"WARNING: could not save {path.name} to Drive: {exc}", file=sys.stderr)
    return drive_id


def _progress_printer():
    start = time.monotonic()
    state = {"last": -1, "first": None}

    def report(done: int, total: int) -> None:
        pct = int(done * 100 / total) if total else 100
        if pct == state["last"]:
            return
        if state["first"] is None:
            state["first"] = done
        state["last"] = pct
        elapsed = max(time.monotonic() - start, 1e-6)
        rate = max(done - state["first"], 0) / elapsed / 1e6
        print(
            f"  uploaded {done / 1e9:.2f} / {total / 1e9:.2f} GB ({pct}%) at {rate:.1f} MB/s",
            flush=True,
        )

    return report


def cmd_youtube_check(args: argparse.Namespace) -> int:
    client = YouTubeClient.from_env()
    channel = client.channel()
    print(f"YouTube channel: {channel['title']} ({channel['id']})")
    if args.video_id:
        item = client.get_video(args.video_id)
        if not item:
            print(f"Video {args.video_id} not found on this channel.")
            return 1
        status = item.get("status", {})
        details = item.get("processingDetails", {})
        print(f"  title: {item.get('snippet', {}).get('title', '')}")
        print(f"  privacy: {status.get('privacyStatus', '')}")
        if status.get("publishAt"):
            print(f"  publish_at: {status['publishAt']}")
        print(f"  upload_status: {status.get('uploadStatus', '')}")
        print(f"  processing_status: {details.get('processingStatus', '')}")
    return 0


def cmd_youtube_upload(args: argparse.Namespace) -> int:
    drive_mode = bool(args.drive_folder or args.drive_folder_id)
    if drive_mode and (args.video or args.metadata):
        print("Use either --drive-folder/--drive-folder-id or --video/--metadata, not both.", file=sys.stderr)
        return 2
    if not drive_mode and not (args.video and args.metadata):
        print("Pass --drive-folder NAME (or --drive-folder-id), or both --video and --metadata.", file=sys.stderr)
        return 2

    folder_id: str | None = None
    receipt_drive_id: str | None = None
    if drive_mode:
        folder_id = args.drive_folder_id or _drive_retry(
            find_subfolder, args.drive_folder, DEFAULT_DRIVE_ROOT_ID
        )
        if not folder_id:
            print(f"Drive folder '{args.drive_folder}' not found under Atelier/.", file=sys.stderr)
            return 2
        files = _drive_retry(list_folder, folder_id) or []
        by_name = {str(f.get("name", "")): f for f in files}
        meta_item = by_name.get("metadata.json")
        mp4s = [f for f in files if str(f.get("name", "")).lower().endswith(".mp4")]
        if not meta_item or not mp4s:
            print("Drive folder needs a metadata.json and at least one .mp4.", file=sys.stderr)
            return 2
        video_item = max(mp4s, key=lambda f: int(f.get("size") or 0))
        work_dir = (
            Path(args.work_dir)
            if args.work_dir
            else DEFAULT_WORKSPACE / "youtube" / _slug(args.drive_folder or folder_id)
        )
        receipt_path = work_dir / YOUTUBE_RECEIPT
        receipt_item = by_name.get(YOUTUBE_RECEIPT)
        if receipt_item and not args.force:
            _drive_retry(download_file, str(receipt_item["id"]), receipt_path)
            _print_receipt(receipt_path)
            return 0
        if receipt_path.exists() and not args.force:
            _print_receipt(receipt_path)
            return 0
        receipt_drive_id = str(receipt_item["id"]) if receipt_item else None

        video_size = int(video_item.get("size") or 0)
        video_path = work_dir / str(video_item["name"])
        print(f"Video: {video_item['name']} ({video_size / 1e9:.2f} GB, largest .mp4 in folder)")
        if video_path.exists() and video_path.stat().st_size == video_size:
            print("  already downloaded; skipping Drive download")
        else:
            print("  downloading from Drive...", flush=True)
            _drive_retry(download_file, str(video_item["id"]), video_path)
        meta_path = work_dir / "metadata.json"
        _drive_retry(download_file, str(meta_item["id"]), meta_path)

        drive_thumbnail: Path | None = None
        if not args.thumbnail and not getattr(args, "no_thumbnail", False):
            thumb_candidates = [
                f
                for f in files
                if (
                    str(f.get("name", "")).lower().endswith(("_thumbnail.jpg", "_thumbnail.jpeg", "_thumbnail.png"))
                    or str(f.get("name", "")).lower() in ("thumbnail.jpg", "thumbnail.jpeg", "thumbnail.png")
                )
            ]
            if thumb_candidates:
                # Prefer .jpg/.jpeg over .png for YouTube's 2 MiB limit
                thumb_candidates.sort(
                    key=lambda f: (0 if str(f.get("name", "")).lower().endswith((".jpg", ".jpeg")) else 1, str(f.get("name", "")))
                )
                thumb_item = thumb_candidates[0]
                drive_thumbnail = work_dir / str(thumb_item["name"])
                print(f"Thumbnail: {thumb_item['name']} (found in Drive folder)")
                _drive_retry(download_file, str(thumb_item["id"]), drive_thumbnail)
    else:
        video_path = Path(args.video)
        meta_path = Path(args.metadata)
        drive_thumbnail = None
        work_dir = (
            Path(args.work_dir) if args.work_dir else DEFAULT_WORKSPACE / "youtube" / _slug(video_path.stem)
        )
        receipt_path = work_dir / YOUTUBE_RECEIPT
        if receipt_path.exists() and not args.force:
            _print_receipt(receipt_path)
            return 0

    if not video_path.exists():
        print(f"Video not found: {video_path}", file=sys.stderr)
        return 2
    thumbnail = Path(args.thumbnail) if args.thumbnail else drive_thumbnail
    if thumbnail and not thumbnail.exists():
        print(f"Thumbnail not found: {thumbnail}", file=sys.stderr)
        return 2

    seo = EpisodeSEO.model_validate(json.loads(meta_path.read_text(encoding="utf-8")))
    for warning in lint_seo(seo):
        print(f"SEO warning: {warning}", file=sys.stderr)
    body = build_video_body(
        seo,
        privacy=args.privacy,
        publish_at=args.publish_at,
        category_id=args.category_id,
        language=args.language,
    )

    client = YouTubeClient.from_env()
    channel = client.channel()
    print(f"Channel: {channel['title']} ({channel['id']})")
    schedule = f", scheduled {body['status']['publishAt']}" if body["status"].get("publishAt") else ""
    print(f"Uploading '{seo.title}' as {args.privacy}{schedule}...", flush=True)

    video = upload_video(
        client,
        video_path,
        body,
        session_file=work_dir / "upload_session.json",
        chunk_size=int(args.chunk_mb) * 1024 * 1024,
        progress=_progress_printer(),
    )
    video_id = str(video["id"])
    receipt = {
        "video_id": video_id,
        "url": f"https://youtu.be/{video_id}",
        "studio_url": f"https://studio.youtube.com/video/{video_id}/edit",
        "title": seo.title,
        "privacy": args.privacy,
        "publish_at": body["status"].get("publishAt"),
        "channel": channel,
        "source_video": video_path.name,
        "source_bytes": video_path.stat().st_size,
        "uploaded_at": _now_iso(),
        "upload_status": str(video.get("status", {}).get("uploadStatus", "")),
        "processing_status": "",
        "processing_state": "pending",
    }
    receipt_drive_id = _save_receipt(receipt, receipt_path, folder_id, receipt_drive_id)
    print(f"Uploaded: {receipt['url']}")

    if args.playlist_id:
        try:
            receipt["playlist_item_id"] = client.add_to_playlist(video_id, args.playlist_id)
            receipt["playlist_id"] = args.playlist_id
            print(f"Added to playlist {args.playlist_id}")
        except YouTubeError as exc:
            receipt["playlist_error"] = str(exc)
            print(f"WARNING: playlist add failed: {exc}", file=sys.stderr)
    if thumbnail:
        try:
            client.set_thumbnail(video_id, thumbnail)
            receipt["thumbnail"] = thumbnail.name
            print(f"Thumbnail set from {thumbnail.name}")
        except YouTubeError as exc:
            receipt["thumbnail_error"] = str(exc)
            print(f"WARNING: thumbnail upload failed: {exc}", file=sys.stderr)

    exit_code = 0
    if not args.no_wait:
        print("Waiting for YouTube processing...", flush=True)
        result = client.wait_for_processing(
            video_id,
            poll_sec=args.poll_sec,
            timeout_sec=float(args.wait_timeout_min) * 60.0,
            on_update=lambda info: print(
                f"  upload={info['upload_status']} processing={info['processing_status']}",
                flush=True,
            ),
        )
        receipt.update(
            {
                "upload_status": result.get("upload_status", ""),
                "processing_status": result.get("processing_status", ""),
                "processing_state": result["state"],
                "checked_at": _now_iso(),
            }
        )
        for key in ("failure_reason", "rejection_reason"):
            if result.get(key):
                receipt[key] = result[key]
        if result["state"] == "failed":
            exit_code = 1
        elif result["state"] == "timeout":
            print(
                f"Still processing after {args.wait_timeout_min} min; check later with "
                f"`atelier youtube-check --video-id {video_id}`."
            )
    _save_receipt(receipt, receipt_path, folder_id, receipt_drive_id)

    print(f"Done: {receipt['url']} ({receipt['privacy']}, processing: {receipt['processing_state']})")
    print(f"Studio: {receipt['studio_url']}")
    return exit_code


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="atelier",
        description="Atelier — Chat-First Living Painting CLI Toolkit",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # painting
    p_paint = sub.add_parser("painting", help="Generate a reference-guided full-bleed 16:9 painting")
    p_paint.add_argument("--prompt", required=True, help="Scene description")
    p_paint.add_argument("--out", required=True, help="Output image path (.png)")
    p_paint.add_argument("--style", default=None, help="Art style & medium (any style)")
    p_paint.add_argument("--ref", action="append", help="Reference image path(s) (repeatable)")
    p_paint.add_argument("--aspect-ratio", default="16:9")
    p_paint.add_argument(
        "--size",
        type=str.upper,
        choices=list(ALLOWED_IMAGE_SIZES),
        default=DEFAULT_IMAGE_SIZE,
        help="Target output image size (default: 4K)",
    )
    p_paint.add_argument(
        "--inspect-dir",
        default=None,
        help="Optional dir to write 100%% native-pixel TV-scale QA crops",
    )
    p_paint.add_argument("--project-id", default=DEFAULT_PROJECT_ID)
    p_paint.add_argument("--spend-log", default=None, help="Optional spend.json path override")
    p_paint.set_defaults(func=cmd_painting)

    # edit
    p_edit = sub.add_parser("edit", help="Apply targeted visual edits to an existing 16:9 painting")
    p_edit.add_argument("--image", required=True, help="Source painting PNG path")
    p_edit.add_argument(
        "--instructions",
        "--prompt",
        dest="instructions",
        required=True,
        help="Targeted edit instructions",
    )
    p_edit.add_argument("--out", required=True, help="Output edited painting path (.png)")
    p_edit.add_argument("--aspect-ratio", default="16:9")
    p_edit.add_argument(
        "--size",
        type=str.upper,
        choices=list(ALLOWED_IMAGE_SIZES),
        default=DEFAULT_IMAGE_SIZE,
        help="Target output image size (default: 4K)",
    )
    p_edit.add_argument(
        "--inspect-dir",
        default=None,
        help="Optional dir to write 100%% native-pixel TV-scale QA crops",
    )
    p_edit.add_argument("--project-id", default=DEFAULT_PROJECT_ID)
    p_edit.add_argument("--spend-log", default=None, help="Optional spend.json path override")
    p_edit.set_defaults(func=cmd_edit)

    # extract-asset
    p_ext = sub.add_parser("extract-asset", help="Generate or extract a transparent RGBA asset")
    p_ext.add_argument("--input", default=None, help="Existing #00FF00 chroma image to extract")
    p_ext.add_argument("--prompt", default=None, help="Prompt to generate a new isolated asset")
    p_ext.add_argument("--category", choices=["characters", "houses", "props"], default="props")
    p_ext.add_argument("--out", required=True, help="Output transparent PNG path")
    p_ext.add_argument("--style", default=None)
    p_ext.add_argument("--ref", action="append", help="Reference image path(s)")
    p_ext.add_argument("--aspect-ratio", default="1:1")
    p_ext.add_argument("--flip-x", action="store_true")
    p_ext.add_argument("--green-thresh", type=float, default=55.0)
    p_ext.add_argument("--upload-library", action="store_true")
    p_ext.add_argument("--id", default=None)
    p_ext.add_argument("--name", default=None)
    p_ext.add_argument("--tags", default=None, help="Comma-separated tags")
    p_ext.add_argument("--notes", default="")
    p_ext.add_argument("--catalog", default=str(DEFAULT_CATALOG_PATH))
    p_ext.add_argument("--project-id", default=DEFAULT_PROJECT_ID)
    p_ext.add_argument("--spend-log", default=None, help="Optional spend.json path override")
    p_ext.set_defaults(func=cmd_extract_asset)

    # animate (alias: veo-loop)
    p_veo = sub.add_parser(
        "animate",
        aliases=["veo-loop"],
        help="Generate a locked-camera full-resolution living-painting loop (default: Kling 4.0 raw 1080p via fal.ai)",
    )
    p_veo.add_argument("--image", required=True, help="Base 16:9 painting PNG")
    p_veo.add_argument("--motion", required=True, help="Living-painting motion prompt")
    p_veo.add_argument("--out", required=True, help="Output MP4 path")
    p_veo.add_argument("--mode", choices=["first-last", "crossfade"], default="first-last")
    p_veo.add_argument("--last-image", default=None, help="Optional target end-frame PNG for A->B transitions")
    p_veo.add_argument(
        "--duration",
        type=int,
        default=15,
        help="Full clip duration in seconds (3-30s kling, 4-30s seedance, 3-10/15s omni; default: 15)",
    )
    p_veo.add_argument(
        "--resolution",
        choices=list(ALLOWED_VIDEO_RESOLUTIONS),
        default="1080p",
        help="Output resolution (1080p default, or 4k; 720p drafts disabled)",
    )
    p_veo.add_argument(
        "--backend",
        choices=["kling", "seedance", "omni", "veo"],
        default="kling",
        help="Video generation backend (default: kling via fal.ai)",
    )
    p_veo.add_argument("--seed", type=int, default=None, help="Optional reproducible seed (omni backend)")
    p_veo.add_argument("--crossfade-sec", type=float, default=1.5)
    p_veo.add_argument("--inspect-dir", default=None, help="Optional dir to extract sample frames")
    p_veo.add_argument("--project-id", default=DEFAULT_PROJECT_ID)
    p_veo.add_argument("--location", default=DEFAULT_LOCATION)
    p_veo.add_argument("--spend-log", default=None, help="Optional spend.json path override")
    p_veo.set_defaults(func=cmd_veo_loop)

    # loop-smooth
    p_smooth = sub.add_parser("loop-smooth", help="Apply soft-crossfade seamless looping to a clip")
    p_smooth.add_argument("--input", required=True)
    p_smooth.add_argument("--out", required=True)
    p_smooth.add_argument("--crossfade-sec", type=float, default=1.5)
    p_smooth.set_defaults(func=cmd_loop_smooth)

    # inspect-frames
    p_insp = sub.add_parser("inspect-frames", help="Extract sample PNG frames + contact sheet")
    p_insp.add_argument("--input", required=True)
    p_insp.add_argument("--out-dir", required=True)
    p_insp.add_argument("--count", type=int, default=6)
    p_insp.set_defaults(func=cmd_inspect_frames)

    # inspect-painting
    p_insp_paint = sub.add_parser(
        "inspect-painting",
        help="Cut four 100%% native-pixel crops (~15x11 in on an 85-in TV) to verify 4K brush/stroke scale",
    )
    p_insp_paint.add_argument("--image", required=True, help="Painting PNG path")
    p_insp_paint.add_argument("--out-dir", required=True, help="Output directory for 100%% crops + sheet")
    p_insp_paint.add_argument("--crop-width", type=int, default=1200)
    p_insp_paint.add_argument("--crop-height", type=int, default=900)
    p_insp_paint.set_defaults(func=cmd_inspect_painting)

    # apply-frame
    p_frm = sub.add_parser("apply-frame", help="Overlay optional ~3%% slim gilded frame onto loop")
    p_frm.add_argument("--input", required=True)
    p_frm.add_argument("--out", required=True)
    p_frm.add_argument("--frame-png", default=None)
    p_frm.add_argument("--border-ratio", type=float, default=0.03)
    p_frm.set_defaults(func=cmd_apply_frame)

    # thumbnail
    p_th = sub.add_parser(
        "thumbnail",
        help="Render an editorial magazine-cover / travel-poster YouTube thumbnail ($0 local)",
    )
    p_th.add_argument("--list-presets", action="store_true", help="List available place/mood font presets and exit")
    p_th.add_argument("--input", default=None, help="Base painting (.png/.jpg) or video loop (.mp4)")
    p_th.add_argument("--title", default=None, help="Masthead title (1-3 words, e.g. 'THE ALPS', 'PARIS')")
    p_th.add_argument("--eyebrow", default=None, help="Optional small eyebrow line above title (e.g. 'WINTER IN', 'THE')")
    p_th.add_argument("--out", default=None, help="Output image path (.jpg recommended for YouTube <2 MB)")
    p_th.add_argument(
        "--preset",
        choices=list(THUMBNAIL_PRESETS.keys()),
        default=DEFAULT_PRESET,
        help="Place/mood typography preset (default: europe)",
    )
    p_th.add_argument(
        "--compare-presets",
        action="store_true",
        help="Render a labeled contact sheet comparing all presets on --input",
    )
    p_th.add_argument("--presets", default=None, help="Comma-separated preset subset for --compare-presets")
    p_th.add_argument("--font", default=None, help="Optional custom .ttf/.otf path overriding preset title font")
    p_th.add_argument(
        "--ink",
        default=None,
        help=f"Ink color name ({', '.join(INK_COLORS.keys())}) or #RRGGBB hex (default: preset ink)",
    )
    p_th.add_argument("--position", choices=["top", "center", "bottom-left"], default="top")
    p_th.add_argument("--scrim", choices=["auto", "none", "soft", "strong"], default="auto")
    p_th.add_argument("--case", choices=["preset", "upper", "title", "as-is"], default="preset")
    p_th.add_argument("--tracking", type=float, default=None, help="Override title letter-spacing in em units")
    p_th.add_argument("--scale", type=float, default=1.0, help="Title size scale multiplier (default 1.0)")
    p_th.add_argument("--eyebrow-rules", action="store_true", help="Force subtle flanking lines beside eyebrow")
    p_th.add_argument("--no-eyebrow-rules", action="store_true", help="Disable flanking lines beside eyebrow")
    p_th.add_argument("--width", type=int, default=1920)
    p_th.add_argument("--height", type=int, default=1080)
    p_th.add_argument("--timestamp", type=float, default=0.5, help="Frame timestamp in seconds when --input is a video")
    p_th.add_argument("--slim-frame", action="store_true", help="Overlay ~3%% slim gilded frame")
    p_th.add_argument("--frame-png", default=None, help="Custom transparent frame PNG")
    p_th.add_argument("--border-ratio", type=float, default=0.03)
    p_th.add_argument("--upload-drive", action="store_true")
    p_th.add_argument("--drive-folder-id", default=None)
    p_th.add_argument("--drive-subfolder", default=None)
    p_th.set_defaults(func=cmd_thumbnail)

    # master-audio
    p_mas = sub.add_parser("master-audio", help="Master hand-picked tracks to -15 LUFS 48kHz AAC with 4s crossfades")
    p_mas.add_argument("--tracks", nargs="+", required=True)
    p_mas.add_argument("--out", required=True)
    p_mas.add_argument("--duration", default="1h", help="Target minimum duration preset (10m, 1h, 3h) or seconds")
    p_mas.add_argument("--crossfade", type=float, default=4.0)
    p_mas.add_argument("--lufs", type=float, default=-15.0)
    p_mas.add_argument("--ambient", default=None, help="Optional ambient SFX WAV/MP3")
    p_mas.add_argument("--ambient-gain", type=float, default=-24.0)
    p_mas.add_argument(
        "--exact-duration",
        action="store_true",
        help="Hard-trim audio at --duration instead of letting the last song finish naturally",
    )
    p_mas.set_defaults(func=cmd_master_audio)

    # export
    p_exp = sub.add_parser("export", help="Instant -c:v copy long-form export + SEO (Shorts/thumbnail opt-in)")
    p_exp.add_argument("--loop", required=True, help="Verified seamless video loop MP4")
    p_exp.add_argument("--audio", default=None, help="Mastered -15 LUFS M4A soundtrack")
    p_exp.add_argument("--out-dir", required=True)
    p_exp.add_argument("--title", required=True, help="Final YouTube title, published verbatim (keyword-first, <=70 chars, no duration)")
    p_exp.add_argument("--summary", required=True, help="Full YouTube description, published verbatim")
    p_exp.add_argument("--slug", default=None)
    p_exp.add_argument("--duration", default="1h", help="Duration label preset (10m, 1h, 3h) or seconds")
    p_exp.add_argument(
        "--exact-duration",
        action="store_true",
        help="Cut video at --duration instead of stopping when the full audio soundtrack finishes",
    )
    p_exp.add_argument("--short-duration", type=float, default=18.0)
    p_exp.add_argument("--painting", default=None, help="Base painting PNG for editorial thumbnail")
    p_exp.add_argument("--thumbnail", default=None, help="Pre-rendered approved thumbnail (.jpg/.png) to include in export & Drive upload")
    p_exp.add_argument("--thumbnail-title", default=None, help="Editorial masthead text to render <slug>_thumbnail.jpg during export")
    p_exp.add_argument("--thumbnail-eyebrow", default=None, help="Optional small eyebrow line for editorial thumbnail")
    p_exp.add_argument(
        "--thumbnail-preset",
        choices=list(THUMBNAIL_PRESETS.keys()),
        default=DEFAULT_PRESET,
        help="Typography preset when using --thumbnail-title",
    )
    p_exp.add_argument("--thumbnail-ink", default=None, help="Ink color name or #RRGGBB hex for --thumbnail-title")
    p_exp.add_argument("--thumbnail-position", choices=["top", "center", "bottom-left"], default="top")
    p_exp.add_argument("--thumbnail-scrim", choices=["auto", "none", "soft", "strong"], default="auto")
    p_exp.add_argument("--thumbnail-scale", type=float, default=1.0)
    p_exp.add_argument("--slim-frame", action="store_true", help="Overlay ~3%% slim gilded frame")
    p_exp.add_argument("--frame-png", default=None, help="Custom transparent frame PNG")
    p_exp.add_argument("--border-ratio", type=float, default=0.03)
    p_exp.add_argument("--with-short", action="store_true", help="Opt in to 9:16 YouTube Short export (skipped by default)")
    p_exp.add_argument("--with-thumbnail", action="store_true", help="Opt in to screenshot thumbnail PNG export (skipped by default)")
    p_exp.add_argument("--no-short", action="store_true", help=argparse.SUPPRESS)
    p_exp.add_argument("--no-thumbnail", action="store_true", help=argparse.SUPPRESS)
    p_exp.add_argument("--tags", default=None, help="Comma-separated YouTube tags")
    p_exp.add_argument("--upload-drive", action="store_true")
    p_exp.add_argument("--drive-folder-id", default=None)
    p_exp.add_argument("--drive-subfolder", default=None)
    p_exp.set_defaults(func=cmd_export)

    # library
    p_lib = sub.add_parser("library", help="Manage reusable asset catalog (library/catalog.json)")
    lib_sub = p_lib.add_subparsers(dest="lib_action", required=True)

    p_lib_ls = lib_sub.add_parser("list", help="List cataloged library assets")
    p_lib_ls.add_argument("--category", choices=["characters", "houses", "props", "music"], default=None)
    p_lib_ls.add_argument("--style", default=None)
    p_lib_ls.add_argument("--tag", default=None)
    p_lib_ls.add_argument("--json", action="store_true")
    p_lib_ls.add_argument("--catalog", default=str(DEFAULT_CATALOG_PATH))
    p_lib_ls.set_defaults(func=cmd_library)

    p_lib_add = lib_sub.add_parser("add", help="Upload a file to Atelier/Library and register in catalog")
    p_lib_add.add_argument("--file", required=True)
    p_lib_add.add_argument("--id", required=True)
    p_lib_add.add_argument("--category", choices=["characters", "houses", "props", "music"], required=True)
    p_lib_add.add_argument("--name", required=True)
    p_lib_add.add_argument("--style", default="")
    p_lib_add.add_argument("--tags", default="")
    p_lib_add.add_argument("--prompt", default="")
    p_lib_add.add_argument("--notes", default="")
    p_lib_add.add_argument("--catalog", default=str(DEFAULT_CATALOG_PATH))
    p_lib_add.set_defaults(func=cmd_library)

    p_lib_dl = lib_sub.add_parser("download", help="Download a cataloged asset from Google Drive")
    p_lib_dl.add_argument("--id", required=True)
    p_lib_dl.add_argument("--out-dir", required=True)
    p_lib_dl.add_argument("--catalog", default=str(DEFAULT_CATALOG_PATH))
    p_lib_dl.set_defaults(func=cmd_library)

    # drive
    p_drv = sub.add_parser("drive", help="Upload files to Google Drive Atelier/")
    p_drv.add_argument("drive_action", choices=["upload"])
    p_drv.add_argument("--file", required=True)
    p_drv.add_argument("--folder-id", default=None)
    p_drv.add_argument("--subfolder", default=None)
    p_drv.set_defaults(func=cmd_drive)

    # youtube-check
    p_ytc = sub.add_parser("youtube-check", help="Verify YouTube credentials (and optionally a video's status)")
    p_ytc.add_argument("--video-id", default=None, help="Also print this video's upload/processing status")
    p_ytc.set_defaults(func=cmd_youtube_check)

    # youtube-upload
    p_ytu = sub.add_parser(
        "youtube-upload",
        help="Upload a finished episode to YouTube (private by default) via the Data API",
    )
    src = p_ytu.add_argument_group("source (Drive folder or local files)")
    src.add_argument("--drive-folder", default=None, help="Episode folder name under Atelier/ on Drive")
    src.add_argument("--drive-folder-id", default=None, help="Episode folder ID on Drive")
    src.add_argument("--video", default=None, help="Local final .mp4 (with --metadata)")
    src.add_argument("--metadata", default=None, help="Local metadata.json from `atelier export`")
    p_ytu.add_argument("--work-dir", default=None, help="Download/receipt dir (default workspace/youtube/<slug>)")
    p_ytu.add_argument("--privacy", choices=list(PRIVACY_CHOICES), default="private")
    p_ytu.add_argument(
        "--publish-at",
        default=None,
        help="Schedule publish time, ISO 8601 with offset (requires --privacy private)",
    )
    p_ytu.add_argument("--playlist-id", default=None, help="Add the video to this playlist")
    p_ytu.add_argument("--thumbnail", default=None, help="Custom thumbnail image (.png/.jpg, <2 MB); auto-picked from Drive folder if present")
    p_ytu.add_argument("--no-thumbnail", action="store_true", help="Skip auto-detected thumbnail in Drive folder")
    p_ytu.add_argument("--category-id", default=CATEGORY_MUSIC, help="YouTube category (default 10 = Music)")
    p_ytu.add_argument("--language", default="en", help="Title/description and audio language")
    p_ytu.add_argument("--no-wait", action="store_true", help="Do not wait for YouTube processing")
    p_ytu.add_argument("--wait-timeout-min", type=float, default=240.0)
    p_ytu.add_argument("--poll-sec", type=float, default=60.0, help=argparse.SUPPRESS)
    p_ytu.add_argument("--force", action="store_true", help="Upload again even if a youtube.json receipt exists")
    p_ytu.add_argument(
        "--chunk-mb",
        type=int,
        default=DEFAULT_CHUNK_BYTES // (1024 * 1024),
        help="Resumable upload chunk size in MiB",
    )
    p_ytu.set_defaults(func=cmd_youtube_upload)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except YouTubeError as exc:
        print(f"YouTube error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
