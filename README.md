# playback-capture

[English](README.en.md)

Windows에서 프로그램이 재생하는 소리를 디지털 그대로 FLAC 파일로 녹음합니다. 소리는 Windows 오디오 엔진에서 바로 받으므로, 마이크를 거치지 않고 손실 압축도 한 번 더 하지 않습니다.

**내려받기: [playback-capture.exe](https://github.com/neurin-ocha/playback-capture/releases/latest/download/playback-capture.exe)** (Windows 10 2004 이상, 설치할 것 없음). exe에 서명이 없어서 처음 실행할 때 Windows SmartScreen이 막을 수 있습니다. "추가 정보"를 누른 뒤 "실행"을 누르면 됩니다.

## 쓰는 법

1. `playback-capture.exe`를 더블클릭합니다. 저장할 곳을 묻는 창이 `음악\playback-capture` 폴더에서 열리고, 이름 칸에 `recording-<날짜>-<시각>.flac`이 채워져 있습니다. 그대로 "저장"을 누르거나 다른 폴더와 이름을 고릅니다. "취소"를 누르면 녹음하지 않고 끝납니다.
2. 소리를 재생합니다. 먼저 소리를 낸 프로그램을 녹음하고, 창에 그 프로그램이 나옵니다. 5초 동안 조용하면 녹음이 저절로 멈추고, Enter를 눌러 멈출 수도 있습니다. 창에 경로, 길이, 최대 레벨이 나오고, 아무 키나 누르면 닫힙니다.

폴더나 파일을 exe 위에 끌어다 놓으면 묻지 않고 거기에 저장합니다.

## 녹음되는 것

- 프로그램 하나와 그 자식 프로세스의 소리를 Windows application loopback으로 받습니다. 다른 프로그램의 소리(알림, 통화)는 파일에 들어가지 않습니다. 프로그램은 이름이 같은 프로세스 중 맨 위의 것을 기준으로 잡으므로, 브라우저는 어느 프로세스가 소리를 내든 녹음됩니다.
- 샘플레이트는 기본 출력 장치를 따르고(보통 48 kHz) 스테레오입니다. 파일은 FLAC 24-bit이고, `--wav`를 주면 TPDF dither를 넣은 16-bit WAV를 옆에 함께 저장합니다.
- Windows 전체 볼륨과 스피커 볼륨은 녹음 크기와 상관없습니다. 프로그램 자체 볼륨과 볼륨 믹서의 그 프로그램 슬라이더는 녹음 크기를 바꿉니다. 시작할 때 100%가 아닌 슬라이더를 알려 주고, 최대 레벨이 -3 dBFS보다 낮으면 경고합니다.
- -50 dBFS를 넘는 첫 소리에서 녹음이 시작됩니다. 그보다 작은 페이드인은 1초 전부터 남깁니다. 앞뒤의 -70 dBFS 아래는 무음으로 보고 자르되, 소리 앞 0.02초와 뒤 0.5초는 남깁니다.
- 소리가 0 dBFS를 넘으면 파형 비율은 그대로 두고 전체를 줄여 저장합니다.
- 이미 있는 파일은 덮어쓰지 않습니다. 새 파일은 `<이름>-2.flac`, `<이름>-3.flac`처럼 저장합니다.

## 명령줄

```
playback-capture [target] [--app NAME | --pid PID | --all] [--wav]
                 [--silence 5] [--gap-stop [0.25]] [--length SECONDS] [--max 20] [--wait 10]
                 [--list] [--lang en|ko] [--version]
```

| 옵션 | 뜻 |
|---|---|
| `target` | 폴더(파일 이름은 날짜와 시각) 또는 파일 이름(확장자는 `.flac`으로 바뀜). 기본값: 더블클릭하면 저장 창에서 고름, 터미널에서는 `음악\playback-capture` |
| `--app NAME` | 프로그램 `NAME`을 녹음(`firefox`, `vlc.exe` 등). 실행 중이 아니면 열리기를 기다림 |
| `--pid PID` | 그 프로세스와 자식 프로세스를 녹음 |
| `--all` | 기본 출력 장치로 나가는 소리 전체를 녹음(WASAPI loopback). 알림 소리도 들어감 |
| `--wav` | FLAC 옆에 16-bit WAV도 저장 |
| `--list` | 소리가 있는 프로그램을 `--app`, `--pid`에 쓰는 이름과 PID로 보여 주고 끝냄 |
| `--lang` | 창의 말, `en` 또는 `ko`. 기본값: Windows 표시 언어가 한국어면 한국어, 아니면 영어 |

`--app`, `--pid`, `--all`이 없으면 오디오 세션이 있는 모든 프로그램을 들으며 기다리다가, 먼저 소리를 낸 프로그램을 녹음합니다.

## 멈추는 때

먼저 오는 것에서 멈춥니다.

| 멈춤 | 언제 |
|---|---|
| `--silence` | 그 초 동안 소리가 없을 때(기본 5) |
| `--gap-stop` | 소리가 시작된 뒤 디지털 무음(모든 샘플이 -90 dBFS 아래)이 0.25초, 또는 준 초(`--gap-stop 0.5`)만큼 이어질 때. 기본은 꺼짐. 곡과 곡 사이에 완전한 0을 잠깐 두는 플레이어에 맞습니다. 페이드아웃은 디지털 무음이 아닙니다 |
| `--length` | 첫 소리부터 그 초가 지났을 때. 파일도 거기서 끝남 |
| `--max` | 첫 소리부터 그 분이 지났을 때(기본 20) |
| `--wait` | 그 분 동안 소리가 전혀 없을 때(기본 10). 저장하지 않음 |
| Enter | 누를 때 |

## 소스에서 실행

[uv](https://docs.astral.sh/uv/)로:

```
uvx --from git+https://github.com/neurin-ocha/playback-capture playback-capture --list
```

## 개발

```
uv run pytest
uv run pyinstaller --onefile --console --name playback-capture --copy-metadata playback-capture src/playback_capture/__main__.py
```

둘째 줄은 `dist/playback-capture.exe`를 만듭니다. `v*` 태그를 올리면 GitHub에서 exe를 만들어 SHA-256과 함께 릴리스에 붙입니다.

## 라이선스

MIT
