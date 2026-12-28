"""Unit and integration tests for the Atelier chat-first living painting toolkit."""

from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from PIL import Image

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
    list_assets,
    load_catalog,
    register_asset,
)
from atelier.cli import main as cli_main, parse_duration_sec
from atelier.config import DEFAULT_CATALOG_PATH
from atelier.seo import assert_no_model_names, generate_seo_metadata, write_seo_files
from atelier.vertex import (
    compose_jazz_suite,
    generate_painting,
    generate_veo_loop,
)
from atelier.video import (
    apply_slim_frame,
    build_crossfade_loop,
    create_slim_gilded_frame_png,
    export_thumbnail,
    inspect_frames,
)


def _make_test_video(path: Path, duration: float = 5.0, width: int = 320, height: int = 180) -> Path:
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"testsrc2=size={width}x{height}:rate=24:duration={duration:.2f}",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        str(path),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return path


def _make_test_wav(path: Path, freq: int = 220, duration: float = 4.0) -> Path:
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency={freq}:sample_rate=48000:duration={duration:.2f}",
        "-ac",
        "2",
        str(path),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return path


def test_extract_transparent_asset_preserves_interior_green(tmp_path: Path) -> None:
    # Pure #00FF00 background with a warm-crimson + dark-pine-green subject centered inside
    arr = np.zeros((160, 160, 3), dtype=np.uint8)
    arr[..., 1] = 255
    arr[40:120, 40:120] = [180, 50, 40]  # crimson coat
    arr[60:95, 60:95] = [25, 90, 35]  # interior dark pine green wreath

    raw_png = tmp_path / "raw_chroma.png"
    Image.fromarray(arr, mode="RGB").save(raw_png)

    out_png = tmp_path / "extracted.png"
    rgba = extract_transparent_asset(raw_png, output_png=out_png)
    assert out_png.exists()
    assert rgba.mode == "RGBA"
    # Tightly cropped around the 80x80 subject (+ small 2px pad)
    assert 78 <= rgba.width <= 90
    assert 78 <= rgba.height <= 90
    rgba_arr = np.asarray(rgba)
    # Interior center pixel (dark pine green) remains fully opaque
    cy, cx = rgba_arr.shape[0] // 2, rgba_arr.shape[1] // 2
    assert rgba_arr[cy, cx, 3] == 255


def test_repo_catalog_loads_and_registers_assets(tmp_path: Path) -> None:
    repo_cat = load_catalog(DEFAULT_CATALOG_PATH)
    assert repo_cat.drive_folders.root == "1n-LaixohyLugnPA4MMIGi3Pn0ZKXdKWl"
    assert repo_cat.drive_folders.folder_id_for("characters")
    assert repo_cat.drive_folders.folder_id_for("houses")
    assert repo_cat.drive_folders.folder_id_for("props")
    assert repo_cat.drive_folders.folder_id_for("music")

    cat_copy = tmp_path / "catalog.json"
    cat_copy.write_text(DEFAULT_CATALOG_PATH.read_text(encoding="utf-8"), encoding="utf-8")

    asset = LibraryAsset(
        id="char_winter_couple",
        category="characters",
        name="Strolling Winter Couple",
        filename="char_winter_couple.png",
        style="watercolor storybook",
        tags=["winter", "couple"],
        drive_file_id="abc123",
        drive_url="https://drive.google.com/file/d/abc123/view",
    )
    register_asset(asset, catalog_path=cat_copy)
    found = list_assets(catalog_path=cat_copy, category="characters", tag="winter")
    assert len(found) == 1
    assert found[0].id == "char_winter_couple"


