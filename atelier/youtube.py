"""Unattended YouTube uploads via the YouTube Data API v3 (stdlib only, no browser).

Auth uses an OAuth refresh token for the channel owner, read from environment variables:

- ``YOUTUBE_CLIENT_ID``
- ``YOUTUBE_CLIENT_SECRET``
- ``YOUTUBE_REFRESH_TOKEN``

Uploads use the resumable protocol in fixed-size chunks, retry transient failures with
exponential backoff, and persist the session URL so an interrupted upload can resume
where it stopped (even after a restart). Videos default to **private**.
"""

from __future__ import annotations

import json
import os
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from atelier.seo import EpisodeSEO, assert_no_model_names, assert_no_tech_jargon

TOKEN_URI = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
THUMBNAIL_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
CATEGORY_MUSIC = "10"
PRIVACY_CHOICES = ("private", "unlisted", "public")

CHUNK_ALIGN = 256 * 1024
DEFAULT_CHUNK_BYTES = 64 * 1024 * 1024
MAX_RETRIES = 10
MAX_BACKOFF_SEC = 64.0
REQUEST_TIMEOUT_SEC = 600.0

MAX_TITLE_CHARS = 100
MAX_DESCRIPTION_BYTES = 5000
MAX_TAGS_CHARS = 500

ENV_CLIENT_ID = "YOUTUBE_CLIENT_ID"
ENV_CLIENT_SECRET = "YOUTUBE_CLIENT_SECRET"
ENV_REFRESH_TOKEN = "YOUTUBE_REFRESH_TOKEN"


class YouTubeError(RuntimeError):
    """A YouTube Data API call failed."""


class YouTubeAuthError(YouTubeError):
    """OAuth credentials are missing, expired, or revoked."""


class UploadSessionExpired(YouTubeError):
    """The resumable upload session no longer exists; a new upload must start."""


@dataclass
class HttpResponse:
    status: int
    headers: dict[str, str]
    body: bytes = b""

    def header(self, name: str) -> str | None:
        return self.headers.get(name.lower())

    def json(self) -> Any:
        if not self.body:
            return {}
        return json.loads(self.body.decode("utf-8"))

    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")


Transport = Callable[[str, str, dict[str, str], bytes | None], HttpResponse]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Surface 3xx (notably resumable-upload 308s) as responses instead of following them."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def urllib_transport(
    method: str, url: str, headers: dict[str, str], data: bytes | None
) -> HttpResponse:
    """Default HTTP transport. Network failures raise ``OSError``; HTTP errors are returned."""
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with _OPENER.open(req, timeout=REQUEST_TIMEOUT_SEC) as resp:
            return HttpResponse(
                resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
            )
    except urllib.error.HTTPError as exc:
        body = exc.read() if exc.fp is not None else b""
        hdrs = {k.lower(): v for k, v in (exc.headers or {}).items()}
        return HttpResponse(exc.code, hdrs, body)


def _error_reason(resp: HttpResponse) -> str:
    try:
        err = resp.json().get("error", {})
    except (ValueError, AttributeError):
        return ""
    if isinstance(err, dict):
        errors = err.get("errors") or []
        if errors and isinstance(errors[0], dict):
            return str(errors[0].get("reason", ""))
        return str(err.get("status", ""))
    return str(err)


def _describe_error(resp: HttpResponse, what: str) -> str:
    reason = _error_reason(resp)
    hint = ""
    if reason in {"quotaExceeded", "uploadLimitExceeded", "rateLimitExceeded"}:
        hint = " (daily YouTube quota or upload limit reached; try again after midnight Pacific)"
    snippet = resp.text()[:500]
    return f"{what} failed (HTTP {resp.status}{', ' + reason if reason else ''}){hint}: {snippet}"


