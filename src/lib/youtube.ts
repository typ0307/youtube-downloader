import { spawn } from "node:child_process";
import { createWriteStream } from "node:fs";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { pipeline } from "node:stream/promises";
import ffmpegPath from "ffmpeg-static";
import { Ytdl, YtdlError } from "@distube/ytdl-core";
import type { VideoFormat, VideoInfo } from "@distube/ytdl-core";

const VIDEO_ID = /^[A-Za-z0-9_-]{11}$/;
const YOUTUBE_HOSTS = new Set([
  "youtube.com",
  "www.youtube.com",
  "m.youtube.com",
  "music.youtube.com",
  "youtu.be",
  "www.youtu.be",
]);

export type QualityOption = {
  kind: "video" | "audio";
  height?: number;
  fps?: number;
  ext: string;
  size?: number;
};

export function canonicalUrl(input: string): string {
  let parsed: URL;
  try {
    parsed = new URL(input.trim());
  } catch {
    throw new AppError("UNSUPPORTED_URL", "Only YouTube video and Shorts links are supported.", 400);
  }
  const host = parsed.hostname.toLowerCase();
  if (!YOUTUBE_HOSTS.has(host) || !["http:", "https:"].includes(parsed.protocol)) {
    throw new AppError("UNSUPPORTED_URL", "Only YouTube video and Shorts links are supported.", 400);
  }

  const segments = parsed.pathname.split("/").filter(Boolean);
  const videoId = host.endsWith("youtu.be")
    ? segments[0]
    : ["shorts", "live", "embed", "v"].includes(segments[0] ?? "")
      ? segments[1]
      : parsed.searchParams.get("v");
  if (!videoId || !VIDEO_ID.test(videoId)) {
    throw new AppError("UNSUPPORTED_URL", "Only YouTube video and Shorts links are supported.", 400);
  }
  return `https://www.youtube.com/watch?v=${videoId}`;
}

export function isShortsUrl(input: string): boolean {
  try {
    const url = new URL(input.trim());
    return YOUTUBE_HOSTS.has(url.hostname.toLowerCase()) && url.pathname.startsWith("/shorts/");
  } catch {
    return false;
  }
}

export class AppError extends Error {
  constructor(
    public code: string,
    message: string,
    public status = 400,
  ) {
    super(message);
    this.name = "AppError";
  }
}

function validateCookies(cookieText?: string): void {
  if (!cookieText) return;
  if (cookieText.length > 1_000_000) {
    throw new AppError("INVALID_COOKIE_FILE", "cookies.txt must be smaller than 1 MB.", 400);
  }
  const lines = cookieText.split(/\r?\n/).filter((line) => line.trim() && !line.trimStart().startsWith("#"));
  if (lines.some((line) => line.split("\t").length !== 7)) {
    throw new AppError("INVALID_COOKIE_FILE", "Invalid Netscape-format cookies.txt.", 400);
  }
}

function createClient(cookieText?: string): Ytdl {
  validateCookies(cookieText);
  return new Ytdl({ cookie: cookieText, timeoutMs: 25_000 });
}

function fileSize(format: VideoFormat): number | undefined {
  return format.contentLength;
}

function videoScore(format: VideoFormat): number {
  return (format.container === "mp4" ? 1_000_000 : 0) + (format.fps ?? 0) * 1000 + (format.bitrate ?? 0);
}

function bestFormat(formats: readonly VideoFormat[]): VideoFormat | undefined {
  return [...formats].sort((a, b) => videoScore(b) - videoScore(a))[0];
}

export function qualityOptions(formats: readonly VideoFormat[]): QualityOption[] {
  const byHeight = new Map<number, VideoFormat[]>();
  let audio: VideoFormat | undefined;
  for (const format of formats) {
    if (format.isDrm || format.isOtf) continue;
    if (format.hasVideo && format.height) {
      byHeight.set(format.height, [...(byHeight.get(format.height) ?? []), format]);
    } else if (format.hasAudio && !format.hasVideo && (!audio || videoScore(format) > videoScore(audio))) {
      audio = format;
    }
  }

  const options: QualityOption[] = [...byHeight.entries()]
    .sort(([a], [b]) => b - a)
    .map(([height, candidates]) => {
      const format = bestFormat(candidates)!;
      const audioFormat = format.hasAudio ? undefined : audio;
      return {
        kind: "video" as const,
        height,
        fps: format.fps,
        ext: "mp4",
        size: (fileSize(format) ?? 0) + (audioFormat ? fileSize(audioFormat) ?? 0 : 0) || undefined,
      };
    });
  if (audio) {
    options.push({
      kind: "audio",
      ext: audio.container === "mp4" ? "m4a" : audio.container,
      size: fileSize(audio),
    });
  }
  return options;
}

export async function fetchVideoInfo(input: string, cookieText?: string) {
  const url = canonicalUrl(input);
  try {
    const info = await createClient(cookieText).getInfo(url);
    const details = info.videoDetails;
    const thumbnails = [...details.thumbnails]
      .filter((thumbnail) => thumbnail.url && thumbnail.width && thumbnail.height && !thumbnail.url.toLowerCase().includes(".webp"))
      .sort((a, b) => (b.width ?? 0) * (b.height ?? 0) - (a.width ?? 0) * (a.height ?? 0))
      .filter((thumbnail, index, all) => all.findIndex((item) => item.width === thumbnail.width && item.height === thumbnail.height) === index)
      .slice(0, 8)
      .map((thumbnail) => ({ url: thumbnail.url, width: thumbnail.width, height: thumbnail.height }));

    return {
      id: details.id,
      url: details.url || url,
      title: details.title.trim().slice(0, 200),
      channel: details.author.name.trim().slice(0, 100),
      duration: details.lengthSeconds || null,
      view_count: details.viewCount ?? null,
      upload_date: details.uploadDate ?? details.publishDate ?? null,
      is_live: details.isLive,
      is_short: isShortsUrl(input),
      thumbnails,
      quality_options: qualityOptions(info.formats),
    };
  } catch (error) {
    throw mapYtdlError(error);
  }
}

