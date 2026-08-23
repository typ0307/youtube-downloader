import mimetypes
import re
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st

from app.errors import AppError
from app.services.cookies import CookieFile
from app.services.youtube import YouTubeService
from app.utils.urls import is_shorts_url

LOCALES = {
    "ko": "한국어",
    "en": "English",
    "ja": "日本語",
    "zh": "中文",
}

MESSAGES = {
    "ko": {
        "title": "YouTube Downloader",
        "caption": "유튜브 영상과 쇼츠를 화질별로 다운로드하고, 썸네일도 원하는 해상도로 저장합니다.",
        "url_label": "영상 URL",
        "url_example": "일반 영상: https://www.youtube.com/watch?v=dQw4w9WgXcQ\n쇼츠: https://www.youtube.com/shorts/VIDEO_ID",
        "url_placeholder": "https://...",
        "cookie_label": "cookies.txt (선택 — 로그인 필요 콘텐츠)",
        "cookie_howto": "cookies.txt 만드는 방법",
        "cookie_howto_body": (
            "1. Chrome/Firefox에 **\"Get cookies.txt LOCALLY\"** 확장 프로그램을 설치하세요.\n"
            "2. 브라우저에서 [youtube.com](https://www.youtube.com)에 로그인하세요.\n"
            "3. 해당 탭에서 확장 아이콘 클릭 → **Export** → `cookies.txt` 파일이 다운로드됩니다.\n"
            "4. 아래 업로드 영역에 `cookies.txt`를 첨부하고 다시 조회하세요."
        ),
        "lookup": "조회",
        "looking_up": "영상 정보를 불러오는 중...",
        "shorts_badge": "쇼츠",
        "views_label": "조회수",
        "thumbnails_header": "썸네일 ({count})",
        "thumb_save": "저장",
        "quality_label": "화질",
        "audio_only": "오디오만",
        "size_unknown": "크기 미확인",
        "large_warning": "약 {size}의 큰 파일입니다. Streamlit Cloud 무료 환경(메모리 약 1GB)에서는 저장이 실패할 수 있습니다.",
        "prepare": "다운로드 시작",
        "preparing": "다운로드 중...",
        "ready": "다운로드가 완료되었습니다. 아래 버튼을 눌러 저장하세요.",
        "live_warning": "진행 중인 라이브 스트리밍은 다운로드할 수 없습니다.",
        "unexpected_error": "오류가 발생했습니다: {error}",
        "errors": {
            "UNSUPPORTED_URL": "지원하지 않는 URL입니다. YouTube 영상 또는 쇼츠 링크만 지원합니다.",
            "EXTRACT_FAILED": "영상 정보를 가져올 수 없습니다. 링크를 확인하거나 cookies.txt를 첨부해 보세요.",
            "LOGIN_REQUIRED": "로그인이 필요합니다. 유효한 cookies.txt를 첨부해 주세요.",
            "RATE_LIMITED": "요청이 너무 많습니다. 잠시 후 다시 시도해 주세요.",
            "MEDIA_NOT_FOUND": "영상을 찾을 수 없습니다. 삭제되었거나 접근할 수 없는 영상일 수 있습니다.",
            "INVALID_COOKIE_FILE": "cookies.txt 파일 형식이 올바르지 않습니다.",
        },
    },
    "en": {
        "title": "YouTube Downloader",
        "caption": "Download YouTube videos and Shorts by quality, and save thumbnails in any resolution.",
        "url_label": "Video URL",
        "url_example": "Video: https://www.youtube.com/watch?v=dQw4w9WgXcQ\nShorts: https://www.youtube.com/shorts/VIDEO_ID",
        "url_placeholder": "https://...",
        "cookie_label": "cookies.txt (optional — for login-required content)",
        "cookie_howto": "How to create cookies.txt",
        "cookie_howto_body": (
            "1. Install the **\"Get cookies.txt LOCALLY\"** browser extension (Chrome/Firefox).\n"
            "2. Log in to [youtube.com](https://www.youtube.com) in your browser.\n"
            "3. On that tab, click the extension icon → **Export** → a `cookies.txt` file downloads.\n"
            "4. Attach `cookies.txt` below and look up again."
        ),
        "lookup": "Lookup",
        "looking_up": "Fetching video info...",
        "shorts_badge": "Shorts",
        "views_label": "views",
        "thumbnails_header": "Thumbnails ({count})",
        "thumb_save": "Save",
        "quality_label": "Quality",
        "audio_only": "Audio only",
        "size_unknown": "size unknown",
        "large_warning": "This file is about {size}. It may fail to save on the free Streamlit Cloud environment (~1GB RAM).",
        "prepare": "Start download",
        "preparing": "Downloading...",
        "ready": "Download complete! Click the button below to save the file.",
        "live_warning": "Ongoing live streams cannot be downloaded.",
        "unexpected_error": "An error occurred: {error}",
        "errors": {
            "UNSUPPORTED_URL": "Unsupported URL. Only YouTube video and Shorts links are supported.",
            "EXTRACT_FAILED": "Failed to fetch video info. Check the link or attach a cookies.txt.",
            "LOGIN_REQUIRED": "Login required. Please attach a valid cookies.txt.",
            "RATE_LIMITED": "Too many requests. Please try again later.",
            "MEDIA_NOT_FOUND": "Video not found. It may have been removed or made inaccessible.",
            "INVALID_COOKIE_FILE": "Invalid cookies.txt file format.",
        },
    },
    "ja": {
        "title": "YouTube Downloader",
        "caption": "YouTube の動画とショートを画質別にダウンロードし、サムネイルも好きな解像度で保存できます。",
        "url_label": "動画URL",
        "url_example": "動画: https://www.youtube.com/watch?v=dQw4w9WgXcQ\nショート: https://www.youtube.com/shorts/VIDEO_ID",
        "url_placeholder": "https://...",
        "cookie_label": "cookies.txt（任意 — ログインが必要なコンテンツ用）",
        "cookie_howto": "cookies.txt の作成方法",
        "cookie_howto_body": (
            "1. Chrome/Firefox に **「Get cookies.txt LOCALLY」** 拡張機能をインストールします。\n"
            "2. ブラウザで [youtube.com](https://www.youtube.com) にログインします。\n"
            "3. そのタブで拡張機能アイコンをクリック → **Export** → `cookies.txt` がダウンロードされます。\n"
            "4. 下のアップロード欄に `cookies.txt` を添付して再度検索してください。"
        ),
        "lookup": "検索",
        "looking_up": "動画情報を取得中...",
        "shorts_badge": "ショート",
        "views_label": "回視聴",
        "thumbnails_header": "サムネイル ({count})",
        "thumb_save": "保存",
        "quality_label": "画質",
        "audio_only": "音声のみ",
        "size_unknown": "サイズ不明",
        "large_warning": "約 {size} の大きなファイルです。無料の Streamlit Cloud 環境（メモリ約1GB）では保存に失敗する場合があります。",
        "prepare": "ダウンロード開始",
        "preparing": "ダウンロード中...",
        "ready": "ダウンロードが完了しました。下のボタンを押して保存してください。",
        "live_warning": "配信中のライブストリームはダウンロードできません。",
        "unexpected_error": "エラーが発生しました: {error}",
        "errors": {
            "UNSUPPORTED_URL": "対応していないURLです。YouTube の動画・ショートのリンクのみ対応しています。",
            "EXTRACT_FAILED": "動画情報を取得できませんでした。リンクを確認するか cookies.txt を添付してください。",
            "LOGIN_REQUIRED": "ログインが必要です。有効な cookies.txt を添付してください。",
            "RATE_LIMITED": "リクエストが多すぎます。しばらくしてから再度お試しください。",
            "MEDIA_NOT_FOUND": "動画が見つかりません。削除されたか、アクセスできない動画の可能性があります。",
            "INVALID_COOKIE_FILE": "cookies.txt の形式が正しくありません。",
        },
    },
    "zh": {
        "title": "YouTube Downloader",
        "caption": "按画质下载 YouTube 视频和 Shorts，并可按任意分辨率保存封面图。",
        "url_label": "视频链接",
        "url_example": "视频: https://www.youtube.com/watch?v=dQw4w9WgXcQ\nShorts: https://www.youtube.com/shorts/VIDEO_ID",
        "url_placeholder": "https://...",
        "cookie_label": "cookies.txt（可选 — 用于需要登录的内容）",
        "cookie_howto": "如何创建 cookies.txt",
        "cookie_howto_body": (
            "1. 安装 **“Get cookies.txt LOCALLY”** 浏览器扩展（Chrome/Firefox）。\n"
            "2. 在浏览器中登录 [youtube.com](https://www.youtube.com)。\n"
            "3. 在该标签页点击扩展图标 → **Export** → 下载 `cookies.txt` 文件。\n"
            "4. 在下方上传区附加 `cookies.txt` 并重新查询。"
        ),
        "lookup": "查询",
        "looking_up": "正在获取视频信息...",
        "shorts_badge": "Shorts 短视频",
        "views_label": "次观看",
        "thumbnails_header": "封面图 ({count})",
        "thumb_save": "保存",
        "quality_label": "画质",
        "audio_only": "仅音频",
        "size_unknown": "大小未知",
        "large_warning": "文件约 {size}，在免费的 Streamlit Cloud 环境（约 1GB 内存）中可能保存失败。",
        "prepare": "开始下载",
        "preparing": "下载中...",
        "ready": "下载完成！点击下方按钮保存文件。",
        "live_warning": "正在进行的直播无法下载。",
        "unexpected_error": "发生错误：{error}",
        "errors": {
            "UNSUPPORTED_URL": "不支持的链接。仅支持 YouTube 视频和 Shorts 链接。",
            "EXTRACT_FAILED": "无法获取视频信息。请检查链接或上传 cookies.txt。",
            "LOGIN_REQUIRED": "需要登录。请上传有效的 cookies.txt。",
            "RATE_LIMITED": "请求过于频繁，请稍后再试。",
            "MEDIA_NOT_FOUND": "未找到视频。它可能已被删除或无法访问。",
            "INVALID_COOKIE_FILE": "cookies.txt 文件格式不正确。",
        },
    },
}

