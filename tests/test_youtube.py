"""Tests for the unattended YouTube upload client and CLI (no network)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

import atelier.cli as cli
from atelier.seo import EpisodeSEO
from atelier.youtube import (
    CHUNK_ALIGN,
    HttpResponse,
    UploadSessionExpired,
    YouTubeAuthError,
    YouTubeClient,
    YouTubeError,
    build_video_body,
    upload_video,
)

SESSION = "https://upload.example/session/abc"
NOW = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)


def _json(status: int, payload: dict, headers: dict | None = None) -> HttpResponse:
    return HttpResponse(status, {k.lower(): v for k, v in (headers or {}).items()}, json.dumps(payload).encode())


TOKEN_OK = _json(200, {"access_token": "tok", "expires_in": 3600})


class FakeTransport:
    """Routes requests by (method, url-prefix) to scripted responses, recording every call."""

    def __init__(self, handler):
        self.handler = handler
        self.calls: list[tuple[str, str, dict, bytes | None]] = []

    def __call__(self, method, url, headers, data):
        self.calls.append((method, url, dict(headers), data))
        if url.startswith("https://oauth2.googleapis.com/token"):
            return TOKEN_OK
        return self.handler(method, url, headers, data)


def _client(transport, **kw) -> YouTubeClient:
    clock = {"t": 0.0}

    def sleep(sec):
        clock["t"] += sec

    return YouTubeClient(
        "cid", "secret", "refresh", transport=transport, sleep=sleep, clock=lambda: clock["t"], **kw
    )


def _seo(**overrides) -> EpisodeSEO:
    data = {
        "title": "Winter TV Art | Snowy Alpine Chalet Valley ❄️ Cozy Winter Jazz",
        "description": "Winter TV art for cozy evenings.\n\n#wintertvart #frametvart #cozywinterjazz",
        "tags": ["winter tv art", "frame tv art"],
    }
    data.update(overrides)
    return EpisodeSEO(**data)


# ------------------------------------------------------------------ body
def test_build_video_body_defaults_private_music_not_for_kids():
    body = build_video_body(_seo())
    assert body["status"] == {
        "privacyStatus": "private",
        "selfDeclaredMadeForKids": False,
        "embeddable": True,
    }
    assert body["snippet"]["categoryId"] == "10"
    assert body["snippet"]["tags"] == ["winter tv art", "frame tv art"]
    assert body["snippet"]["defaultAudioLanguage"] == "en"


def test_build_video_body_publish_at_requires_private_and_future():
    body = build_video_body(_seo(), publish_at="2027-01-05T18:00:00-08:00", now=NOW)
    assert body["status"]["publishAt"] == "2027-01-06T02:00:00Z"
    with pytest.raises(ValueError, match="only works with --privacy private"):
        build_video_body(_seo(), privacy="public", publish_at="2027-01-05T18:00:00Z", now=NOW)
    with pytest.raises(ValueError, match="future"):
        build_video_body(_seo(), publish_at="2026-12-31T18:00:00Z", now=NOW)
    with pytest.raises(ValueError, match="timezone"):
        build_video_body(_seo(), publish_at="2027-01-05T18:00:00", now=NOW)


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"title": "Veo winter painting"}, "model names"),
        ({"description": "Mastered to -14 LUFS"}, "technical jargon"),
        ({"title": "x" * 101}, "100"),
        ({"description": "é" * 2600}, "5000"),
        ({"title": "Winter <art>"}, "'<'"),
        ({"tags": ["winter tv art ambience"] * 25}, "Tags total"),
    ],
)
def test_build_video_body_blocks_bad_copy(overrides, message):
    with pytest.raises(ValueError, match=message):
        build_video_body(_seo(**overrides))


def test_build_video_body_rejects_unknown_privacy():
    with pytest.raises(ValueError):
        build_video_body(_seo(), privacy="friends")


# ------------------------------------------------------------------ auth
def test_from_env_reports_missing_credentials(monkeypatch):
    for name in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(YouTubeAuthError, match="YOUTUBE_REFRESH_TOKEN"):
        YouTubeClient.from_env()


def test_invalid_refresh_token_raises_auth_error():
    def transport(method, url, headers, data):
        return _json(400, {"error": "invalid_grant"})

    with pytest.raises(YouTubeAuthError, match="invalid_grant"):
        _client(transport).channel()


def test_api_refreshes_token_on_401_and_caches_it():
    state = {"n": 0}

    def handler(method, url, headers, data):
        state["n"] += 1
        if state["n"] == 1:
            return _json(401, {"error": {"errors": [{"reason": "authError"}]}})
        return _json(200, {"items": [{"id": "UC1", "snippet": {"title": "Atelier"}}]})

    fake = FakeTransport(handler)
    client = _client(fake)
    assert client.channel() == {"id": "UC1", "title": "Atelier"}
    client.channel()
    token_calls = [c for c in fake.calls if "oauth2" in c[1]]
    assert len(token_calls) == 2  # initial + forced refresh after 401; then cached


def test_quota_error_is_explained():
    def handler(method, url, headers, data):
        return _json(403, {"error": {"errors": [{"reason": "quotaExceeded"}]}})

    with pytest.raises(YouTubeError, match="daily YouTube quota"):
        _client(FakeTransport(handler)).channel()


# ---------------------------------------------------------------- upload
def _video_file(tmp_path: Path, size: int) -> Path:
    path = tmp_path / "episode.mp4"
    path.write_bytes(bytes(i % 251 for i in range(size)))
    return path


def _range_server(size: int, fail_plan: dict[int, str] | None = None):
    """Simulated resumable endpoint. ``fail_plan`` maps PUT call index -> 'drop'|'500'."""
    received = bytearray()
    state = {"put": 0}
    fail_plan = fail_plan or {}

    def handler(method, url, headers, data):
        if method == "POST":
            return HttpResponse(200, {"location": SESSION})
        assert url == SESSION and method == "PUT"
        idx = state["put"]
        state["put"] += 1
        crange = headers["Content-Range"]
        if crange.startswith("bytes */"):
            if len(received) >= size:
                return _json(200, {"id": "vid123", "status": {"uploadStatus": "uploaded"}})
            hdrs = {"range": f"bytes=0-{len(received) - 1}"} if received else {}
            return HttpResponse(308, hdrs)
        action = fail_plan.get(idx)
        if action == "drop":
            raise ConnectionResetError("connection dropped")
        if action == "500":
            return _json(503, {"error": "backendError"})
        start = int(crange.split(" ")[1].split("-")[0])
        assert start == len(received), "client must resume exactly at the server offset"
        received.extend(data)
        if len(received) >= size:
            return _json(200, {"id": "vid123", "status": {"uploadStatus": "uploaded"}})
        return HttpResponse(308, {"range": f"bytes=0-{len(received) - 1}"})

    return handler, received


def test_chunked_upload_follows_308_offsets(tmp_path):
    size = CHUNK_ALIGN * 3 + 123
    path = _video_file(tmp_path, size)
    handler, received = _range_server(size)
    client = _client(FakeTransport(handler))
    progress: list[int] = []
    video = upload_video(
        client,
        path,
        build_video_body(_seo()),
        session_file=tmp_path / "upload_session.json",
        chunk_size=CHUNK_ALIGN,
        progress=lambda done, total: progress.append(done),
    )
    assert video["id"] == "vid123"
    assert bytes(received) == path.read_bytes()
    assert progress[-1] == size
    assert not (tmp_path / "upload_session.json").exists()


def test_upload_recovers_from_dropped_connection_and_5xx(tmp_path):
    size = CHUNK_ALIGN * 4
    path = _video_file(tmp_path, size)
    # PUT #1 drops, then a status query (#2), then chunk (#3) ok, #4 is a 503, then query (#5) ...
    handler, received = _range_server(size, fail_plan={1: "drop", 4: "500"})
    client = _client(FakeTransport(handler))
    video = client.upload_file(SESSION, path, chunk_size=CHUNK_ALIGN)
    assert video["id"] == "vid123"
    assert bytes(received) == path.read_bytes()


def test_upload_gives_up_after_max_retries(tmp_path):
    path = _video_file(tmp_path, CHUNK_ALIGN)

    def handler(method, url, headers, data):
        raise ConnectionResetError("down")

    client = _client(FakeTransport(handler), max_retries=3)
    with pytest.raises(YouTubeError, match="Giving up after 3 retries"):
        client.upload_file(SESSION, path, chunk_size=CHUNK_ALIGN)


def test_upload_session_expired_raises(tmp_path):
    path = _video_file(tmp_path, CHUNK_ALIGN)

    def handler(method, url, headers, data):
        return _json(404, {"error": "notFound"})

    with pytest.raises(UploadSessionExpired):
        _client(FakeTransport(handler)).upload_file(SESSION, path, chunk_size=CHUNK_ALIGN)


def test_upload_video_resumes_saved_session_after_restart(tmp_path):
    size = CHUNK_ALIGN * 3
    path = _video_file(tmp_path, size)
    handler, received = _range_server(size)
    received.extend(path.read_bytes()[: CHUNK_ALIGN * 2])  # server already has 2 chunks
    session_file = tmp_path / "upload_session.json"
    session_file.write_text(json.dumps({"session_url": SESSION, "size": size, "file": path.name}))
    fake = FakeTransport(handler)
    video = upload_video(
        _client(fake), path, build_video_body(_seo()), session_file=session_file,
        chunk_size=CHUNK_ALIGN, log=lambda msg: None,
    )
    assert video["id"] == "vid123"
    assert not any(c[0] == "POST" and "upload" in c[1] for c in fake.calls), "must not start a new upload"
    data_puts = [c for c in fake.calls if c[0] == "PUT" and not c[2]["Content-Range"].startswith("bytes */")]
    assert len(data_puts) == 1
    assert bytes(received) == path.read_bytes()


def test_chunk_size_must_be_aligned(tmp_path):
    path = _video_file(tmp_path, 10)
    with pytest.raises(ValueError):
        _client(FakeTransport(lambda *a: None)).upload_file(SESSION, path, chunk_size=1000)


# ------------------------------------------------------------ processing
def _video_item(upload: str, processing: str) -> dict:
    return {
        "id": "vid123",
        "status": {"uploadStatus": upload, "privacyStatus": "private"},
        "processingDetails": {"processingStatus": processing},
    }


def test_wait_for_processing_succeeds():
    seq = iter([_video_item("uploaded", "processing"), _video_item("processed", "succeeded")])

    def handler(method, url, headers, data):
        return _json(200, {"items": [next(seq)]})

    result = _client(FakeTransport(handler)).wait_for_processing("vid123", poll_sec=1)
    assert result["state"] == "processed"


def test_wait_for_processing_times_out():
    def handler(method, url, headers, data):
        return _json(200, {"items": [_video_item("uploaded", "processing")]})

    result = _client(FakeTransport(handler)).wait_for_processing(
        "vid123", poll_sec=60, timeout_sec=300
    )
    assert result["state"] == "timeout"


def test_wait_for_processing_reports_rejection():
    item = _video_item("rejected", "terminated")
    item["status"]["rejectionReason"] = "duplicate"

    def handler(method, url, headers, data):
        return _json(200, {"items": [item]})

    result = _client(FakeTransport(handler)).wait_for_processing("vid123")
    assert result["state"] == "failed"
    assert result["rejection_reason"] == "duplicate"


# ------------------------------------------------------------------- CLI
def _write_meta(path: Path, **overrides) -> Path:
    path.write_text(json.dumps(_seo(**overrides).model_dump()), encoding="utf-8")
    return path


def test_cli_duplicate_guard_skips_when_receipt_exists(tmp_path, capsys):
    work = tmp_path / "work"
    work.mkdir()
    (work / "youtube.json").write_text(json.dumps({"url": "https://youtu.be/old", "title": "T"}))
    video = _video_file(tmp_path, 10)
    meta = _write_meta(tmp_path / "metadata.json")
    with patch.object(cli.YouTubeClient, "from_env") as from_env:
        code = cli.main(
            ["youtube-upload", "--video", str(video), "--metadata", str(meta), "--work-dir", str(work)]
        )
    assert code == 0
    from_env.assert_not_called()
    assert "Already uploaded" in capsys.readouterr().out


def test_cli_blocks_bad_copy_before_any_network(tmp_path):
    video = _video_file(tmp_path, 10)
    meta = _write_meta(tmp_path / "metadata.json", title="Made with Sora")
    with patch.object(cli.YouTubeClient, "from_env") as from_env:
        with pytest.raises(ValueError, match="model names"):
            cli.main(
                ["youtube-upload", "--video", str(video), "--metadata", str(meta),
                 "--work-dir", str(tmp_path / "w")]
            )
    from_env.assert_not_called()


def test_cli_drive_upload_writes_receipt_and_syncs_to_drive(tmp_path, capsys):
    size = CHUNK_ALIGN * 2
    src_video = _video_file(tmp_path, size)
    src_meta = _write_meta(tmp_path / "src_metadata.json")
    work = tmp_path / "work"
    files = [
        {"id": "m1", "name": "metadata.json", "size": "100"},
        {"id": "p1", "name": "preview.mp4", "size": "10"},
        {"id": "v1", "name": "final.mp4", "size": str(size)},
    ]

    def fake_download(file_id, out_path):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        src = {"v1": src_video, "m1": src_meta}[file_id]
        out_path.write_bytes(src.read_bytes())
        return out_path

    handler, received = _range_server(size)

    def routed(method, url, headers, data):
        if "/channels" in url:
            return _json(200, {"items": [{"id": "UC1", "snippet": {"title": "Atelier"}}]})
        if "/videos?" in url and method == "GET":
            return _json(200, {"items": [_video_item("processed", "succeeded")]})
        return handler(method, url, headers, data)

    uploads: list[tuple[Path, str]] = []
    updates: list[str] = []

    def fake_upload(path, parent_id):
        uploads.append((path, parent_id))
        return "r1", "https://drive/r1"

    def fake_update(file_id, path):
        updates.append(json.loads(path.read_text())["processing_state"])
        return file_id

    with patch.object(cli, "find_subfolder", return_value="F1"), patch.object(
        cli, "list_folder", return_value=files
    ), patch.object(cli, "download_file", side_effect=fake_download), patch.object(
        cli, "upload_file", side_effect=fake_upload
    ), patch.object(cli, "update_file", side_effect=fake_update), patch.object(
        cli.YouTubeClient, "from_env", return_value=_client(FakeTransport(routed))
    ):
        code = cli.main(
            ["youtube-upload", "--drive-folder", "Ep 7", "--work-dir", str(work),
             "--chunk-mb", "1", "--poll-sec", "0"]
        )

    assert code == 0
    assert bytes(received) == src_video.read_bytes()
    assert [p for _, p in uploads] == ["F1"]  # receipt uploaded right after the video
    assert updates == ["processed"]  # then updated in place after processing
    receipt = json.loads((work / "youtube.json").read_text())
    assert receipt["video_id"] == "vid123"
    assert receipt["privacy"] == "private"
    assert receipt["source_video"] == "final.mp4"
    assert "https://youtu.be/vid123" in capsys.readouterr().out