def test_vertex_painting_and_veo_modes(tmp_path: Path) -> None:
    ref_img = tmp_path / "ref.png"
    Image.new("RGB", (64, 36), (120, 90, 60)).save(ref_img)

    fake_png_b64 = base64.b64encode(ref_img.read_bytes()).decode("ascii")

    with patch("atelier.vertex._post_json") as mock_post:
        mock_post.return_value = {
            "candidates": [
                {"content": {"parts": [{"inlineData": {"data": fake_png_b64}}]}}
            ]
        }
        out_paint = tmp_path / "painting.png"
        generate_painting(
            scene_prompt="Quiet misty Kyoto canal at dusk",
            out_path=out_paint,
            style="traditional Japanese woodblock print",
            reference_images=[ref_img],
        )
        assert out_paint.exists()
        payload = mock_post.call_args.args[1]
        assert payload["generationConfig"]["imageConfig"]["aspectRatio"] == "16:9"
        # Reference image + text part
        assert len(payload["contents"][0]["parts"]) == 2
        assert "woodblock" in payload["contents"][0]["parts"][1]["text"]

    fake_mp4_b64 = base64.b64encode(b"fake-mp4-bytes").decode("ascii")
    with patch("atelier.vertex._post_json") as mock_post:
        mock_post.side_effect = [
            {"name": "projects/p/locations/l/operations/op-1", "done": False},
            {"done": True, "response": {"videos": [{"bytesBase64Encoded": fake_mp4_b64}]}},
        ]
        out_fl = tmp_path / "veo_first_last.mp4"
        generate_veo_loop(
            image_path=ref_img,
            motion_prompt="soft drifting mist and gentle ripples on the canal",
            out_mp4=out_fl,
            mode="first-last",
            poll_interval_sec=0.0,
        )
        assert out_fl.read_bytes() == b"fake-mp4-bytes"
        req_payload = mock_post.call_args_list[0].args[1]
        inst = req_payload["instances"][0]
        assert "lastFrame" in inst
        assert inst["lastFrame"] == inst["image"]
        assert "locked-off static tripod camera" in inst["prompt"]

    with patch("atelier.vertex._post_json") as mock_post:
        mock_post.return_value = {
            "name": "op-2",
            "done": True,
            "response": {"videos": [{"bytesBase64Encoded": fake_mp4_b64}]},
        }
        out_xf = tmp_path / "veo_crossfade.mp4"
        generate_veo_loop(
            image_path=ref_img,
            motion_prompt="soft snow drifting past warm cottage windows",
            out_mp4=out_xf,
            mode="crossfade",
            poll_interval_sec=0.0,
        )
        req_payload = mock_post.call_args.args[1]
        assert "lastFrame" not in req_payload["instances"][0]

    other_img = tmp_path / "frame_b.png"
    Image.new("RGB", (64, 36), (40, 60, 100)).save(other_img)
    with patch("atelier.vertex._post_json") as mock_post:
        mock_post.return_value = {
            "name": "op-3",
            "done": True,
            "response": {"videos": [{"bytesBase64Encoded": fake_mp4_b64}]},
        }
        out_ab = tmp_path / "veo_ab.mp4"
        generate_veo_loop(
            image_path=ref_img,
            last_image_path=other_img,
            motion_prompt="strolling couple walks onto the stone bridge",
            out_mp4=out_ab,
            mode="first-last",
            poll_interval_sec=0.0,
        )
        inst_ab = mock_post.call_args.args[1]["instances"][0]
        assert inst_ab["lastFrame"] != inst_ab["image"]


def test_compose_jazz_suite_mocked(tmp_path: Path) -> None:
    fake_wav_b64 = base64.b64encode(b"RIFF....WAVE").decode("ascii")
    with patch("atelier.vertex._post_json") as mock_post:
        mock_post.return_value = {"predictions": [{"bytesBase64Encoded": fake_wav_b64}]}
        tracks = compose_jazz_suite(
            prompts=["warm acoustic trio", "soft muted trumpet"],
            out_dir=tmp_path / "music",
            prefix="cozy_jazz",
        )
        assert len(tracks) == 2
        assert all(t.exists() for t in tracks)