@dataclass
class YouTubeClient:
    client_id: str
    client_secret: str
    refresh_token: str
    transport: Transport = urllib_transport
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic
    max_retries: int = MAX_RETRIES
    _access_token: str | None = field(default=None, repr=False)
    _token_expiry: float = field(default=0.0, repr=False)

    @classmethod
    def from_env(cls, **kwargs: Any) -> "YouTubeClient":
        missing = [
            name
            for name in (ENV_CLIENT_ID, ENV_CLIENT_SECRET, ENV_REFRESH_TOKEN)
            if not os.environ.get(name, "").strip()
        ]
        if missing:
            raise YouTubeAuthError(
                "Missing YouTube credentials: "
                + ", ".join(missing)
                + ". Save them as environment secrets (see atelier-finisher §5)."
            )
        return cls(
            client_id=os.environ[ENV_CLIENT_ID].strip(),
            client_secret=os.environ[ENV_CLIENT_SECRET].strip(),
            refresh_token=os.environ[ENV_REFRESH_TOKEN].strip(),
            **kwargs,
        )

    # ------------------------------------------------------------------ auth
    def refresh_access_token(self) -> str:
        form = urllib.parse.urlencode(
            {
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "refresh_token": self.refresh_token,
                "grant_type": "refresh_token",
            }
        ).encode("ascii")
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        resp = self._send_with_retry("POST", TOKEN_URI, headers, form, what="Token refresh")
        if resp.status != 200:
            reason = _error_reason(resp) or resp.text()[:200]
            raise YouTubeAuthError(
                f"Could not refresh the YouTube access token (HTTP {resp.status}: {reason}). "
                "The refresh token may be revoked or expired; if the OAuth app is still in "
                "'Testing' mode tokens expire after 7 days. Publish the app to production and "
                "create a new refresh token."
            )
        data = resp.json()
        token = data.get("access_token")
        if not token:
            raise YouTubeAuthError("Token refresh response had no access_token.")
        self._access_token = str(token)
        self._token_expiry = self.clock() + float(data.get("expires_in", 3600))
        return self._access_token

    def access_token(self) -> str:
        if not self._access_token or self.clock() >= self._token_expiry - 60:
            return self.refresh_access_token()
        return self._access_token

    def _auth_headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {"Authorization": f"Bearer {self.access_token()}"}
        if extra:
            headers.update(extra)
        return headers

    # ------------------------------------------------------------ transport
    def _backoff(self, attempt: int) -> None:
        delay = min(MAX_BACKOFF_SEC, 2.0**attempt) + random.uniform(0, 1)
        self.sleep(delay)

    def _send_with_retry(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        data: bytes | None,
        *,
        what: str,
    ) -> HttpResponse:
        """Send a request, retrying network errors, 429 and 5xx with exponential backoff."""
        attempt = 0
        while True:
            try:
                resp = self.transport(method, url, headers, data)
            except OSError as exc:
                if attempt >= self.max_retries:
                    raise YouTubeError(f"{what} failed after {attempt} retries: {exc}") from exc
            else:
                if resp.status < 500 and resp.status != 429:
                    return resp
                if attempt >= self.max_retries:
                    return resp
            self._backoff(attempt)
            attempt += 1

    def _api(
        self,
        method: str,
        url: str,
        *,
        body: Any = None,
        raw: bytes | None = None,
        content_type: str | None = None,
        what: str,
        ok: tuple[int, ...] = (200,),
    ) -> HttpResponse:
        data = raw
        extra: dict[str, str] = {}
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            extra["Content-Type"] = "application/json; charset=UTF-8"
        elif content_type:
            extra["Content-Type"] = content_type
        for auth_attempt in range(2):
            resp = self._send_with_retry(
                method, url, self._auth_headers(extra), data, what=what
            )
            if resp.status == 401 and auth_attempt == 0:
                self._access_token = None
                continue
            break
        if resp.status not in ok:
            raise YouTubeError(_describe_error(resp, what))
        return resp

    # ---------------------------------------------------------- endpoints
    def channel(self) -> dict[str, Any]:
        url = f"{API}/channels?part=snippet&mine=true"
        items = self._api("GET", url, what="Channel lookup").json().get("items") or []
        if not items:
            raise YouTubeError(
                "No YouTube channel found for these credentials. Sign in to the OAuth "
                "Playground with the account (or Brand Account) that owns the channel."
            )
        item = items[0]
        return {"id": item.get("id", ""), "title": item.get("snippet", {}).get("title", "")}

    def get_video(self, video_id: str) -> dict[str, Any] | None:
        qs = urllib.parse.urlencode({"part": "status,processingDetails,snippet", "id": video_id})
        items = self._api("GET", f"{API}/videos?{qs}", what="Video lookup").json().get("items")
        return items[0] if items else None

    def add_to_playlist(self, video_id: str, playlist_id: str) -> str:
        body = {
            "snippet": {
                "playlistId": playlist_id,
                "resourceId": {"kind": "youtube#video", "videoId": video_id},
            }
        }
        resp = self._api(
            "POST", f"{API}/playlistItems?part=snippet", body=body, what="Playlist add"
        )
        return str(resp.json().get("id", ""))

    def set_thumbnail(self, video_id: str, image_path: Path) -> None:
        suffix = image_path.suffix.lower()
        ctype = "image/png" if suffix == ".png" else "image/jpeg"
        qs = urllib.parse.urlencode({"videoId": video_id, "uploadType": "media"})
        self._api(
            "POST",
            f"{THUMBNAIL_URL}?{qs}",
            raw=image_path.read_bytes(),
            content_type=ctype,
            what="Thumbnail upload",
        )

    # ------------------------------------------------------ resumable upload
    def start_upload(self, body: dict[str, Any], size: int, content_type: str = "video/mp4") -> str:
        parts = ",".join(k for k in ("snippet", "status") if k in body)
        url = f"{UPLOAD_URL}?uploadType=resumable&part={parts}"
        data = json.dumps(body).encode("utf-8")
        for auth_attempt in range(2):
            headers = self._auth_headers(
                {
                    "Content-Type": "application/json; charset=UTF-8",
                    "X-Upload-Content-Length": str(size),
                    "X-Upload-Content-Type": content_type,
                }
            )
            resp = self._send_with_retry("POST", url, headers, data, what="Upload start")
            if resp.status == 401 and auth_attempt == 0:
                self._access_token = None
                continue
            break
        if resp.status != 200:
            raise YouTubeError(_describe_error(resp, "Upload start"))
        location = resp.header("location")
        if not location:
            raise YouTubeError("Upload start response had no session Location header.")
        return location

    @staticmethod
    def _next_offset(resp: HttpResponse) -> int:
        rng = resp.header("range")
        if not rng:
            return 0
        match = re.search(r"(\d+)-(\d+)", rng)
        return int(match.group(2)) + 1 if match else 0

    def query_upload(self, session_url: str, size: int) -> tuple[int, dict[str, Any] | None]:
        """Ask the server how many bytes it has. Returns ``(next_offset, video_or_None)``."""
        headers = self._auth_headers({"Content-Range": f"bytes */{size}", "Content-Length": "0"})
        resp = self.transport("PUT", session_url, headers, b"")
        if resp.status in (200, 201):
            return size, resp.json()
        if resp.status == 308:
            return self._next_offset(resp), None
        if resp.status in (404, 410):
            raise UploadSessionExpired("Resumable upload session expired.")
        if resp.status == 401:
            self._access_token = None
        raise YouTubeError(_describe_error(resp, "Upload status query"))

    def upload_file(
        self,
        session_url: str,
        path: Path,
        *,
        start_offset: int = 0,
        chunk_size: int = DEFAULT_CHUNK_BYTES,
        progress: Callable[[int, int], None] | None = None,
    ) -> dict[str, Any]:
        """Upload ``path`` to an open resumable session; returns the created video resource."""
        if chunk_size <= 0 or chunk_size % CHUNK_ALIGN:
            raise ValueError(f"chunk_size must be a positive multiple of {CHUNK_ALIGN} bytes")
        size = path.stat().st_size
        offset = start_offset
        failures = 0
        with path.open("rb") as fh:
            while True:
                resp: HttpResponse | None = None
                if offset < size:
                    fh.seek(offset)
                    data = fh.read(min(chunk_size, size - offset))
                    end = offset + len(data) - 1
                    headers = self._auth_headers(
                        {
                            "Content-Length": str(len(data)),
                            "Content-Range": f"bytes {offset}-{end}/{size}",
                        }
                    )
                    try:
                        resp = self.transport("PUT", session_url, headers, data)
                    except OSError:
                        resp = None
                    if resp is not None:
                        if resp.status in (200, 201):
                            if progress:
                                progress(size, size)
                            return resp.json()
                        if resp.status == 308:
                            offset = self._next_offset(resp)
                            failures = 0
                            if progress:
                                progress(offset, size)
                            continue
                        if resp.status in (404, 410):
                            raise UploadSessionExpired("Resumable upload session expired.")
                        if resp.status == 401:
                            self._access_token = None
                        elif resp.status < 500 and resp.status != 429:
                            raise YouTubeError(_describe_error(resp, "Video upload"))
                # Transient failure (network, 401, 429, 5xx) or nothing left to send:
                # back off, then ask the server where to resume.
                failures += 1
                if failures > self.max_retries:
                    detail = _describe_error(resp, "Video upload") if resp else "network errors"
                    raise YouTubeError(f"Giving up after {self.max_retries} retries: {detail}")
                self._backoff(failures - 1)
                try:
                    offset, video = self.query_upload(session_url, size)
                except UploadSessionExpired:
                    raise
                except (OSError, YouTubeError):
                    continue
                if video is not None:
                    if progress:
                        progress(size, size)
                    return video
                if progress:
                    progress(offset, size)

    # ------------------------------------------------------ processing wait
    def wait_for_processing(
        self,
        video_id: str,
        *,
        poll_sec: float = 60.0,
        timeout_sec: float = 240 * 60.0,
        on_update: Callable[[dict[str, str]], None] | None = None,
    ) -> dict[str, str]:
        """Poll until YouTube finishes processing. ``state`` is processed, failed, or timeout."""
        deadline = self.clock() + timeout_sec
        last: dict[str, str] = {}
        while True:
            item = self.get_video(video_id)
            if item is None:
                return {"state": "failed", "upload_status": "missing", "processing_status": ""}
            status = item.get("status", {})
            details = item.get("processingDetails", {})
            info = {
                "upload_status": str(status.get("uploadStatus", "")),
                "processing_status": str(details.get("processingStatus", "")),
                "privacy": str(status.get("privacyStatus", "")),
            }
            if status.get("failureReason"):
                info["failure_reason"] = str(status["failureReason"])
            if status.get("rejectionReason"):
                info["rejection_reason"] = str(status["rejectionReason"])
            if on_update and info != last:
                on_update(info)
            last = info
            if info["upload_status"] in {"failed", "rejected", "deleted"} or info[
                "processing_status"
            ] in {"failed", "terminated"}:
                return {"state": "failed", **info}
            if info["processing_status"] == "succeeded" or info["upload_status"] == "processed":
                return {"state": "processed", **info}
            if self.clock() >= deadline:
                return {"state": "timeout", **info}
            self.sleep(poll_sec)