_SAFE_FILENAME_RE = re.compile(r'[\\/:*?"<>|\r\n\t]+')


def format_duration(seconds) -> str:
    seconds = int(seconds)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def format_date(value) -> str:
    text = str(value)
    if len(text) == 8 and text.isdigit():
        return f"{text[:4]}-{text[4:6]}-{text[6:8]}"
    return text


def format_size(size) -> str:
    size = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{int(size)} B" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def safe_filename(title: str) -> str:
    cleaned = _SAFE_FILENAME_RE.sub("_", title).strip(" .")[:60]
    return cleaned or "youtube"


def option_label(option: dict, t: dict) -> str:
    if option["kind"] == "audio":
        base = f"{t['audio_only']} ({option['ext']})"
    else:
        fps = f" {int(option['fps'])}fps" if option.get("fps") else ""
        base = f"{option['height']}p{fps} ({option['ext']})"
    size = option.get("size")
    return f"{base} · {format_size(size)}" if size else f"{base} · {t['size_unknown']}"


def render_video(video: dict, t: dict, cookie_file) -> None:
    thumbs = video.get("thumbnails") or []
    info_col, meta_col = st.columns([5, 7], gap="large")
    with info_col:
        if thumbs:
            st.image(thumbs[0]["data"])
    with meta_col:
        st.markdown(f"**{video['title']}**")
        parts = []
        if video.get("channel"):
            parts.append(video["channel"])
        if video.get("duration"):
            parts.append(format_duration(video["duration"]))
        if video.get("view_count") is not None:
            parts.append(f"{video['view_count']:,} {t['views_label']}")
        if video.get("upload_date"):
            parts.append(format_date(video["upload_date"]))
        if parts:
            st.caption(" · ".join(parts))
        if video.get("is_short"):
            st.caption(f"🎬 {t['shorts_badge']}")

    if thumbs:
        with st.expander(t["thumbnails_header"].format(count=len(thumbs))):
            for i in range(0, len(thumbs), 3):
                row = thumbs[i:i + 3]
                cols = st.columns(3)
                for col, thumb in zip(cols, row):
                    with col:
                        st.image(thumb["data"])
                        st.caption(f"{thumb['width']}×{thumb['height']}")
                        st.download_button(
                            label=f"{t['thumb_save']} (.{thumb['ext']})",
                            data=thumb["data"],
                            file_name=(
                                f"{safe_filename(video['title'])} "
                                f"{thumb['width']}x{thumb['height']}.{thumb['ext']}"
                            ),
                            mime=mimetypes.guess_type(f"x.{thumb['ext']}")[0] or "image/jpeg",
                            key=f"thumb-{video['id']}-{thumb['width']}x{thumb['height']}",
                        )

    st.divider()

    if video.get("is_live"):
        st.warning(t["live_warning"])
        return

    options = video.get("quality_options") or []
    if not options:
        st.warning(t["errors"]["EXTRACT_FAILED"])
        return

    choice = st.selectbox(
        t["quality_label"],
        options=range(len(options)),
        format_func=lambda i: option_label(options[i], t),
        key=f"quality-{video['id']}",
    )
    selected = options[choice]
    if selected.get("size") and selected["size"] > 500 * 1024 * 1024:
        st.warning(t["large_warning"].format(size=format_size(selected["size"])))

    if st.button(t["prepare"], type="primary"):
        run_download(video, selected, t, cookie_file)


