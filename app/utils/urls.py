from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
}

_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_PATH_ID_PREFIXES = ("/shorts/", "/live/", "/embed/", "/v/")


def _parse(url: str):
    try:
        return urlparse(url.strip())
    except ValueError:
        return None


def extract_video_id(url: str) -> str | None:
    parsed = _parse(url)
    if parsed is None or parsed.scheme not in ("http", "https"):
        return None
    host = (parsed.hostname or "").lower()
    if host not in YOUTUBE_HOSTS:
        return None

    video_id: str | None = None
    if host.endswith("youtu.be"):
        video_id = parsed.path.lstrip("/").split("/")[0]
    else:
        for prefix in _PATH_ID_PREFIXES:
            if parsed.path.startswith(prefix):
                video_id = parsed.path[len(prefix):].split("/")[0]
                break
        if video_id is None and parsed.path in ("", "/", "/watch"):
            video_id = (parse_qs(parsed.query).get("v") or [None])[0]

    if not video_id or not _VIDEO_ID_RE.match(video_id):
        return None
    return video_id


def canonical_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


def is_shorts_url(url: str) -> bool:
    parsed = _parse(url)
    if parsed is None:
        return False
    host = (parsed.hostname or "").lower()
    if host.endswith("youtu.be"):
        return False
    return host in YOUTUBE_HOSTS and parsed.path.startswith("/shorts/")