# ----------------------------------------------------------------- helpers
def _tags_length(tags: list[str]) -> int:
    """YouTube counts multi-word tags with surrounding quotes, plus separating commas."""
    if not tags:
        return 0
    return sum(len(t) + (2 if " " in t else 0) for t in tags) + len(tags) - 1


def parse_publish_at(value: str, now: datetime | None = None) -> str:
    """Validate a future, timezone-aware ISO 8601 time; return it as UTC ``...Z``."""
    try:
        when = datetime.fromisoformat(value.strip())
    except ValueError as exc:
        raise ValueError(f"--publish-at must be ISO 8601, e.g. 2027-01-05T18:00:00-08:00 ({exc})")
    if when.tzinfo is None:
        raise ValueError("--publish-at must include a timezone offset (e.g. -08:00 or Z).")
    now = now or datetime.now(timezone.utc)
    if when <= now:
        raise ValueError("--publish-at must be in the future.")
    return when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_video_body(
    seo: EpisodeSEO,
    *,
    privacy: str = "private",
    publish_at: str | None = None,
    category_id: str = CATEGORY_MUSIC,
    language: str = "en",
    now: datetime | None = None,
) -> dict[str, Any]:
    """Build the ``videos.insert`` body, refusing copy that breaks channel or API rules."""
    if privacy not in PRIVACY_CHOICES:
        raise ValueError(f"privacy must be one of {PRIVACY_CHOICES}, got {privacy!r}")
    title = seo.title.strip()
    description = seo.description.strip()
    tags = [t.strip() for t in seo.tags if t.strip()]

    for text in (title, description, " ".join(tags)):
        assert_no_model_names(text)
        assert_no_tech_jargon(text)
    if not title:
        raise ValueError("Title is empty.")
    if len(title) > MAX_TITLE_CHARS:
        raise ValueError(f"Title is {len(title)} characters; YouTube allows {MAX_TITLE_CHARS}.")
    desc_bytes = len(description.encode("utf-8"))
    if desc_bytes > MAX_DESCRIPTION_BYTES:
        raise ValueError(
            f"Description is {desc_bytes} bytes; YouTube allows {MAX_DESCRIPTION_BYTES}."
        )
    for label, text in (("Title", title), ("Description", description), ("Tags", "".join(tags))):
        if "<" in text or ">" in text:
            raise ValueError(f"{label} must not contain '<' or '>' (YouTube rejects them).")
    if _tags_length(tags) > MAX_TAGS_CHARS:
        raise ValueError(f"Tags total {_tags_length(tags)} characters; YouTube allows {MAX_TAGS_CHARS}.")

    status: dict[str, Any] = {
        "privacyStatus": privacy,
        "selfDeclaredMadeForKids": False,
        "embeddable": True,
    }
    if publish_at:
        if privacy != "private":
            raise ValueError("--publish-at only works with --privacy private.")
        status["publishAt"] = parse_publish_at(publish_at, now=now)

    snippet: dict[str, Any] = {
        "title": title,
        "description": description,
        "categoryId": str(category_id),
        "defaultLanguage": language,
        "defaultAudioLanguage": language,
    }
    if tags:
        snippet["tags"] = tags
    return {"snippet": snippet, "status": status}


