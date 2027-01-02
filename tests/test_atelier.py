"""Unit and integration tests for the Atelier chat-first living painting toolkit."""

from __future__ import annotations

import base64
import io
import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from PIL import Image

import atelier.config as atelier_config
import atelier.vertex as atelier_vertex
import atelier.video as atelier_video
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
from atelier.fal import _get_fal_key, generate_fal_loop
from atelier.seo import assert_no_model_names, generate_seo_metadata, lint_seo, write_seo_files
from atelier.spend import estimate_cost_usd, load_spend_ledger, resolve_spend_log_path
from atelier.vertex import (
    _load_image_part,
    edit_omni_video,
    edit_painting,
    generate_omni_loop,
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
        assert payload["generationConfig"]["imageConfig"]["imageSize"] == "4K"
        # Reference image + text part
        assert len(payload["contents"][0]["parts"]) == 2
        assert "woodblock" in payload["contents"][0]["parts"][1]["text"]

        with pytest.raises(ValueError, match="Unsupported image_size"):
            generate_painting(
                scene_prompt="Invalid size test",
                out_path=out_paint,
                image_size="8K",
            )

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


def test_ai_music_and_lock_background_hard_blocked() -> None:
    assert not hasattr(atelier_config, "MUSIC_MODEL")
    assert not hasattr(atelier_vertex, "generate_jazz_track")
    assert not hasattr(atelier_vertex, "compose_jazz_suite")
    assert not hasattr(atelier_video, "lock_static_background")

    for forbidden_cmd in (
        ["compose-music", "--out-dir", "/tmp/music"],
        ["lock-background", "--input", "in.mp4", "--out", "out.mp4"],
    ):
        with pytest.raises(SystemExit) as exc:
            cli_main(forbidden_cmd)
        assert exc.value.code != 0


def test_vertex_ref_and_edit_payload_optimization(tmp_path: Path) -> None:
    # 1. Large opaque 2400x1600 PNG reference is downscaled to <=1024px and encoded as compact JPEG
    rng = np.random.default_rng(12)
    big_rgb = rng.integers(0, 256, size=(1600, 2400, 3), dtype=np.uint8)
    big_png = tmp_path / "big_ref.png"
    Image.fromarray(big_rgb, mode="RGB").save(big_png, format="PNG")
    raw_size = big_png.stat().st_size

    ref_part = _load_image_part(big_png, max_dim=1024, jpeg_quality=88)
    assert ref_part["inlineData"]["mimeType"] == "image/jpeg"
    decoded_bytes = base64.b64decode(ref_part["inlineData"]["data"])
    assert len(decoded_bytes) < raw_size * 0.25
    with Image.open(io.BytesIO(decoded_bytes)) as sent_im:
        assert max(sent_im.size) == 1024
        assert sent_im.size == (1024, 683)

    # 2. Small 320x240 style swatch is NOT upscaled
    swatch_png = tmp_path / "swatch.png"
    Image.new("RGB", (320, 240), (140, 100, 70)).save(swatch_png, format="PNG")
    swatch_part = _load_image_part(swatch_png, max_dim=1024, jpeg_quality=88)
    assert swatch_part["inlineData"]["mimeType"] == "image/jpeg"
    with Image.open(io.BytesIO(base64.b64decode(swatch_part["inlineData"]["data"]))) as sw_im:
        assert sw_im.size == (320, 240)

    # 3. Transparent RGBA library asset preserves alpha as optimized PNG capped at <=1024px
    rgba_arr = np.zeros((1600, 1200, 4), dtype=np.uint8)
    rgba_arr[200:1400, 200:1000] = [180, 70, 50, 255]
    rgba_png = tmp_path / "asset_rgba.png"
    Image.fromarray(rgba_arr, mode="RGBA").save(rgba_png, format="PNG")
    rgba_part = _load_image_part(rgba_png, max_dim=1024, jpeg_quality=88)
    assert rgba_part["inlineData"]["mimeType"] == "image/png"
    with Image.open(io.BytesIO(base64.b64decode(rgba_part["inlineData"]["data"]))) as a_im:
        assert a_im.mode == "RGBA"
        assert max(a_im.size) == 1024

    # 4. edit_painting keeps 4K (3840x2160) crisp source as JPEG and requests 4K output
    scene_png = tmp_path / "scene_4k.png"
    Image.new("RGB", (3840, 2160), (45, 55, 75)).save(scene_png, format="PNG")
    fake_out_b64 = base64.b64encode(swatch_png.read_bytes()).decode("ascii")
    with patch("atelier.vertex._post_json") as mock_post:
        mock_post.return_value = {
            "candidates": [{"content": {"parts": [{"inlineData": {"data": fake_out_b64}}]}}]
        }
        edited_out = tmp_path / "edited.png"
        edit_painting(scene_png, "Remove static fireworks from sky", edited_out)
        assert edited_out.exists()
        req_payload = mock_post.call_args.args[1]
        assert req_payload["generationConfig"]["imageConfig"]["imageSize"] == "4K"
        sent_part = req_payload["contents"][0]["parts"][0]["inlineData"]
        assert sent_part["mimeType"] == "image/jpeg"
        with Image.open(io.BytesIO(base64.b64decode(sent_part["data"]))) as e_im:
            assert e_im.size == (3840, 2160)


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

    for bad in (
        "Animated with Veo 3.1 and Lyria jazz",
        "Powered by Gemini Omni 1.2 Flash",
        "Made with Seedance 2.6",
        "Rendered in Kling 4.0",
    ):
        with pytest.raises(ValueError, match="model names"):
            assert_no_model_names(bad)


def test_seo_publishes_title_and_description_verbatim() -> None:
    title = "Christmas TV Art | Snowy Canal Village 🎄 Vintage Christmas Jazz"
    summary = "Cozy Christmas TV art: a snowy canal village glows.\n\n#ChristmasTVArt #ChristmasJazz #ChristmasVillage"
    seo = generate_seo_metadata(title=title, scene_summary=summary, tags=["christmas tv art", "frame tv art"])
    assert seo.title == title
    assert seo.description.strip() == summary
    assert seo.tags == ["christmas tv art", "frame tv art"]
    assert "LUFS" not in seo.description
    assert lint_seo(seo) == []


def test_seo_rejects_tech_jargon() -> None:
    for bad in ("Mastered to -15 LUFS", "48 kHz stereo", "Rendered in 1080p", "H.264 video", "AAC audio"):
        with pytest.raises(ValueError, match="technical jargon"):
            generate_seo_metadata(title="Snowy Canal Village", scene_summary=bad)


def test_seo_lint_flags_packaging_issues() -> None:
    seo = generate_seo_metadata(
        title="Christmas TV Art | A Snowy Christmas by the Canal 🎄 Vintage TV Art & Christmas Jazz 1 Hour 4K",
        scene_summary="A snowy canal village. #one",
    )
    warnings = " ".join(lint_seo(seo))
    assert "characters" in warnings
    assert "duration" in warnings
    assert "resolution" in warnings
    assert "hashtags" in warnings


def test_parse_duration_sec() -> None:
    assert parse_duration_sec("10m") == 600.0
    assert parse_duration_sec("1h") == 3600.0
    assert parse_duration_sec("3h") == 10800.0
    assert parse_duration_sec("45s") == 45.0


def test_vertex_omni_loop_and_edit_mocked(tmp_path: Path) -> None:
    frame_a = tmp_path / "frame_a.png"
    frame_b = tmp_path / "frame_b.png"
    Image.new("RGB", (64, 36), (90, 75, 65)).save(frame_a)
    Image.new("RGB", (64, 36), (55, 85, 110)).save(frame_b)

    fake_mp4_b64 = base64.b64encode(b"omni-mp4-bytes").decode("ascii")
    completed_resp = {
        "id": "inter-123",
        "model": "gemini-omni-1.2-flash",
        "status": "completed",
        "usage": {"total_output_tokens": 52128},
        "steps": [
            {
                "type": "model_output",
                "content": [
                    {"type": "video", "mime_type": "video/mp4", "data": fake_mp4_b64}
                ],
            }
        ],
    }

    # 1. Start=End first-last loop with async polling + meta_out
    with patch("atelier.vertex._post_json") as mock_post, patch("atelier.vertex._get_json") as mock_get:
        mock_post.return_value = {"id": "inter-123", "status": "in_progress"}
        mock_get.side_effect = [
            {"id": "inter-123", "status": "in_progress"},
            completed_resp,
        ]
        out_mp4 = tmp_path / "omni_loop.mp4"
        meta_json = tmp_path / "omni_meta.json"
        generate_omni_loop(
            image_path=frame_a,
            motion_prompt="chimney smoke curling up and dog wagging tail",
            out_mp4=out_mp4,
            mode="first-last",
            duration_sec=6,
            seed=42,
            poll_interval_sec=0.0,
            meta_out=meta_json,
        )
        assert out_mp4.read_bytes() == b"omni-mp4-bytes"
        meta = json.loads(meta_json.read_text(encoding="utf-8"))
        assert meta["interaction_id"] == "inter-123"
        req_url, req_payload = mock_post.call_args.args[0], mock_post.call_args.args[1]
        assert req_url.endswith("/locations/global/interactions")
        assert req_payload["model"] == "gemini-omni-1.2-flash"
        assert req_payload["response_format"][0]["duration"] == "6s"
        assert req_payload["response_format"][0]["delivery"] == "inline"
        assert req_payload["generation_config"]["seed"] == 42
        # Text + 2 identical image blocks
        assert len(req_payload["input"]) == 3
        assert req_payload["input"][1]["data"] == req_payload["input"][2]["data"]
        assert "NO scene cuts" in req_payload["input"][0]["text"]

    # 2. A -> B distinct end frame
    with patch("atelier.vertex._post_json") as mock_post:
        mock_post.return_value = completed_resp
        out_ab = tmp_path / "omni_ab.mp4"
        generate_omni_loop(
            image_path=frame_a,
            last_image_path=frame_b,
            motion_prompt="woman walks smoothly from left to right",
            out_mp4=out_ab,
            mode="first-last",
            duration_sec=10,
            poll_interval_sec=0.0,
        )
        req_payload = mock_post.call_args.args[1]
        assert req_payload["input"][1]["data"] != req_payload["input"][2]["data"]

    # 3. Crossfade mode (single start image, supports up to 15s)
    with patch("atelier.vertex._post_json") as mock_post:
        mock_post.return_value = completed_resp
        out_xf = tmp_path / "omni_xf.mp4"
        generate_omni_loop(
            image_path=frame_a,
            motion_prompt="soft drifting autumn leaves",
            out_mp4=out_xf,
            mode="crossfade",
            duration_sec=14,
            poll_interval_sec=0.0,
        )
        req_payload = mock_post.call_args.args[1]
        assert len(req_payload["input"]) == 2

    # 4. Out-of-range duration raises ValueError
    with pytest.raises(ValueError, match="out of range"):
        generate_omni_loop(
            image_path=frame_a,
            motion_prompt="too long",
            out_mp4=tmp_path / "bad.mp4",
            mode="first-last",
            duration_sec=12,
        )

    # 5. Conversational multi-turn edit
    with patch("atelier.vertex._post_json") as mock_post:
        mock_post.return_value = completed_resp
        edited = tmp_path / "edited.mp4"
        edit_omni_video(
            previous_interaction_id="inter-123",
            edit_instructions="Keep the coffee steam steady with no snap at the end",
            out_mp4=edited,
            duration_sec=6,
            poll_interval_sec=0.0,
        )
        assert edited.read_bytes() == b"omni-mp4-bytes"
        edit_payload = mock_post.call_args.args[1]
        assert edit_payload["previous_interaction_id"] == "inter-123"
        assert edit_payload["generation_config"]["video_config"]["task"] == "edit"


def test_720p_video_drafts_rejected(tmp_path: Path) -> None:
    frame_a = tmp_path / "frame_a.png"
    Image.new("RGB", (64, 36), (90, 75, 65)).save(frame_a)

    with pytest.raises(ValueError, match="720p"):
        generate_fal_loop(
            image_path=frame_a,
            motion_prompt="soft snow",
            out_mp4=tmp_path / "bad_fal.mp4",
            resolution="720p",
        )

    with pytest.raises(ValueError, match="720p"):
        generate_omni_loop(
            image_path=frame_a,
            motion_prompt="soft snow",
            out_mp4=tmp_path / "bad_omni.mp4",
            resolution="720p",
        )

    with pytest.raises(ValueError, match="720p"):
        generate_veo_loop(
            image_path=frame_a,
            motion_prompt="soft snow",
            out_mp4=tmp_path / "bad_veo.mp4",
            resolution="720p",
        )

    with pytest.raises(SystemExit) as exc:
        cli_main(
            [
                "animate",
                "--image",
                str(frame_a),
                "--motion",
                "soft snow",
                "--resolution",
                "720p",
                "--out",
                str(tmp_path / "bad_cli.mp4"),
            ]
        )
    assert exc.value.code != 0


def test_fal_kling_and_seedance_loops_mocked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    frame_a = tmp_path / "frame_a.png"
    frame_b = tmp_path / "frame_b.png"
    Image.new("RGB", (64, 36), (90, 75, 65)).save(frame_a)
    Image.new("RGB", (64, 36), (55, 85, 110)).save(frame_b)

    monkeypatch.setenv("FAL_RAW_KEY", "id-raw:sec-raw")
    monkeypatch.setenv("FAL_KEY", "id-other:sec-other")
    assert _get_fal_key() == "id-raw:sec-raw"

    # 1. Kling 4.0 first-last (Start = End) with polling + meta_out
    with (
        patch("atelier.fal._fal_json") as mock_json,
        patch("atelier.fal._download_bytes", return_value=b"kling-mp4-bytes"),
    ):
        mock_json.side_effect = [
            {
                "request_id": "req-kling-1",
                "status_url": "https://queue.fal.run/status/1",
                "response_url": "https://queue.fal.run/resp/1",
            },
            {"status": "IN_PROGRESS"},
            {"status": "COMPLETED"},
            {"video": {"url": "https://cdn.fal.media/out.mp4"}},
        ]
        out_mp4 = tmp_path / "kling_loop.mp4"
        meta_json = tmp_path / "kling_meta.json"
        generate_fal_loop(
            image_path=frame_a,
            motion_prompt="woman walks dog left to right across empty plaza",
            out_mp4=out_mp4,
            provider="kling",
            mode="first-last",
            duration_sec=15,
            resolution="1080p",
            poll_interval_sec=0.0,
            meta_out=meta_json,
        )
        assert out_mp4.read_bytes() == b"kling-mp4-bytes"
        meta = json.loads(meta_json.read_text(encoding="utf-8"))
        assert meta["request_id"] == "req-kling-1"
        assert meta["provider"] == "kling"
        method, url = mock_json.call_args_list[0].args[:2]
        payload = mock_json.call_args_list[0].kwargs["payload"]
        assert method == "POST"
        assert url.endswith("/kling/v4/image-to-video")
        assert payload["duration"] == 15
        assert payload["hdr"] is False
        assert payload["start_image_url"] == payload["end_image_url"]
        assert "locked-off static tripod camera" in payload["prompt"]

    # 2. Seedance 2.6 crossfade (single start image, string duration)
    with (
        patch("atelier.fal._fal_json") as mock_json,
        patch("atelier.fal._download_bytes", return_value=b"seedance-mp4-bytes"),
    ):
        mock_json.side_effect = [
            {
                "request_id": "req-seed-1",
                "status_url": "https://queue.fal.run/status/2",
                "response_url": "https://queue.fal.run/resp/2",
            },
            {"status": "COMPLETED"},
            {"video": {"url": "https://cdn.fal.media/out2.mp4"}},
        ]
        out_sd = tmp_path / "seedance_xf.mp4"
        generate_fal_loop(
            image_path=frame_a,
            motion_prompt="soft drifting autumn leaves",
            out_mp4=out_sd,
            provider="seedance",
            mode="crossfade",
            duration_sec=10,
            poll_interval_sec=0.0,
        )
        assert out_sd.read_bytes() == b"seedance-mp4-bytes"
        payload = mock_json.call_args_list[0].kwargs["payload"]
        assert payload["duration"] == "10"
        assert "end_image_url" not in payload
        assert payload["generate_audio"] is False

    # 3. Duration range validation
    with pytest.raises(ValueError, match="out of range"):
        generate_fal_loop(
            image_path=frame_a,
            motion_prompt="too long",
            out_mp4=tmp_path / "bad.mp4",
            provider="kling",
            duration_sec=45,
        )


def test_spend_ledger_and_cli_raw_workflow(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ep_dir = tmp_path / "workspace" / "snowy_canal"
    ep_dir.mkdir(parents=True)
    spend_path, slug = resolve_spend_log_path(ep_dir / "assets" / "char.png")
    assert slug == "snowy_canal"
    assert spend_path == ep_dir / "spend.json"

    assert estimate_cost_usd("painting", "gemini-3.1-flash-image") == 0.04
    assert estimate_cost_usd("painting", "gemini-3.1-flash-image", {"image_size": "4K"}) == 0.15
    assert estimate_cost_usd(
        "animate",
        "kling/v4/image-to-video",
        {"backend": "kling", "duration_sec": 15, "resolution": "1080p"},
    ) == 3.525

    # Prepare synthetic chroma image and video clip
    chroma_arr = np.zeros((100, 100, 3), dtype=np.uint8)
    chroma_arr[..., 1] = 255
    chroma_arr[25:75, 25:75] = [180, 40, 30]
    chroma_png = ep_dir / "raw_chroma.png"
    Image.fromarray(chroma_arr, mode="RGB").save(chroma_png)

    sample_vid = _make_test_video(tmp_path / "sample_src.mp4", duration=1.0, width=320, height=180)
    sample_bytes = sample_vid.read_bytes()

    def _fake_painting(scene_prompt, out_path, **kwargs):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (320, 180), (80, 90, 100)).save(out_path)
        return out_path

    def _fake_edit(source_image, edit_instructions, out_path, **kwargs):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (320, 180), (70, 85, 105)).save(out_path)
        return out_path

    def _fake_isolated(subject_prompt, category, out_path, **kwargs):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(chroma_png.read_bytes())
        return out_path

    def _fake_video(image_path, motion_prompt, out_mp4, **kwargs):
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        out_mp4.write_bytes(sample_bytes)
        return out_mp4

    scene_png = ep_dir / "scene.png"
    edited_png = ep_dir / "scene_frame0.png"
    paid_asset = ep_dir / "assets" / "walker.png"
    free_asset = ep_dir / "assets" / "local_extract.png"
    out_kling = ep_dir / "loop.mp4"
    out_omni = ep_dir / "omni_loop.mp4"

    # 1. atelier painting defaults to 4K and logs $0.15
    with patch("atelier.cli.generate_painting", side_effect=_fake_painting) as mock_paint:
        assert cli_main(["painting", "--prompt", "Snowy canal", "--out", str(scene_png)]) == 0
        assert mock_paint.call_args.kwargs["image_size"] == "4K"
    out_txt = capsys.readouterr().out
    assert "cumulative spend: $0.15" in out_txt

    # 2. atelier edit defaults to 4K and logs +$0.15 -> $0.30
    with patch("atelier.cli.edit_painting", side_effect=_fake_edit) as mock_edit:
        assert cli_main(
            [
                "edit",
                "--image",
                str(scene_png),
                "--instructions",
                "Clear walkers from plaza",
                "--out",
                str(edited_png),
            ]
        ) == 0
        assert mock_edit.call_args.kwargs["image_size"] == "4K"
    out_txt = capsys.readouterr().out
    assert "cumulative spend: $0.30" in out_txt

    # 3. atelier extract-asset --prompt logs +$0.04 -> $0.34
    with patch("atelier.cli.generate_isolated_asset", side_effect=_fake_isolated):
        assert cli_main(
            [
                "extract-asset",
                "--prompt",
                "winter lantern",
                "--category",
                "props",
                "--out",
                str(paid_asset),
            ]
        ) == 0
    out_txt = capsys.readouterr().out
    assert "cumulative spend: $0.34" in out_txt

    # 4. atelier extract-asset --input is local ($0) and must NOT append to spend.json
    assert cli_main(["extract-asset", "--input", str(chroma_png), "--out", str(free_asset)]) == 0
    out_txt = capsys.readouterr().out
    assert "Spend logged" not in out_txt

    # 5. Default `atelier animate` uses Kling 4.0 raw 15s 1080p (+$3.525 -> $3.865)
    with patch("atelier.cli.generate_fal_loop", side_effect=_fake_video) as mock_fal:
        rc = cli_main(
            [
                "animate",
                "--image",
                str(edited_png),
                "--motion",
                "woman walks dog left to right",
                "--out",
                str(out_kling),
            ]
        )
        assert rc == 0
        assert mock_fal.called
        assert mock_fal.call_args.kwargs["provider"] == "kling"
        assert mock_fal.call_args.kwargs["duration_sec"] == 15
        assert mock_fal.call_args.kwargs["resolution"] == "1080p"
        assert out_kling.exists()
        assert not (ep_dir / "loop_raw.mp4").exists()
    out_txt = capsys.readouterr().out
    assert "cumulative spend: $3.87" in out_txt

    # 6. `--backend omni` also stays raw (no auto-lock-off) and logs +$0.60 -> $4.465
    with patch("atelier.cli.generate_omni_loop", side_effect=_fake_video) as mock_omni:
        rc = cli_main(
            [
                "animate",
                "--backend",
                "omni",
                "--image",
                str(edited_png),
                "--motion",
                "gentle chimney smoke",
                "--duration",
                "6",
                "--out",
                str(out_omni),
            ]
        )
        assert rc == 0
        assert mock_omni.called
        assert out_omni.exists()
        assert not (ep_dir / "omni_loop_raw.mp4").exists()

    ledger = load_spend_ledger(ep_dir / "spend.json")
    assert ledger["episode"] == "snowy_canal"
    assert len(ledger["entries"]) == 5
    assert [e["command"] for e in ledger["entries"]] == [
        "painting",
        "edit",
        "extract-asset",
        "animate",
        "animate",
    ]
    assert ledger["total_usd"] == pytest.approx(4.465, abs=1e-4)
    for entry in ledger["entries"]:
        assert entry["timestamp"].endswith("Z")
        assert entry["model"]
        assert "estimated_usd" in entry


