import { NextResponse } from "next/server";
import { AppError, fetchVideoInfo } from "@/lib/youtube";

export const runtime = "nodejs";
export const maxDuration = 60;

export async function POST(request: Request) {
  try {
    const body = await request.json();
    if (typeof body.url !== "string" || body.url.length > 2048) {
      return NextResponse.json({ error: "Enter a valid YouTube URL." }, { status: 400 });
    }
    if (body.cookies !== undefined && typeof body.cookies !== "string") {
      return NextResponse.json({ error: "Invalid cookies.txt." }, { status: 400 });
    }
    const video = await fetchVideoInfo(body.url, body.cookies);
    return NextResponse.json(video);
  } catch (error) {
    const appError = error instanceof AppError ? error : new AppError("EXTRACT_FAILED", "Unable to fetch video information.", 502);
    return NextResponse.json({ code: appError.code, error: appError.message }, { status: appError.status });
  }
}