def upload_video(
    client: YouTubeClient,
    path: Path,
    body: dict[str, Any],
    *,
    session_file: Path,
    chunk_size: int = DEFAULT_CHUNK_BYTES,
    progress: Callable[[int, int], None] | None = None,
    log: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Upload a video, resuming a saved session in ``session_file`` when one matches."""
    size = path.stat().st_size
    session_url: str | None = None
    offset = 0
    if session_file.exists():
        try:
            saved = json.loads(session_file.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            saved = {}
        if saved.get("size") == size and saved.get("file") == path.name and saved.get("session_url"):
            try:
                offset, video = client.query_upload(saved["session_url"], size)
            except UploadSessionExpired:
                log("Saved upload session expired; starting a fresh upload.")
            except (OSError, YouTubeError) as exc:
                log(f"Could not resume saved upload session ({exc}); starting a fresh upload.")
            else:
                if video is not None:
                    session_file.unlink(missing_ok=True)
                    return video
                session_url = saved["session_url"]
                log(f"Resuming saved upload at {offset / size:.1%}.")

    if session_url is None:
        session_url = client.start_upload(body, size)
        offset = 0
        session_file.parent.mkdir(parents=True, exist_ok=True)
        session_file.write_text(
            json.dumps(
                {
                    "session_url": session_url,
                    "size": size,
                    "file": path.name,
                    "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    video = client.upload_file(
        session_url, path, start_offset=offset, chunk_size=chunk_size, progress=progress
    )
    session_file.unlink(missing_ok=True)
    return video
