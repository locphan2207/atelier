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
from atelier.fal import _get_fal_key, generate_fal_loop
from atelier.seo import assert_no_model_names, generate_seo_metadata, write_seo_files
from atelier.vertex import (
    compose_jazz_suite,
    edit_omni_video,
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
    lock_static_background,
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

    for bad in (
        "Animated with Veo 3.1 and Lyria jazz",
        "Powered by Gemini Omni 1.2 Flash",
        "Made with Seedance 2.6",
        "Rendered in Kling 4.0",
    ):
        with pytest.raises(ValueError, match="model names"):
            assert_no_model_names(bad)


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


def test_lock_static_background_stabilizes_jitter_and_preserves_motion(tmp_path: Path) -> None:
    import cv2

    w, h, n = 320, 180, 24
    rng = np.random.default_rng(7)

    # Create textured static "house" painting with crisp vertical/horizontal grid lines
    base = np.full((h, w, 3), (65, 75, 90), dtype=np.uint8)
    for x in range(20, w - 20, 32):
        cv2.rectangle(base, (x, 25), (x + 22, 105), (90, 110, 145), -1)
        cv2.rectangle(base, (x + 5, 38), (x + 17, 58), (110, 195, 235), -1)
        cv2.rectangle(base, (x + 5, 70), (x + 17, 90), (110, 195, 235), -1)
    # Add fine painterly grain
    grain = rng.integers(-12, 13, size=(h, w, 3), dtype=np.int16)
    base = np.clip(base.astype(np.int16) + grain, 0, 255).astype(np.uint8)

    ref_png = tmp_path / "base_painting.png"
    cv2.imwrite(str(ref_png), base)

    # Build jittery raw video: +/-2px horizontal shake + wall pixel noise + 1-frame exposure dip
    # PLUS a real moving foreground character block walking cleanly across the bottom strip!
    raw_mp4 = tmp_path / "jittery_raw.mp4"
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{w}x{h}", "-pix_fmt", "bgr24", "-r", "24",
        "-i", "-",
        "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p",
        str(raw_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for i in range(n):
        frame = base.copy()
        # Moving foreground actor (32x32 crimson block gliding right then back to start)
        phase = abs(((i / (n / 2.0)) % 2.0) - 1.0)
        cx = int(60 + (1.0 - phase) * 140)
        cv2.rectangle(frame, (cx, 128), (cx + 30, 166), (35, 55, 215), -1)
        # Inject alternating +/-2px horizontal camera vibration + high-freq VAE noise
        dx = 2.0 if (i % 2 == 0) else -2.0
        M = np.array([[1.0, 0.0, dx], [0.0, 1.0, 0.0]], dtype=np.float32)
        frame = cv2.warpAffine(frame, M, (w, h), borderMode=cv2.BORDER_REPLICATE)
        shimmer = rng.integers(-8, 9, size=(h, w, 3), dtype=np.int16)
        frame = np.clip(frame.astype(np.int16) + shimmer, 0, 255).astype(np.uint8)
        if i == 12:
            # Single-frame exposure dip
            frame = np.clip(frame.astype(np.int16) - 14, 0, 255).astype(np.uint8)
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    assert proc.wait() == 0

    locked_mp4 = tmp_path / "locked.mp4"
    mask_dbg = tmp_path / "mask_debug.png"
    stats = lock_static_background(
        input_mp4=raw_mp4,
        output_mp4=locked_mp4,
        reference_image=ref_png,
        mask_debug_png=mask_dbg,
    )
    assert locked_mp4.exists()
    assert mask_dbg.exists()
    # Overall jitter reduced sharply
    assert stats["locked_f2f_mad"] < stats["raw_f2f_mad"] * 0.45

    # Verify static top "houses" band is nearly frozen while bottom moving actor still moves!
    cap = cv2.VideoCapture(str(locked_mp4))
    out_frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        out_frames.append(f)
    cap.release()
    assert len(out_frames) == n

    house_diffs = [
        float(np.mean(np.abs(out_frames[i][25:105, 20:300].astype(np.float32) - out_frames[i + 1][25:105, 20:300].astype(np.float32))))
        for i in range(n - 1)
    ]
    actor_diff_mid = float(
        np.mean(np.abs(out_frames[0][125:170, 55:240].astype(np.float32) - out_frames[n // 2][125:170, 55:240].astype(np.float32)))
    )
    assert np.mean(house_diffs) < 1.5
    assert actor_diff_mid > 6.0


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


def test_cli_animate_defaults_to_kling_raw_and_omni_locks_background(tmp_path: Path) -> None:
    ref_img = tmp_path / "scene.png"
    Image.new("RGB", (320, 180), (80, 90, 100)).save(ref_img)
    sample_vid = _make_test_video(tmp_path / "sample_src.mp4", duration=1.0, width=320, height=180)
    sample_bytes = sample_vid.read_bytes()

    def _fake_video(image_path, motion_prompt, out_mp4, **kwargs):
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        out_mp4.write_bytes(sample_bytes)
        return out_mp4

    # 1. Default `atelier animate` uses Kling 4.0 raw (no clean-plate lock-off)
    out_kling = tmp_path / "kling_loop.mp4"
    with patch("atelier.cli.generate_fal_loop", side_effect=_fake_video) as mock_fal:
        rc = cli_main(
            [
                "animate",
                "--image",
                str(ref_img),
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
        assert out_kling.exists()
        assert not (tmp_path / "kling_loop_raw.mp4").exists()

    # 2. `--backend omni` auto-locks static background and preserves *_raw.mp4
    out_omni = tmp_path / "omni_loop.mp4"
    mask_png = tmp_path / "mask.png"
    with patch("atelier.cli.generate_omni_loop", side_effect=_fake_video) as mock_omni:
        rc = cli_main(
            [
                "animate",
                "--backend",
                "omni",
                "--image",
                str(ref_img),
                "--motion",
                "gentle chimney smoke",
                "--duration",
                "6",
                "--mask-debug",
                str(mask_png),
                "--out",
                str(out_omni),
            ]
        )
        assert rc == 0
        assert mock_omni.called
        assert out_omni.exists()
        assert (tmp_path / "omni_loop_raw.mp4").exists()
        assert mask_png.exists()

    # 3. Standalone lock-background CLI command still works
    re_locked = tmp_path / "relocked.mp4"
    rc_lock = cli_main(
        [
            "lock-background",
            "--input",
            str(sample_vid),
            "--ref",
            str(ref_img),
            "--out",
            str(re_locked),
        ]
    )
    assert rc_lock == 0
    assert re_locked.exists()

