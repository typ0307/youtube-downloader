import { NextResponse } from "next/server";
import { AppError, downloadMedia, type QualityOption } from "@/lib/youtube";

export const runtime = "nodejs";
export const maxDuration = 60;

export async function POST(request: Request) {
  try {
    const body = await request.json();
    if (typeof body.url !== "string" || body.url.length > 2048 || !body.option || typeof body.option !== "object") {
      return NextResponse.json({ error: "Invalid download request." }, { status: 400 });
    }
    if (body.cookies !== undefined && typeof body.cookies !== "string") {
      return NextResponse.json({ error: "Invalid cookies.txt." }, { status: 400 });
    }
    const option = body.option as QualityOption;
    if (option.kind !== "audio" && option.kind !== "video") {
      return NextResponse.json({ error: "Invalid format selection." }, { status: 400 });
    }
    const file = await downloadMedia(body.url, option, body.cookies);
    const extension = file.filename.split(".").pop()?.toLowerCase();
    const contentType = option.kind === "video"
      ? "video/mp4"
      : extension === "webm" ? "audio/webm" : extension === "ogg" ? "audio/ogg" : "audio/mp4";
    return new Response(new Uint8Array(file.data), {
      headers: {
        "Content-Type": contentType,
        "Content-Disposition": `attachment; filename*=UTF-8''${encodeURIComponent(file.filename)}`,
        "Cache-Control": "private, no-store",
      },
    });
  } catch (error) {
    const appError = error instanceof AppError ? error : new AppError("EXTRACT_FAILED", "Unable to download this media.", 502);
    return NextResponse.json({ code: appError.code, error: appError.message }, { status: appError.status });
  }
}
