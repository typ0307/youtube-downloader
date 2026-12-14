import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  serverExternalPackages: ["@distube/ytdl-core", "ffmpeg-static"],
  outputFileTracingIncludes: {
    "/api/download": ["./node_modules/ffmpeg-static/ffmpeg"],
  },
};

export default nextConfig;