def run_download(video: dict, selected: dict, t: dict, cookie_file) -> None:
    progress = st.progress(0.0, text=t["preparing"])

    def on_progress(d: dict) -> None:
        if d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            done = d.get("downloaded_bytes") or 0
            if total:
                progress.progress(
                    min(done / total, 1.0),
                    text=f"{t['preparing']} {format_size(done)} / {format_size(total)}",
                )
        elif d.get("status") == "finished":
            progress.progress(1.0, text=t["preparing"])

    cookie_bytes = cookie_file.getvalue() if cookie_file is not None else None
    with tempfile.TemporaryDirectory(prefix="yt-") as tmp:
        try:
            with ExitStack() as stack:
                cookiepath = (
                    stack.enter_context(CookieFile(cookie_bytes))
                    if cookie_bytes is not None
                    else None
                )
                service = YouTubeService()
                if selected["kind"] == "audio":
                    name, path = service.download_audio(
                        video["url"], cookiepath, tmp, on_progress
                    )
                else:
                    name, path = service.download_video(
                        video["url"], selected["height"], cookiepath, tmp, on_progress
                    )
            data = path.read_bytes()
        except AppError as exc:
            message = t["errors"].get(exc.code, exc.message)
            if exc.code == "LOGIN_REQUIRED":
                st.session_state["show_cookie"] = True
                st.session_state["pending_error"] = message
                st.rerun()
            st.error(message)
            return
        except Exception as exc:  # noqa: BLE001
            st.error(t["unexpected_error"].format(error=exc))
            return

    st.success(t["ready"])
    st.download_button(
        label=f"💾 {name}",
        data=data,
        file_name=name,
        mime=mimetypes.guess_type(name)[0] or "application/octet-stream",
        key=f"save-{video['id']}-{selected.get('height', 'audio')}",
    )


