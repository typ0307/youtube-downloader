import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TubeSave — YouTube Downloader",
  description: "Download YouTube videos and Shorts by quality.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="ko"><body>{children}</body></html>;
}
