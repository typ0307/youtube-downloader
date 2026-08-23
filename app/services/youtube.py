from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

import yt_dlp
from yt_dlp.cookies import CookieLoadError
from yt_dlp.utils import DownloadError, ExtractorError, UnsupportedError

from app.errors import (
    EXTRACT_FAILED,
    INVALID_COOKIE_FILE,
    LOGIN_REQUIRED,
    MEDIA_NOT_FOUND,
    RATE_LIMITED,
    UNSUPPORTED_URL,
    AppError,
)
from app.utils.urls import canonical_url, extract_video_id

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
_LOGIN_HINTS = (
    "sign in",
    "log in",
    "login",
    "cookie",
    "bot",
    "auth",
    "private",
    "age",
    "restricted",
    "members",
    "premium",
)
_NOT_FOUND_HINTS = (
    "unavailable",
    "not available",
    "no longer",
    "removed",
    "does not exist",
    "not a video",
    "premiere",
)
_RATE_HINTS = ("rate limit", "rate-limit", "too many", "429", "throttl")

_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
_MAX_THUMBNAILS = 8
_MIN_THUMB_WIDTH = 320


class _ErrorLogger:
    def __init__(self) -> None:
        self.errors: list[str] = []

    def debug(self, _msg: str) -> None:
        pass

    def warning(self, _msg: str) -> None:
        pass

    def error(self, msg: str) -> None:
        self.errors.append(msg)