st.set_page_config(page_title="YouTube Downloader")

lang = st.session_state.get("lang", "ko")
t = MESSAGES[lang]

header_col, lang_col = st.columns([4, 1])
with header_col:
    st.title(t["title"])
    st.caption(t["caption"])
with lang_col:
    st.selectbox(
        "Language",
        options=list(LOCALES),
        format_func=LOCALES.get,
        key="lang",
        label_visibility="collapsed",
    )

pending_error = st.session_state.pop("pending_error", None)
if pending_error:
    st.error(pending_error)

st.caption(t["url_example"].replace("\n", "  \n"))
url = st.text_input(
    t["url_label"],
    placeholder=t["url_placeholder"],
)

cookie_file = None
if st.session_state.get("show_cookie", False):
    with st.expander(t["cookie_howto"]):
        st.markdown(t["cookie_howto_body"])
    cookie_file = st.file_uploader(
        t["cookie_label"],
        type=["txt"],
    )

if "video" not in st.session_state:
    st.session_state["video"] = None

if st.button(t["lookup"], type="primary", disabled=not url.strip()):
    cookie_bytes = cookie_file.getvalue() if cookie_file is not None else None
    with st.spinner(t["looking_up"]):
        try:
            with ExitStack() as stack:
                cookiepath = (
                    stack.enter_context(CookieFile(cookie_bytes))
                    if cookie_bytes is not None
                    else None
                )
                video = YouTubeService().fetch_info(url.strip(), cookiepath)
        except AppError as exc:
            st.session_state["video"] = None
            message = t["errors"].get(exc.code, exc.message)
            if exc.code == "LOGIN_REQUIRED":
                st.session_state["show_cookie"] = True
                st.session_state["pending_error"] = message
                st.rerun()
            st.error(message)
        except Exception as exc:  # noqa: BLE001
            st.session_state["video"] = None
            st.error(t["unexpected_error"].format(error=exc))
        else:
            video["is_short"] = is_shorts_url(url.strip())
            st.session_state["video"] = video

video = st.session_state.get("video")
if video:
    render_video(video, t, cookie_file)