def test_4k_brush_scale_guardrail_and_inspect_painting(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    prompt_4k = atelier_vertex.build_painting_prompt(
        scene_prompt="Snowy Alpine valley",
        style="oil impasto",
        image_size="4K",
    )
    assert "6-foot-wide" in prompt_4k
    assert "75 to 85 inch" in prompt_4k

    prompt_1k = atelier_vertex.build_painting_prompt(
        scene_prompt="Snowy Alpine valley",
        style="oil impasto",
        image_size="1K",
    )
    assert "6-foot-wide" not in prompt_1k

    # 1. Inspect a true 4K painting via CLI
    img_4k = tmp_path / "scene_4k.png"
    Image.new("RGB", (3840, 2160), (60, 75, 95)).save(img_4k)
    qa_4k = tmp_path / "qa_4k"
    assert cli_main(["inspect-painting", "--image", str(img_4k), "--out-dir", str(qa_4k)]) == 0
    out_4k = capsys.readouterr().out
    assert "OK (>=4K)" in out_4k
    assert (qa_4k / "painting_100pct_sheet.jpg").exists()
    assert (qa_4k / "crop_01_sky_upper.png").exists()
    assert (qa_4k / "crop_04_foreground.png").exists()
    with Image.open(qa_4k / "crop_01_sky_upper.png") as crop_im:
        assert crop_im.size == (1200, 900)

    # 2. Inspect a 1080p image flags WARNING (<4K)
    img_1k = tmp_path / "scene_1k.png"
    Image.new("RGB", (1920, 1080), (60, 75, 95)).save(img_1k)
    qa_1k = tmp_path / "qa_1k"
    assert cli_main(["inspect-painting", "--image", str(img_1k), "--out-dir", str(qa_1k)]) == 0
    out_1k = capsys.readouterr().out
    assert "WARNING (<4K)" in out_1k



