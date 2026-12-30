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
    DEFAULT_CATALOG_PATH,
    DEFAULT_DRIVE_ROOT_ID,
    DEFAULT_LOCATION,
    DEFAULT_PROJECT_ID,
    DURATION_PRESETS_SEC,
)
from atelier.drive import ensure_subfolder, upload_file
from atelier.fal import generate_fal_loop
from atelier.seo import generate_seo_metadata, write_seo_files
from atelier.vertex import (
    DEFAULT_JAZZ_VARIATIONS,
    compose_jazz_suite,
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
    lock_static_background,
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
    return 0


def cmd_extract_asset(args: argparse.Namespace) -> int:
    out_png = Path(args.out)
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
    else:
        raise ValueError("Provide either --input <existing_chroma_image> or --prompt <subject>.")

    extract_transparent_asset(
        input_path=raw_path,
        output_png=out_png,
        flip_x=args.flip_x,
        green_thresh=args.green_thresh,
    )
    print(f"Transparent asset saved: {out_png}")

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

    # Kling 4.0 and Seedance 2.6 are rock-solid raw (~0.23-0.45 MAD); only auto-lock on Omni
    # unless explicitly requested via --lock-background.
    explicit_lock = getattr(args, "lock_background", False)
    explicit_no_lock = getattr(args, "no_lock_background", False)
    lock_bg = (explicit_lock or backend == "omni") and not explicit_no_lock
    needs_post = lock_bg or args.mode == "crossfade"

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

    current_mp4 = raw_mp4
    if lock_bg:
        locked_mp4 = (
            out_mp4.with_name(f"{out_mp4.stem}_locked.mp4")
            if args.mode == "crossfade"
            else out_mp4
        )
        is_circular = args.mode == "first-last" and last_image_path is None
        stats = lock_static_background(
            input_mp4=current_mp4,
            output_mp4=locked_mp4,
            reference_image=image_path,
            diff_threshold=getattr(args, "diff_threshold", 10.5),
            circular_loop=is_circular,
            mask_debug_png=Path(args.mask_debug) if getattr(args, "mask_debug", None) else None,
        )
        print(
            f"Clean-plate lock-off applied (MAD {stats['raw_f2f_mad']:.2f} -> {stats['locked_f2f_mad']:.2f}, "
            f"active mask {stats['active_mask_pct']:.1f}%): {locked_mp4}"
        )
        current_mp4 = locked_mp4

    if args.mode == "crossfade":
        build_crossfade_loop(current_mp4, out_mp4, crossfade_sec=args.crossfade_sec)
        print(f"Crossfaded {backend} loop saved: {out_mp4}")
    else:
        print(f"First-Last {backend} loop saved: {out_mp4}")

    if args.inspect_dir:
        frames, sheet = inspect_frames(out_mp4, Path(args.inspect_dir), num_frames=6)
        print(f"Extracted {len(frames)} sample frames + contact sheet: {sheet}")
    return 0


def cmd_lock_background(args: argparse.Namespace) -> int:
    stats = lock_static_background(
        input_mp4=Path(args.input),
        output_mp4=Path(args.out),
        reference_image=Path(args.ref) if args.ref else None,
        diff_threshold=args.diff_threshold,
        circular_loop=not args.non_circular,
        crf=args.crf,
        mask_debug_png=Path(args.mask_debug) if args.mask_debug else None,
    )
    print(
        f"Locked background saved: {args.out} "
        f"(MAD {stats['raw_f2f_mad']:.2f} -> {stats['locked_f2f_mad']:.2f}, "
        f"active mask {stats['active_mask_pct']:.1f}%, "
        f"max shift dx={stats['max_dx']:.2f}px dy={stats['max_dy']:.2f}px)"
    )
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


def cmd_compose_music(args: argparse.Namespace) -> int:
    prompts = list(args.prompt or [])
    if not prompts:
        prompts = DEFAULT_JAZZ_VARIATIONS[: max(1, args.count)]
    tracks = compose_jazz_suite(
        prompts=prompts,
        out_dir=Path(args.out_dir),
        prefix=args.prefix,
        project_id=args.project_id,
        location=args.location,
    )
    for idx, t in enumerate(tracks, start=1):
        print(f"Generated track {idx}: {t}")
        if args.upload_library:
            catalog_path = Path(args.catalog)
            catalog = load_catalog(catalog_path)
            folder_id = catalog.drive_folders.folder_id_for("music")
            file_id, web_url = upload_file(t, parent_id=folder_id)
            asset_id = f"{args.prefix}_{idx:02d}"
            register_asset(
                LibraryAsset(
                    id=asset_id,
                    category="music",
                    name=f"{args.prefix.replace('_', ' ').title()} #{idx:02d}",
                    filename=t.name,
                    style=args.style or "vintage jazz",
                    tags=_parse_tags(args.tags) or ["jazz", "instrumental"],
                    prompt=prompts[idx - 1],
                    drive_file_id=file_id,
                    drive_url=web_url,
                ),
                catalog_path=catalog_path,
            )
            print(f"  Uploaded to Atelier/Library/Music: {web_url}")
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
        mood=args.mood,
        duration_label=dur_label,
        tags=_parse_tags(args.tags),
    )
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
    p_paint.set_defaults(func=cmd_painting)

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
    p_ext.set_defaults(func=cmd_extract_asset)

    # animate (alias: veo-loop)
    p_veo = sub.add_parser(
        "animate",
        aliases=["veo-loop"],
        help="Generate a locked-camera living-painting loop (default: Kling 4.0 via fal.ai)",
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
        help="Clip duration in seconds (3-30s kling, 4-30s seedance, 3-10/15s omni; default: 15)",
    )
    p_veo.add_argument("--resolution", default="1080p", help="Output resolution (720p, 1080p, 4k)")
    p_veo.add_argument(
        "--backend",
        choices=["kling", "seedance", "omni", "veo"],
        default="kling",
        help="Video generation backend (default: kling via fal.ai)",
    )
    p_veo.add_argument("--seed", type=int, default=None, help="Optional reproducible seed (omni backend)")
    p_veo.add_argument(
        "--lock-background",
        action="store_true",
        help="Force clean-plate static background lock-off pass (off by default for kling/seedance, on for omni)",
    )
    p_veo.add_argument(
        "--no-lock-background",
        action="store_true",
        help="Disable automatic clean-plate static background lock-off pass",
    )
    p_veo.add_argument(
        "--diff-threshold",
        type=float,
        default=10.5,
        help="Low-frequency motion mask threshold for background lock-off (default: 10.5)",
    )
    p_veo.add_argument(
        "--mask-debug",
        default=None,
        help="Optional PNG path to save red motion-mask debug overlay",
    )
    p_veo.add_argument("--crossfade-sec", type=float, default=1.5)
    p_veo.add_argument("--inspect-dir", default=None, help="Optional dir to extract sample frames")
    p_veo.add_argument("--project-id", default=DEFAULT_PROJECT_ID)
    p_veo.add_argument("--location", default=DEFAULT_LOCATION)
    p_veo.set_defaults(func=cmd_veo_loop)

    # lock-background
    p_lock = sub.add_parser(
        "lock-background",
        help="Apply ECC affine + exposure lock + crisp clean-plate background lock-off to any video clip",
    )
    p_lock.add_argument("--input", required=True, help="Raw input MP4 path")
    p_lock.add_argument("--out", required=True, help="Stabilized output MP4 path")
    p_lock.add_argument("--ref", default=None, help="Optional crisp base painting PNG for frequency-matched clean plate")
    p_lock.add_argument("--diff-threshold", type=float, default=10.5, help="Blurred motion-mask threshold (default: 10.5)")
    p_lock.add_argument("--non-circular", action="store_true", help="Disable loop wrap-around temporal smoothing (for A->B clips)")
    p_lock.add_argument("--crf", type=int, default=19, help="H.264 CRF quality (default: 19)")
    p_lock.add_argument("--mask-debug", default=None, help="Optional PNG path for motion-mask overlay visualization")
    p_lock.set_defaults(func=cmd_lock_background)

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

    # compose-music
    p_mus = sub.add_parser("compose-music", help="Generate multi-track instrumental jazz via Vertex AI")
    p_mus.add_argument("--out-dir", required=True)
    p_mus.add_argument("--count", type=int, default=4)
    p_mus.add_argument("--prompt", action="append", help="Custom music prompt(s) (repeatable)")
    p_mus.add_argument("--prefix", default="jazz_track")
    p_mus.add_argument("--upload-library", action="store_true")
    p_mus.add_argument("--style", default="vintage jazz")
    p_mus.add_argument("--tags", default=None)
    p_mus.add_argument("--catalog", default=str(DEFAULT_CATALOG_PATH))
    p_mus.add_argument("--project-id", default=DEFAULT_PROJECT_ID)
    p_mus.add_argument("--location", default=DEFAULT_LOCATION)
    p_mus.set_defaults(func=cmd_compose_music)

    # master-audio
    p_mas = sub.add_parser("master-audio", help="Master tracks to -15 LUFS 48kHz AAC with 4s crossfades")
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
    p_exp.add_argument("--title", required=True, help="Episode title (no model names)")
    p_exp.add_argument("--summary", required=True, help="Scene description for YouTube SEO")
    p_exp.add_argument("--mood", default="Cozy Vintage Jazz & Living Painting Ambience")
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
