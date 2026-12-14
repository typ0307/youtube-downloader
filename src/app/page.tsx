"use client";

import Image from "next/image";
import { FormEvent, useMemo, useState } from "react";

type Locale = "ko" | "en" | "ja" | "zh";
type Option = { kind: "video" | "audio"; height?: number; fps?: number; ext: string; size?: number };
type Video = {
  id: string; url: string; title: string; channel: string; duration: number | null;
  view_count: number | null; upload_date: string | null; is_live: boolean; is_short: boolean;
  thumbnails: { url: string; width: number; height: number }[]; quality_options: Option[];
};

const copy = {
  ko: { tagline: "유튜브 영상과 쇼츠를 화질별로 다운로드하세요.", url: "영상 URL", lookup: "영상 조회", loading: "조회 중…", cookies: "cookies.txt (선택)", cookieHelp: "로그인이 필요한 영상은 YouTube cookies.txt를 첨부하세요.", quality: "화질 선택", audio: "오디오만", download: "다운로드", downloading: "다운로드 준비 중…", views: "조회", shorts: "쇼츠", live: "진행 중인 라이브는 다운로드할 수 없습니다.", empty: "영상 정보를 조회하면 다운로드 옵션이 여기에 표시됩니다.", error: "요청을 완료하지 못했습니다.", thumbnails: "썸네일", language: "언어" },
  en: { tagline: "Download YouTube videos and Shorts by quality.", url: "Video URL", lookup: "Look up video", loading: "Looking up…", cookies: "cookies.txt (optional)", cookieHelp: "Attach YouTube cookies.txt for videos that require sign-in.", quality: "Select quality", audio: "Audio only", download: "Download", downloading: "Preparing download…", views: "views", shorts: "Shorts", live: "Ongoing live streams cannot be downloaded.", empty: "Video details and download options will appear here.", error: "The request could not be completed.", thumbnails: "Thumbnails", language: "Language" },
  ja: { tagline: "YouTube の動画とショートを画質別にダウンロード。", url: "動画URL", lookup: "動画を検索", loading: "検索中…", cookies: "cookies.txt（任意）", cookieHelp: "ログインが必要な動画には YouTube cookies.txt を添付してください。", quality: "画質を選択", audio: "音声のみ", download: "ダウンロード", downloading: "ダウンロード準備中…", views: "回視聴", shorts: "ショート", live: "配信中のライブはダウンロードできません。", empty: "動画情報とダウンロードオプションがここに表示されます。", error: "リクエストを完了できませんでした。", thumbnails: "サムネイル", language: "言語" },
  zh: { tagline: "按画质下载 YouTube 视频和 Shorts。", url: "视频链接", lookup: "查询视频", loading: "正在查询…", cookies: "cookies.txt（可选）", cookieHelp: "需要登录的视频请附加 YouTube cookies.txt。", quality: "选择画质", audio: "仅音频", download: "下载", downloading: "正在准备下载…", views: "次观看", shorts: "Shorts", live: "无法下载正在直播的视频。", empty: "视频信息和下载选项会显示在这里。", error: "无法完成请求。", thumbnails: "封面图", language: "语言" },
} as const;

