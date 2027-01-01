"""Command-line interface for Atelier (Chat-First Living Painting Pipeline)."""

from __future__ import annotations

import argparse
import json
import sys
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
from atelier.config import (
    ALLOWED_VIDEO_RESOLUTIONS,
    DEFAULT_CATALOG_PATH,
    DEFAULT_DRIVE_ROOT_ID,
    DEFAULT_LOCATION,
    DEFAULT_PROJECT_ID,
    DURATION_PRESETS_SEC,
    FAL_KLING_MODEL,
    FAL_SEEDANCE_MODEL,
    IMAGE_MODEL,
    VEO_MODEL,
    VIDEO_MODEL,
)
from atelier.drive import ensure_subfolder, upload_file
from atelier.fal import generate_fal_loop
from atelier.seo import generate_seo_metadata, lint_seo, write_seo_files
from atelier.spend import format_spend_summary, record_spend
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


def cmd_painting(args: argparse.Namespace) -> int:
    refs = [Path(r) for r in (args.ref or [])]
    out = generate_painting(
        scene_prompt=args.prompt,
        out_path=Path(args.out),
        style=args.style,
        reference_images=refs,
        aspect_ratio=args.aspect_ratio,
        project_id=args.project_id,
    )
    print(f"Painting saved: {out}")
    rec = record_spend(
        command="painting",
        provider="vertex",
        model=IMAGE_MODEL,
        out_path=out,
        parameters={
            "aspect_ratio": args.aspect_ratio,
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
        project_id=args.project_id,
    )
    print(f"Edited painting saved: {out}")
    rec = record_spend(
        command="edit",
        provider="vertex",
        model=IMAGE_MODEL,
        out_path=out,
        parameters={
            "source_image": str(source_image),
            "aspect_ratio": args.aspect_ratio,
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


def cmd_apply_frame(args: argparse.Namespace) -> int:
    out = apply_slim_frame(
        input_mp4=Path(args.input),
        output_mp4=Path(args.out),
        frame_png=Path(args.frame_png) if args.frame_png else None,
        border_ratio=args.border_ratio,
    )
    print(f"Slim-framed loop saved: {out}")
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

    if getattr(args, "with_thumbnail", False) and not getattr(args, "no_thumbnail", False):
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

    # apply-frame
    p_frm = sub.add_parser("apply-frame", help="Overlay optional ~3%% slim gilded frame onto loop")
    p_frm.add_argument("--input", required=True)
    p_frm.add_argument("--out", required=True)
    p_frm.add_argument("--frame-png", default=None)
    p_frm.add_argument("--border-ratio", type=float, default=0.03)
    p_frm.set_defaults(func=cmd_apply_frame)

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
    p_exp.add_argument("--painting", default=None, help="Base painting PNG for optional thumbnail")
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

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
