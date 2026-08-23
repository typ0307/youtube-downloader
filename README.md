# YouTube Downloader

유튜브 영상과 쇼츠를 화질별로 다운로드하는 Streamlit 웹앱입니다. Streamlit Community Cloud 배포를 기준으로 만들어졌습니다.

## 기능

- **일반 영상 / 쇼츠 URL 모두 지원** — `watch`, `youtu.be`, `shorts`, `live`, `embed`, `music.youtube.com` 링크를 자동 인식해 정규화합니다.
- **썸네일 리스트** — 조회 시 해상도별 썸네일(최대 8종)을 보여주고 각각 jpg로 저장할 수 있습니다.
- **화질별 다운로드** — 360p부터 4K까지 해상별 선택, 720p 초과는 ffmpeg으로 영상·오디오를 병합해 mp4로 제공합니다.
- **오디오만 추출** — 사운드만 m4a로 저장할 수 있습니다.
- **4개 국어 UI** — 한국어 / English / 日本語 / 中文
- **cookies.txt 대응** — 봇 검증·멤버십·연령 제한 등 로그인이 필요한 콘텐츠는 cookies.txt 첨부로 우회할 수 있습니다.

## 기술 스택

- [Streamlit](https://streamlit.io/) — UI
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) — 영상 정보 조회 및 다운로드
- ffmpeg (`packages.txt`) — 고화질 영상·오디오 병합

## 프로젝트 구조

```
├── streamlit_app.py        # 진입점: UI, 다국어 메시지, 세션 상태
├── requirements.txt        # Python 의존성
├── packages.txt            # apt 의존성 (ffmpeg, Streamlit Cloud용)
└── app/
    ├── errors.py           # 앱 에러 코드
    ├── services/
    │   ├── cookies.py      # cookies.txt 검증·임시 파일화
    │   └── youtube.py      # 조회 / 화질 목록 / 다운로드 / 썸네일
    └── utils/
        └── urls.py         # YouTube URL 검증·정규화
```

## 로컬 실행

```bash
uv venv .venv --python 3.13
uv pip install --python .venv -r requirements.txt
.venv/bin/streamlit run streamlit_app.py
```

ffmpeg이 설치되어 있어야 720p 초과 화질 병합이 동작합니다. (macOS: `brew install ffmpeg`)

## Streamlit Community Cloud 배포

1. 이 프로젝트를 GitHub 레포지토리로 푸시합니다.
2. [share.streamlit.io](https://share.streamlit.io/)에서 **New app**을 만들고 레포지토리와 브랜치를 연결합니다.
3. Main file path를 `streamlit_app.py`로 지정합니다.
4. `requirements.txt`는 자동으로 설치되고, `packages.txt`의 ffmpeg도 자동 설치됩니다.

## 유의사항

- **봇 검증**: Streamlit Community Cloud의 공유 IP는 YouTube 봇 검증에 걸릴 수 있습니다. 이 경우 쿠키 업로더가 자동으로 표시되며, 브라우저에서 로그인한 `cookies.txt`를 첨부하면 대부분 우회됩니다.
- **메모리 제한**: 무료 환경은 RAM 약 1GB입니다. 예상 크기가 500MB를 넘는 파일은 경고가 표시되며, 매우 큰 영상(장편 4K 등)은 브라우저 저장 단계에서 실패할 수 있습니다.
- **저작권**: 다운로드한 콘텐츠는 개인적 용도로만 사용하세요.