def test_audio_video_and_cli_export_pipeline(tmp_path: Path) -> None:
    raw_vid = _make_test_video(tmp_path / "raw.mp4", duration=5.0)
    wav1 = _make_test_wav(tmp_path / "t1.wav", freq=220, duration=4.0)
    wav2 = _make_test_wav(tmp_path / "t2.wav", freq=330, duration=4.0)

    # 1. Crossfade loop
    loop_vid = build_crossfade_loop(raw_vid, tmp_path / "loop.mp4", crossfade_sec=1.0)
    assert 3.5 <= probe_duration(loop_vid) <= 4.3

    # 2. Slim gilded frame overlay
    frame_png = create_slim_gilded_frame_png(tmp_path / "frame.png", width=320, height=180)
    frm_arr = np.asarray(Image.open(frame_png))
    assert frm_arr[0, 0, 3] == 255  # border opaque
    assert frm_arr[90, 160, 3] == 0  # interior transparent
    framed_vid = apply_slim_frame(loop_vid, tmp_path / "framed.mp4")
    assert framed_vid.exists()

    # 3. Frame inspection + contact sheet
    frames, sheet = inspect_frames(framed_vid, tmp_path / "inspect", num_frames=4)
    assert len(frames) == 4
    assert sheet.exists()

    # 4. Audio mastering (-15 LUFS, 48 kHz AAC) — lets last song finish naturally by default
    # Cycle is 4s + 4s - 1s = 7s; targeting 8s adds one more whole 4s track (-1s xfade) = ~10s
    master_m4a = master_soundtrack(
        [wav1, wav2],
        tmp_path / "master.m4a",
        target_duration_sec=8.0,
        cfg=AudioMasteringConfig(target_lufs=-15.0, crossfade_sec=1.0),
    )
    master_dur = probe_duration(master_m4a)
    assert 9.5 <= master_dur <= 10.6

    # Optional exact-duration hard trim still works when explicitly requested
    master_exact_m4a = master_soundtrack(
        [wav1, wav2],
        tmp_path / "master_exact.m4a",
        target_duration_sec=8.0,
        cfg=AudioMasteringConfig(target_lufs=-15.0, crossfade_sec=1.0),
        finish_last_track=False,
    )
    assert 7.5 <= probe_duration(master_exact_m4a) <= 8.5

    # 5. Instant stream-copy long-form mux stops when the full soundtrack finishes (-shortest)
    long_mp4 = mux_long_form(framed_vid, master_m4a, tmp_path / "long.mp4")
    assert abs(probe_duration(long_mp4) - master_dur) <= 0.6

    short_mp4 = export_vertical_short(framed_vid, master_m4a, tmp_path / "short.mp4", duration_sec=4.0)
    assert 3.5 <= probe_duration(short_mp4) <= 4.5

    thumb = export_thumbnail(framed_vid, tmp_path / "thumb.png", width=640, height=360, slim_frame=True)
    assert Image.open(thumb).size == (640, 360)

    # 6. Full CLI export subcommand — matches full soundtrack duration by default
    export_dir = tmp_path / "episode_out"
    rc = cli_main(
        [
            "export",
            "--loop",
            str(loop_vid),
            "--audio",
            str(master_m4a),
            "--out-dir",
            str(export_dir),
            "--title",
            "Snowy Alpine Cafe at Dusk",
            "--summary",
            "A warm painterly alpine cafe window as soft snow drifts across the twilight square.",
            "--duration",
            "6s",
            "--short-duration",
            "3",
            "--slim-frame",
            "--tags",
            "alpine,winter,cozy",
        ]
    )
    assert rc == 0
    exported_mp4 = export_dir / "snowy_alpine_cafe_at_dusk_6s.mp4"
    assert exported_mp4.exists()
    # Video must not cut the 10s master soundtrack short at 6s
    assert abs(probe_duration(exported_mp4) - master_dur) <= 0.6
    # Shorts and screenshot-copy thumbnails are skipped by default
    assert not (export_dir / "snowy_alpine_cafe_at_dusk_short_9x16.mp4").exists()
    assert not (export_dir / "snowy_alpine_cafe_at_dusk_thumbnail.png").exists()
    meta = json.loads((export_dir / "metadata.json").read_text(encoding="utf-8"))
    assert "Snowy Alpine Cafe at Dusk" in meta["title"]
    assert (export_dir / "metadata.txt").exists()


def test_seo_forbids_model_names(tmp_path: Path) -> None:
    seo = generate_seo_metadata(
        title="Rainy Parisian Bookshop",
        scene_summary="Warm lamplight glows inside a quiet corner bookshop.",
        duration_label="1 Hour",
    )
    j_path, t_path = write_seo_files(seo, tmp_path)
    assert j_path.exists() and t_path.exists()

    with pytest.raises(ValueError, match="model names"):
        assert_no_model_names("Animated with Veo 3.1 and Lyria jazz")


def test_parse_duration_sec() -> None:
    assert parse_duration_sec("10m") == 600.0
    assert parse_duration_sec("1h") == 3600.0
    assert parse_duration_sec("3h") == 10800.0
    assert parse_duration_sec("45s") == 45.0
