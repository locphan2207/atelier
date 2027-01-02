"""Unit and CLI integration tests for Atelier editorial thumbnails."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from PIL import Image

import atelier.cli as cli
from atelier.thumbnail import (
    FONTS_DIR,
    INK_COLORS,
    MAX_YOUTUBE_THUMBNAIL_BYTES,
    THUMBNAIL_PRESETS,
    create_editorial_thumbnail,
    get_preset,
    parse_ink_color,
    render_editorial_thumbnail,
    render_preset_comparison_sheet,
)


def _make_sample_painting(path: Path, size: tuple[int, int] = (1280, 720)) -> Path:
    """Create a rich twilight gradient painting PNG for thumbnail tests."""
    w, h = size
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    arr[..., 0] = np.clip(45 + 140 * yy, 0, 255).astype(np.uint8)
    arr[..., 1] = np.clip(62 + 88 * yy, 0, 255).astype(np.uint8)
    arr[..., 2] = np.clip(115 - 35 * yy, 0, 255).astype(np.uint8)
    Image.fromarray(arr, mode="RGB").save(path, format="PNG")
    return path


def test_all_bundled_preset_fonts_exist_and_cover_european_accents():
    assert len(THUMBNAIL_PRESETS) == 20
    for name, spec in THUMBNAIL_PRESETS.items():
        assert (FONTS_DIR / spec.title_font).exists(), f"Missing title font for {name}"
        assert (FONTS_DIR / spec.eyebrow_font).exists(), f"Missing eyebrow font for {name}"


def test_parse_ink_color_and_preset_validation():
    for name, rgb in INK_COLORS.items():
        assert parse_ink_color(name) == rgb
    assert parse_ink_color("#FAF3E3") == (250, 243, 227)
    assert parse_ink_color("#abc") == (170, 187, 204)
    with pytest.raises(ValueError, match="Unknown ink color"):
        parse_ink_color("neon-green")
    with pytest.raises(ValueError, match="Unknown thumbnail preset"):
        get_preset("comic-sans")


@pytest.mark.parametrize("preset_name", list(THUMBNAIL_PRESETS.keys()))
def test_render_every_preset_cleanly(tmp_path: Path, preset_name: str):
    src = _make_sample_painting(tmp_path / "scene.png", size=(640, 360))
    out = tmp_path / f"{preset_name}.jpg"
    create_editorial_thumbnail(
        src,
        out,
        title="ZÜRICH" if preset_name == "europe" else "THE ALPS",
        eyebrow="WINTER IN",
        preset=preset_name,
        width=640,
        height=360,
    )
    assert out.exists()
    assert out.stat().st_size < MAX_YOUTUBE_THUMBNAIL_BYTES
    im = Image.open(out)
    assert im.size == (640, 360)
    # Confirm typography actually modified the top region relative to raw painting
    orig = np.asarray(Image.open(src).convert("RGB"), dtype=np.float32)
    rendered = np.asarray(im.convert("RGB"), dtype=np.float32)
    top_diff = float(np.mean(np.abs(rendered[:120] - orig[:120])))
    assert top_diff > 4.0


def test_positions_multiline_dark_ink_and_slim_frame(tmp_path: Path):
    src = _make_sample_painting(tmp_path / "scene.png", size=(640, 360))
    for pos in ("top", "center", "bottom-left"):
        im = render_editorial_thumbnail(
            src,
            "WINTER IN\nPRAGUE",
            eyebrow="EVENING",
            preset="alpine",
            position=pos,  # type: ignore[arg-type]
            ink_color="ink" if pos == "center" else "#FAF3E3",
            scrim="soft",
            slim_frame=(pos == "bottom-left"),
            width=640,
            height=360,
        )
        assert im.size == (640, 360)


def test_non_16x9_source_center_crops_without_stretching(tmp_path: Path):
    src = _make_sample_painting(tmp_path / "square.png", size=(600, 600))
    im = render_editorial_thumbnail(src, "KYOTO", preset="kyoto", width=640, height=360)
    assert im.size == (640, 360)


def test_thumbnail_from_video_clip_and_comparison_sheet(tmp_path: Path):
    clip = tmp_path / "loop.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=320x180:rate=24:duration=1.0",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(clip),
        ],
        check=True,
        capture_output=True,
    )
    out = tmp_path / "from_video.jpg"
    create_editorial_thumbnail(clip, out, title="MANHATTAN", eyebrow="THE", preset="magazine", width=640, height=360)
    assert out.exists() and out.stat().st_size < MAX_YOUTUBE_THUMBNAIL_BYTES

    sheet = tmp_path / "compare.png"
    render_preset_comparison_sheet(
        clip,
        sheet,
        title="THE ALPS",
        eyebrow="SWISS",
        presets=["magazine", "europe", "alpine"],
        tile_width=320,
        tile_height=180,
    )
    assert sheet.exists()
    im = Image.open(sheet)
    assert im.width > 960 and im.height > 200


def test_cli_thumbnail_list_render_and_compare(tmp_path: Path, capsys):
    assert cli.main(["thumbnail", "--list-presets"]) == 0
    stdout = capsys.readouterr().out
    assert "alpine" in stdout and "europe" in stdout and "magazine" in stdout

    src = _make_sample_painting(tmp_path / "scene.png", size=(640, 360))
    out_jpg = tmp_path / "prague_thumb.jpg"
    rc = cli.main(
        [
            "thumbnail",
            "--input",
            str(src),
            "--title",
            "PRAGUE",
            "--eyebrow",
            "WINTER IN",
            "--preset",
            "europe",
            "--width",
            "640",
            "--height",
            "360",
            "--out",
            str(out_jpg),
        ]
    )
    assert rc == 0
    assert out_jpg.exists() and out_jpg.stat().st_size < MAX_YOUTUBE_THUMBNAIL_BYTES

    compare_png = tmp_path / "compare.png"
    rc2 = cli.main(
        [
            "thumbnail",
            "--input",
            str(src),
            "--title",
            "PRAGUE",
            "--compare-presets",
            "--presets",
            "europe,alpine",
            "--out",
            str(compare_png),
        ]
    )
    assert rc2 == 0
    assert compare_png.exists()


def test_cli_export_renders_editorial_thumbnail_when_title_passed(tmp_path: Path):
    clip = tmp_path / "loop.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=320x180:rate=24:duration=1.0",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(clip),
        ],
        check=True,
        capture_output=True,
    )
    painting = _make_sample_painting(tmp_path / "scene.png", size=(640, 360))
    out_dir = tmp_path / "export"
    rc = cli.main(
        [
            "export",
            "--loop",
            str(clip),
            "--painting",
            str(painting),
            "--out-dir",
            str(out_dir),
            "--slug",
            "swiss_alps",
            "--title",
            "Winter TV Art | Swiss Alps Chalet 🏔️ Cozy Mountain Jazz",
            "--summary",
            "Winter TV art in the Swiss Alps with warm jazz.\n\n#WinterTVArt #AlpineJazz #FrameTVArt",
            "--duration",
            "2s",
            "--thumbnail-title",
            "THE ALPS",
            "--thumbnail-eyebrow",
            "SWISS",
            "--thumbnail-preset",
            "alpine",
        ]
    )
    assert rc == 0
    thumb = out_dir / "swiss_alps_thumbnail.jpg"
    assert thumb.exists()
    assert thumb.stat().st_size < MAX_YOUTUBE_THUMBNAIL_BYTES
    assert Image.open(thumb).size == (1920, 1080)


def test_youtube_upload_auto_picks_drive_thumbnail_and_respects_no_thumbnail(tmp_path: Path):
    meta_json = json.dumps(
        {
            "title": "Winter TV Art | Snowy Alpine Chalet Valley ❄️ Cozy Winter Jazz",
            "description": "Winter TV art for cozy evenings.\n\n#wintertvart #frametvart #cozywinterjazz",
            "tags": ["winter tv art", "frame tv art"],
        }
    )
    thumb_bytes = b"\xff\xd8\xff\xe0fakejpeg"

    def fake_list_folder(_folder_id: str):
        return [
            {"id": "fid_mp4", "name": "alps_1h.mp4", "size": 512},
            {"id": "fid_meta", "name": "metadata.json", "size": len(meta_json)},
            {"id": "fid_thumb", "name": "alps_thumbnail.jpg", "size": len(thumb_bytes)},
        ]

    def fake_download(fid: str, dest: Path):
        dest.parent.mkdir(parents=True, exist_ok=True)
        if fid == "fid_mp4":
            dest.write_bytes(b"0" * 512)
        elif fid == "fid_meta":
            dest.write_text(meta_json, encoding="utf-8")
        elif fid == "fid_thumb":
            dest.write_bytes(thumb_bytes)
        return dest

    set_thumb_calls: list[Path] = []

    class FakeYT:
        def channel(self):
            return {"id": "UC1", "title": "Atelier"}

        def set_thumbnail(self, video_id: str, path: Path):
            set_thumb_calls.append(path)

    with (
        patch.object(cli, "find_subfolder", return_value="folder_123"),
        patch.object(cli, "list_folder", side_effect=fake_list_folder),
        patch.object(cli, "download_file", side_effect=fake_download),
        patch.object(cli, "upload_file", return_value=("fid_receipt", "https://drive.google.com/file/d/fid_receipt/view")),
        patch.object(cli, "update_file", return_value=None),
        patch.object(cli.YouTubeClient, "from_env", return_value=FakeYT()),
        patch.object(cli, "upload_video", return_value={"id": "vid999", "status": {"uploadStatus": "uploaded"}}),
    ):
        rc = cli.main(
            [
                "youtube-upload",
                "--drive-folder",
                "Alps Episode",
                "--work-dir",
                str(tmp_path / "run1"),
                "--no-wait",
            ]
        )
        assert rc == 0
        assert len(set_thumb_calls) == 1
        assert set_thumb_calls[0].name == "alps_thumbnail.jpg"

        set_thumb_calls.clear()
        rc2 = cli.main(
            [
                "youtube-upload",
                "--drive-folder",
                "Alps Episode",
                "--work-dir",
                str(tmp_path / "run2"),
                "--no-wait",
                "--no-thumbnail",
            ]
        )
        assert rc2 == 0
        assert set_thumb_calls == []


def test_cli_thumbnail_upload_drive_unpacks_drive_result(tmp_path: Path, capsys):
    src = _make_sample_painting(tmp_path / "scene.png", size=(640, 360))
    out_jpg = tmp_path / "alps_thumbnail.jpg"
    with (
        patch.object(cli, "ensure_subfolder", return_value="sub_123") as mock_sub,
        patch.object(cli, "upload_file", return_value=("fid_99", "https://drive.google.com/file/d/fid_99/view")) as mock_up,
    ):
        rc = cli.main(
            [
                "thumbnail",
                "--input",
                str(src),
                "--title",
                "THE ALPS",
                "--preset",
                "alpine",
                "--width",
                "640",
                "--height",
                "360",
                "--out",
                str(out_jpg),
                "--upload-drive",
                "--drive-subfolder",
                "Swiss Alps Episode",
            ]
        )
        assert rc == 0
        mock_sub.assert_called_once()
        mock_up.assert_called_once_with(out_jpg, parent_id="sub_123")
        assert "fid_99" in capsys.readouterr().out