export async function downloadMedia(input: string, option: QualityOption, cookieText?: string) {
  const url = canonicalUrl(input);
  if (option.kind !== "audio" && (!Number.isInteger(option.height) || (option.height ?? 0) < 1)) {
    throw new AppError("INVALID_QUALITY", "Select a valid video quality.", 400);
  }
  validateCookies(cookieText);
  const ytdl = createClient(cookieText);
  let info: VideoInfo;
  try {
    info = await ytdl.getInfo(url);
  } catch (error) {
    throw mapYtdlError(error);
  }

  const directory = await mkdtemp(path.join(os.tmpdir(), "yt-download-"));
  try {
    if (option.kind === "audio") {
      const audio = bestFormat(info.formats.filter((format) => format.hasAudio && !format.hasVideo && !format.isDrm && !format.isOtf));
      if (!audio) throw new AppError("EXTRACT_FAILED", "No audio format is available.", 502);
      const extension = audio.container === "mp4" ? "m4a" : audio.container;
      const filename = safeFilename(info.videoDetails.title) + "." + extension;
      const filePath = path.join(directory, filename);
      await pipeline(ytdl.download(info, { format: audio }), createWriteStream(filePath, { mode: 0o600 }));
      return { filename, data: await readFile(filePath) };
    }

    const height = option.height!;
    const video = info.formats
      .filter((format) => format.hasVideo && (format.height ?? 0) <= height && !format.isDrm && !format.isOtf)
      .sort((a, b) => (b.height ?? 0) - (a.height ?? 0) || videoScore(b) - videoScore(a))[0];
    if (!video) throw new AppError("NO_FORMAT", "No matching video quality is available.", 404);
    const title = safeFilename(info.videoDetails.title);

    if (video.hasAudio) {
      const filename = `${title}.mp4`;
      const filePath = path.join(directory, filename);
      await pipeline(ytdl.download(info, { format: video }), createWriteStream(filePath, { mode: 0o600 }));
      return { filename, data: await readFile(filePath) };
    }

    const audio = bestFormat(info.formats.filter((format) => format.hasAudio && !format.hasVideo && !format.isDrm && !format.isOtf));
    if (!audio) throw new AppError("NO_FORMAT", "No matching audio format is available.", 404);
    if (!ffmpegPath) throw new AppError("FFMPEG_UNAVAILABLE", "ffmpeg is not available in this deployment.", 500);
    const videoPath = path.join(directory, "video.input");
    const audioPath = path.join(directory, "audio.input");
    const outputPath = path.join(directory, `${title}.mp4`);
    await Promise.all([
      pipeline(ytdl.download(info, { format: video }), createWriteStream(videoPath, { mode: 0o600 })),
      pipeline(ytdl.download(info, { format: audio }), createWriteStream(audioPath, { mode: 0o600 })),
    ]);
    await mergeWithFfmpeg(videoPath, audioPath, outputPath);
    return { filename: `${title}.mp4`, data: await readFile(outputPath) };
  } catch (error) {
    if (error instanceof AppError) throw error;
    throw mapYtdlError(error);
  } finally {
    await rm(directory, { recursive: true, force: true });
  }
}

function mergeWithFfmpeg(videoPath: string, audioPath: string, outputPath: string): Promise<void> {
  return new Promise((resolve, reject) => {
    const process = spawn(ffmpegPath!, [
      "-hide_banner", "-loglevel", "error", "-i", videoPath, "-i", audioPath,
      "-c", "copy", "-movflags", "+faststart", "-y", outputPath,
    ], { stdio: ["ignore", "ignore", "pipe"] });
    let stderr = "";
    process.stderr?.on("data", (chunk: Buffer) => { stderr = (stderr + chunk.toString()).slice(-2000); });
    process.once("error", reject);
    process.once("close", (code) => code === 0 ? resolve() : reject(new Error(stderr || `ffmpeg exited with code ${code}`)));
  });
}

export function safeFilename(value: string): string {
  return value.replace(/[\\/:*?"<>|\r\n\t]+/g, "_").trim().replace(/^[. ]+|[. ]+$/g, "").slice(0, 120) || "youtube";
}

function mapYtdlError(error: unknown): AppError {
  if (YtdlError.is(error)) {
    if (["BOT_CHECK", "PRIVATE", "AGE_RESTRICTED", "MEMBERS_ONLY", "PREMIUM_ONLY", "AUTH_FAILED"].includes(error.code)) {
      return new AppError("LOGIN_REQUIRED", "Login required. Please attach a valid cookies.txt.", 401);
    }
    if (error.code === "RATE_LIMITED") {
      return new AppError("RATE_LIMITED", "Rate limited by YouTube. Please try again later.", 429);
    }
    if (["NOT_FOUND", "NOT_STARTED"].includes(error.code)) {
      return new AppError("MEDIA_NOT_FOUND", "Video not found or not available yet.", 404);
    }
    if (error.code === "INVALID_URL") {
      return new AppError("UNSUPPORTED_URL", "Only YouTube video and Shorts links are supported.", 400);
    }
  }
  const message = error instanceof Error ? error.message : String(error);
  return new AppError("EXTRACT_FAILED", message.slice(0, 500) || "Extraction failed.", 502);
}