class YouTubeService:
    def fetch_info(self, url: str, cookiefile: str | None = None) -> dict:
        video_id = extract_video_id(url)
        if video_id is None:
            raise AppError(
                UNSUPPORTED_URL,
                "Unsupported URL. Only YouTube video and Shorts links are supported.",
                400,
            )

        logger = _ErrorLogger()
        try:
            with yt_dlp.YoutubeDL(self._base_opts(cookiefile, logger)) as ydl:
                info = ydl.extract_info(canonical_url(video_id), download=False)
        except CookieLoadError as exc:
            raise AppError(INVALID_COOKIE_FILE, "Failed to load cookies.txt.", 400) from exc
        except UnsupportedError as exc:
            raise AppError(EXTRACT_FAILED, self._clean(str(exc)), 400) from exc
        except (DownloadError, ExtractorError) as exc:
            raise self._map_error(exc) from exc

        if not info:
            message = self._first_error(logger.errors) or "Failed to fetch video info."
            raise AppError(EXTRACT_FAILED, message, 502)

        return self._summarize(info)

    def download_video(
        self,
        url: str,
        height: int,
        cookiefile: str | None,
        tmpdir: str,
        progress_cb=None,
    ) -> tuple[str, Path]:
        return self._download(url, cookiefile, tmpdir, progress_cb, {
            "format": f"bestvideo[height<={height}]+bestaudio/best[height<={height}]",
            "merge_output_format": "mp4",
            "outtmpl": str(Path(tmpdir) / f"%(title).80s [{height}p].%(ext)s"),
        })

    def download_audio(
        self,
        url: str,
        cookiefile: str | None,
        tmpdir: str,
        progress_cb=None,
    ) -> tuple[str, Path]:
        return self._download(url, cookiefile, tmpdir, progress_cb, {
            "format": "bestaudio[ext=m4a]/bestaudio",
            "outtmpl": str(Path(tmpdir) / "%(title).80s.%(ext)s"),
        })

    def _download(
        self,
        url: str,
        cookiefile: str | None,
        tmpdir: str,
        progress_cb,
        extra_opts: dict,
    ) -> tuple[str, Path]:
        video_id = extract_video_id(url)
        if video_id is None:
            raise AppError(
                UNSUPPORTED_URL,
                "Unsupported URL. Only YouTube video and Shorts links are supported.",
                400,
            )

        logger = _ErrorLogger()
        opts = self._base_opts(cookiefile, logger)
        opts.update(extra_opts)
        if progress_cb is not None:
            opts["progress_hooks"] = [progress_cb]

        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.extract_info(canonical_url(video_id), download=True)
        except CookieLoadError as exc:
            raise AppError(INVALID_COOKIE_FILE, "Failed to load cookies.txt.", 400) from exc
        except (DownloadError, ExtractorError) as exc:
            raise self._map_error(exc) from exc

        outdir = Path(tmpdir)
        files = [
            p for p in outdir.iterdir()
            if p.is_file() and p.suffix.lower() not in (".part", ".ytdl")
        ]
        if not files:
            message = self._first_error(logger.errors) or "Download produced no file."
            raise AppError(EXTRACT_FAILED, message, 502)
        path = max(files, key=lambda p: p.stat().st_size)
        return path.name, path

    def _base_opts(self, cookiefile: str | None, logger: _ErrorLogger) -> dict:
        opts = {
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "noplaylist": True,
            "logger": logger,
        }
        if cookiefile:
            opts["cookiefile"] = cookiefile
        return opts

    def _summarize(self, info: dict) -> dict:
        return {
            "id": info.get("id") or "",
            "url": info.get("webpage_url") or canonical_url(info.get("id") or ""),
            "title": (info.get("title") or "").strip()[:200],
            "channel": (info.get("uploader") or info.get("channel") or "").strip()[:100],
            "duration": info.get("duration"),
            "view_count": info.get("view_count"),
            "upload_date": info.get("upload_date"),
            "is_live": bool(info.get("is_live")),
            "thumbnails": self._thumbnails(info),
            "quality_options": self._quality_options(info),
        }

    def _thumbnails(self, info: dict) -> list[dict]:
        ordered = sorted(
            info.get("thumbnails") or [],
            key=lambda t: (
                t.get("preference") or 0,
                (t.get("width") or 0) * (t.get("height") or 0),
            ),
            reverse=True,
        )
        seen: dict[tuple[int, int], dict] = {}
        for thumb in ordered:
            url = thumb.get("url")
            width = thumb.get("width")
            height = thumb.get("height")
            if not url or not width or not height:
                continue
            if any(key in thumb for key in ("rows", "columns", "fragments")):
                continue
            thumb_id = str(thumb.get("id") or "")
            if thumb_id.startswith("sb"):
                continue
            if ".webp" in url.lower() or width < _MIN_THUMB_WIDTH:
                continue
            key = (width, height)
            if key in seen:
                continue
            data, ext = self._fetch_bytes(url)
            if not data:
                continue
            seen[key] = {
                "url": url,
                "width": width,
                "height": height,
                "ext": ext,
                "data": data,
            }
        return sorted(
            seen.values(),
            key=lambda t: t["width"] * t["height"],
            reverse=True,
        )[:_MAX_THUMBNAILS]

    def _fetch_bytes(self, url: str) -> tuple[bytes | None, str]:
        try:
            req = Request(url, headers={"User-Agent": _USER_AGENT})
            with urlopen(req, timeout=15) as resp:
                data = resp.read()
        except Exception:
            return None, ""
        if not data:
            return None, ""
        ext = urlparse(url).path.rsplit(".", 1)[-1].lower()
        if not 1 <= len(ext) <= 5 or not ext.isalpha():
            ext = "jpg"
        return data, ext

    def _quality_options(self, info: dict) -> list[dict]:
        best_audio: dict | None = None
        by_height: dict[int, dict] = {}

        for fmt in info.get("formats") or []:
            if not fmt.get("format_id") or fmt.get("ext") == "3gp":
                continue
            height = fmt.get("height")
            has_video = fmt.get("vcodec") not in (None, "none")
            has_audio = fmt.get("acodec") not in (None, "none")

            if has_video and height:
                score = self._video_score(fmt)
                current = by_height.get(height)
                if current is None or score > current["_score"]:
                    by_height[height] = {
                        "height": height,
                        "fps": fmt.get("fps"),
                        "progressive": has_audio,
                        "size": fmt.get("filesize") or fmt.get("filesize_approx"),
                        "_score": score,
                    }
            elif has_audio and not has_video:
                score = self._audio_score(fmt)
                if best_audio is None or score > best_audio["_score"]:
                    best_audio = {
                        "ext": fmt.get("ext") or "m4a",
                        "size": fmt.get("filesize") or fmt.get("filesize_approx"),
                        "_score": score,
                    }

        audio_size = (best_audio or {}).get("size")
        options: list[dict] = []
        for height in sorted(by_height, reverse=True):
            entry = by_height[height]
            size = entry["size"]
            if not entry["progressive"] and size and audio_size:
                size += audio_size
            options.append({
                "kind": "video",
                "height": height,
                "fps": entry["fps"],
                "ext": "mp4",
                "size": size,
            })

        if best_audio:
            options.append({
                "kind": "audio",
                "ext": best_audio["ext"],
                "size": best_audio["size"],
            })
        return options

    def _video_score(self, fmt: dict) -> tuple:
        return (
            1 if fmt.get("ext") == "mp4" else 0,
            fmt.get("fps") or 0,
            fmt.get("tbr") or 0,
        )

    def _audio_score(self, fmt: dict) -> tuple:
        return (
            1 if fmt.get("ext") == "m4a" else 0,
            fmt.get("abr") or fmt.get("tbr") or 0,
        )

    def _map_error(self, exc: Exception) -> AppError:
        return self._map_message(self._clean(str(exc)))

    def _map_message(self, message: str) -> AppError:
        msg = message.lower()
        if any(hint in msg for hint in _LOGIN_HINTS):
            return AppError(
                LOGIN_REQUIRED,
                "Login required. Please attach a valid cookies.txt.",
                401,
            )
        if any(hint in msg for hint in _RATE_HINTS):
            return AppError(
                RATE_LIMITED,
                "Rate limited by YouTube. Please try again later.",
                429,
            )
        if any(hint in msg for hint in _NOT_FOUND_HINTS):
            return AppError(
                MEDIA_NOT_FOUND,
                "Video not found. It may have been removed or made inaccessible.",
                404,
            )
        return AppError(EXTRACT_FAILED, message[:500] or "Extraction failed.", 502)

    def _first_error(self, errors: list[str]) -> str | None:
        for error in errors:
            cleaned = self._clean(error)
            if cleaned:
                return cleaned
        return None

    def _clean(self, value: str) -> str:
        return _ANSI_RE.sub("", value).replace("ERROR:", "").strip()
