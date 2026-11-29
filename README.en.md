# playback-capture

[한국어](README.md)

Records what a program plays on Windows into a FLAC file, digitally: the samples come from the Windows audio engine, with no microphone and no second lossy encode in between.

**Download: [playback-capture.exe](https://github.com/neurin-ocha/playback-capture/releases/latest/download/playback-capture.exe)** (Windows 10 version 2004 or later, nothing to install). The exe is not signed, so on first run Windows SmartScreen may stop it: choose "More info", then "Run anyway".

## Use

1. Double-click `playback-capture.exe`. A window asks where to save: it opens in the `Music\playback-capture` folder with the name `recording-<date>-<time>.flac` filled in. Press "Save", or choose another folder and name. "Cancel" ends the program without recording.
2. Play the sound. The first program that sounds is recorded, and the window names it. The recording stops by itself after 5 seconds of silence, or when you press Enter. The window shows the path, the length and the peak level, then closes on a key.

Drop a folder or a file onto the exe to save there without the question.

## What gets recorded

- One program, with its child processes, through Windows application loopback: other programs' sounds (notifications, calls) are not in the file. A program is taken at its topmost process of the same name, so a browser is recorded whichever of its processes plays the sound.
- The sample rate is that of the default output device (usually 48 kHz), in stereo. The file is FLAC 24-bit; `--wav` adds a 16-bit WAV with TPDF dither beside it.
- The Windows master volume and the speaker volume do not change the recording. The program's own volume and its slider in the volume mixer do: sliders below 100% are named at the start, and a peak below -3 dBFS gets a warning.
- Recording starts at the first sound above -50 dBFS; a fade-in below that is kept, from the second before. Silence below -70 dBFS is trimmed from both ends, keeping 0.02 s before the sound and 0.5 s after it.
- A recording that goes over 0 dBFS is turned down as a whole to fit, its shape unchanged.
- An existing file is never overwritten: the new one is named `<name>-2.flac`, `<name>-3.flac`, and so on.

## Command line

```
playback-capture [target] [--app NAME | --pid PID | --all] [--wav]
                 [--silence 5] [--gap-stop [0.25]] [--length SECONDS] [--max 20] [--wait 10]
                 [--list] [--lang en|ko] [--version]
```

| Option | Meaning |
|---|---|
| `target` | A folder (the file gets a date-time name) or a file name (its suffix becomes `.flac`). Default: chosen in the save window on a double-click; `Music\playback-capture` from a terminal |
| `--app NAME` | Record the program `NAME` (`firefox`, `vlc.exe`, ...); waits for it to start if it is not running |
| `--pid PID` | Record that process and its children |
| `--all` | Record everything on the default output device (WASAPI loopback), notification sounds too |
| `--wav` | Also write a 16-bit WAV beside the FLAC |
| `--list` | List the programs with sound, by the name and PID that `--app` and `--pid` take, and exit |
| `--lang` | Console language, `en` or `ko`; default: Korean when the Windows display language is Korean, else English |

Without `--app`, `--pid` or `--all`, every program with an audio session is listened to, and the first that sounds is recorded.

## When it stops

The first of these ends the recording:

| Stop | When |
|---|---|
| `--silence` | That many seconds without sound (default 5) |
| `--gap-stop` | A run of digital silence (every sample below -90 dBFS) after the sound has started: 0.25 s, or the seconds given (`--gap-stop 0.5`). Off by default: it suits players that leave a moment of exact zero between tracks; a fade-out is not digital silence |
| `--length` | That many seconds after the first sound; the file ends there |
| `--max` | That many minutes after the first sound (default 20) |
| `--wait` | No sound at all for that many minutes (default 10); nothing is saved |
| Enter | When you press it |

## From source

With [uv](https://docs.astral.sh/uv/):

```
uvx --from git+https://github.com/neurin-ocha/playback-capture playback-capture --list
```

## Development

```
uv run pytest
uv run pyinstaller --onefile --console --name playback-capture --copy-metadata playback-capture src/playback_capture/__main__.py
```

The second line builds `dist/playback-capture.exe`. A tag `v*` builds it on GitHub and attaches it, with its SHA-256, to the release.

## License

MIT