function formatDuration(value: number | null) {
  if (!value) return "";
  const hours = Math.floor(value / 3600);
  const minutes = Math.floor((value % 3600) / 60);
  const seconds = value % 60;
  return hours ? `${hours}:${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}` : `${minutes}:${String(seconds).padStart(2, "0")}`;
}
function formatSize(size?: number) {
  if (!size) return "size unknown";
  const units = ["B", "KB", "MB", "GB"];
  let value = size;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) { value /= 1024; unit++; }
  return `${value.toFixed(unit === 0 ? 0 : 1)} ${units[unit]}`;
}
function safeFilename(value: string) {
  return value.replace(/[\\/:*?"<>|\r\n\t]+/g, "_").trim().slice(0, 100) || "youtube";
}

export default function Home() {
  const [locale, setLocale] = useState<Locale>("ko");
  const [url, setUrl] = useState("");
  const [cookies, setCookies] = useState("");
  const [video, setVideo] = useState<Video | null>(null);
  const [selected, setSelected] = useState(0);
  const [busy, setBusy] = useState<"lookup" | "download" | null>(null);
  const [error, setError] = useState("");
  const t = copy[locale];
  const option = useMemo(() => video?.quality_options[selected], [video, selected]);

  async function lookup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy("lookup"); setError(""); setVideo(null);
    try {
      const response = await fetch("/api/info", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url, cookies: cookies || undefined }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || t.error);
      setVideo(data); setSelected(0);
    } catch (cause) { setError(cause instanceof Error ? cause.message : t.error); }
    finally { setBusy(null); }
  }

  async function download() {
    if (!video || !option) return;
    setBusy("download"); setError("");
    try {
      const response = await fetch("/api/download", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url: video.url, option, cookies: cookies || undefined }) });
      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.error || t.error);
      }
      const blob = await response.blob();
      const disposition = response.headers.get("Content-Disposition") || "";
      const encodedName = disposition.match(/filename\*=UTF-8''([^;]+)/i)?.[1];
      const name = encodedName ? decodeURIComponent(encodedName) : `${safeFilename(video.title)}.${option.kind === "audio" ? option.ext : "mp4"}`;
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob); link.download = name; link.click();
      URL.revokeObjectURL(link.href);
    } catch (cause) { setError(cause instanceof Error ? cause.message : t.error); }
    finally { setBusy(null); }
  }

  return <main className="shell">
    <header className="topbar">
      <a className="brand" href="#"><span className="brand-mark">▶</span><span>Tube<span className="brand-accent">Save</span></span></a>
      <label className="language-select"><span className="sr-only">{t.language}</span><select value={locale} onChange={(event) => setLocale(event.target.value as Locale)}><option value="ko">한국어</option><option value="en">English</option><option value="ja">日本語</option><option value="zh">中文</option></select></label>
    </header>

    <section className="hero">
      <div className="eyebrow"><span className="pulse" /> VIDEO DOWNLOADER</div>
      <h1>YouTube <span>Downloader</span></h1>
      <p>{t.tagline}</p>
      <form className="lookup-card" onSubmit={lookup}>
        <label htmlFor="video-url">{t.url}</label>
        <div className="url-row"><span className="link-icon">↗</span><input id="video-url" type="url" required placeholder="https://www.youtube.com/watch?v=…" value={url} onChange={(event) => setUrl(event.target.value)} /><button className="primary-button" type="submit" disabled={busy !== null}>{busy === "lookup" ? t.loading : t.lookup}<span aria-hidden="true">→</span></button></div>
        <label className="cookie-label" htmlFor="cookies">{t.cookies}</label>
        <div className="cookie-row"><input id="cookies" type="file" accept=".txt,text/plain" onChange={async (event) => { const file = event.target.files?.[0]; setCookies(file ? await file.text() : ""); }} /><span>{t.cookieHelp}</span></div>
      </form>
    </section>

    {error && <div className="error-banner" role="alert"><span>!</span>{error}</div>}
    {video ? <section className="result-card">
      <div className="video-summary">
        {video.thumbnails[0] && <div className="preview"><Image src={video.thumbnails[0].url} alt={video.title} fill unoptimized sizes="(max-width: 620px) 100vw, 220px" /><span className="duration">{formatDuration(video.duration)}</span></div>}
        <div className="video-copy"><div className="badge-row">{video.is_short && <span className="badge">{t.shorts}</span>}<span className="badge badge-muted">YOUTUBE</span></div><h2>{video.title}</h2><p>{video.channel}{video.view_count != null && ` · ${video.view_count.toLocaleString()} ${t.views}`}{video.upload_date && ` · ${video.upload_date}`}</p></div>
      </div>
      {video.thumbnails.length > 1 && <div className="thumbnails"><h3>{t.thumbnails}</h3><div className="thumbnail-list">{video.thumbnails.map((thumbnail) => <a key={thumbnail.url} href={thumbnail.url} download target="_blank" rel="noreferrer"><Image src={thumbnail.url} alt={`${thumbnail.width} × ${thumbnail.height}`} fill unoptimized sizes="130px" /><span>{thumbnail.width} × {thumbnail.height}</span></a>)}</div></div>}
      <div className="download-row"><label htmlFor="quality">{t.quality}</label><select id="quality" value={selected} onChange={(event) => setSelected(Number(event.target.value))}>{video.quality_options.map((quality, index) => <option key={`${quality.kind}-${quality.height ?? quality.ext}`} value={index}>{quality.kind === "audio" ? `${t.audio} (${quality.ext})` : `${quality.height}p${quality.fps ? ` ${Math.round(quality.fps)}fps` : ""}`} · {formatSize(quality.size)}</option>)}</select><button className="download-button" disabled={busy !== null || !option || video.is_live} onClick={download}>{busy === "download" ? t.downloading : <><span>↓</span> {t.download}</>}</button></div>
      {video.is_live && <p className="notice">{t.live}</p>}
    </section> : !error && <div className="empty-state"><div className="empty-icon">↓</div><p>{t.empty}</p></div>}
    <footer><span>Download responsibly. Respect creators’ rights.</span><span>© {new Date().getFullYear()} TubeSave</span></footer>
  </main>;
}
