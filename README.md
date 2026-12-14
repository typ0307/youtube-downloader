# TubeSave — YouTube Downloader

Vercel 배포를 목표로 Next.js App Router와 TypeScript로 마이그레이션한 YouTube 영상/쇼츠 다운로드 앱입니다. 기존 Python/Streamlit 런타임을 제거하고 Node.js 26 기반으로 동작합니다.

## 기능

- YouTube 동영상·쇼츠 URL 검증과 영상 정보 조회
- 최대 8개 썸네일 표시 및 원본 이미지 열기
- 화질별 MP4 다운로드와 오디오 다운로드
- 한국어 / English / 日本語 / 中文 UI
- 선택적으로 Netscape 형식 `cookies.txt` 업로드
- Node용 `@distube/ytdl-core` 및 `ffmpeg-static` 기반 영상 처리

## 기술 스택

- Next.js 16.5.1, React 19, TypeScript 6
- Node.js 26 이상
- `@distube/ytdl-core` — YouTube 정보 조회 및 다운로드
- `ffmpeg-static` — 분리된 영상·오디오 병합

## 로컬 실행

```bash
node --version  # v26.x 필요
npm install
npm run dev
```

프로덕션 빌드 확인:

```bash
npm run lint
npm run build
npm start
```

## Vercel 배포

1. 저장소를 GitHub에 푸시하고 Vercel에서 **Add New Project**로 가져옵니다.
2. Framework Preset은 **Next.js**, Root Directory는 프로젝트 루트로 둡니다.
3. Vercel 프로젝트의 Node.js 버전을 **26.x**로 설정합니다.
4. 기본 `npm install` 및 `npm run build` 명령으로 배포합니다.

`ffmpeg-static` 바이너리는 Vercel Linux 빌드 환경에서 설치되고, Next.js 설정에서 다운로드 함수 번들에 포함됩니다. Node.js 26을 지원하는 Vercel 빌드/런타임을 사용해야 합니다.

## 운영상 제약

- Vercel Functions는 실행 시간, 임시 디스크, 응답 크기에 제한이 있으므로 긴 영상이나 큰 파일은 실패할 수 있습니다. 현재 다운로드 응답은 함수에서 파일을 완성한 뒤 전송합니다. 대용량·장시간 다운로드를 안정적으로 제공하려면 별도 워커와 오브젝트 스토리지 또는 다운로드 전용 서버가 필요합니다.
- YouTube의 봇 감지, 영상 접근 제한, API/페이지 구조 변경은 배포 서버 IP 및 시점에 따라 달라질 수 있습니다.
- 쿠키 파일은 Netscape 형식만 허용하며 요청 처리 중 메모리에서만 사용합니다. 신뢰하는 개인 cookies.txt만 업로드하세요.
- 공개된 다운로드 API는 함수 실행 비용을 발생시킬 수 있습니다. 공개 운영 전 요청 제한/남용 방지 정책을 추가하는 것이 좋습니다.
- 콘텐츠 다운로드 전 저작권과 YouTube 이용약관을 확인하세요.

## 프로젝트 구조

```text
src/
  app/
    api/info/route.ts       # 영상 정보 API
    api/download/route.ts   # 영상·오디오 다운로드 API
    globals.css             # 반응형 UI 스타일
    layout.tsx              # 앱 레이아웃/metadata
    page.tsx                # 다국어 클라이언트 UI
  lib/youtube.ts            # URL, 쿠키, 포맷 및 다운로드 처리
```
