"""Arguments, the default folder, the output encoding and whether the window waits for a key; no
device access."""

import argparse
import ctypes
import os
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from playback_capture.text import TEXT, system_lang

# FOLDERID_Music
MUSIC = "{4BD8D571-6D19-48D3-BE97-422220080E43}"


def package_version() -> str:
    try:
        return version("playback-capture")
    except PackageNotFoundError:
        return "unknown"


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="playback-capture",
        description="Record what a program plays on Windows, digitally, to FLAC.",
    )
    p.add_argument(
        "target",
        nargs="?",
        type=Path,
        help="a folder (the file gets a date-time name) or a file name; "
        "default: Music\\playback-capture",
    )
    who = p.add_mutually_exclusive_group()
    who.add_argument(
        "--app", metavar="NAME", help="record the program NAME (firefox, vlc.exe, ...)"
    )
    who.add_argument("--pid", type=int, help="record the process PID and its children")
    who.add_argument(
        "--all", action="store_true", help="record everything on the default output device"
    )
    p.add_argument("--wav", action="store_true", help="also write a 16-bit WAV beside the FLAC")
    p.add_argument(
        "--silence", type=float, default=5.0, help="stop after this many seconds of silence (5)"
    )
    p.add_argument(
        "--gap-stop",
        type=float,
        nargs="?",
        const=0.25,
        metavar="SECONDS",
        help="stop at a run of digital silence this long (off; 0.25 when given without a value)",
    )
    p.add_argument("--length", type=float, help="stop this many seconds after the first sound")
    p.add_argument("--max", type=float, default=20.0, help="stop after this many minutes (20)")
    p.add_argument(
        "--wait", type=float, default=10.0, help="minutes to wait for the first sound (10)"
    )
    p.add_argument("--list", action="store_true", help="list the programs with sound and exit")
    p.add_argument("--lang", choices=sorted(TEXT), help="console language (default: system)")
    p.add_argument("--version", action="version", version=f"%(prog)s {package_version()}")
    return p


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    p = parser()
    args = p.parse_args(argv)
    for name in ("silence", "max", "wait", "length", "gap_stop"):
        value = getattr(args, name)
        if value is not None and value <= 0:
            p.error(f"--{name.replace('_', '-')} must be more than 0")
    args.lang = args.lang or system_lang()
    return args


def music_folder() -> Path:
    """The user's Music folder (wherever Windows has moved it), or ~/Music."""
    try:
        shell32 = ctypes.windll.shell32
        guid = ctypes.create_string_buffer(16)
        ctypes.oledll.ole32.CLSIDFromString(MUSIC, guid)
        found = ctypes.c_wchar_p()
        shell32.SHGetKnownFolderPath(guid, 0, None, ctypes.byref(found))
        try:
            return Path(found.value)
        finally:
            ctypes.windll.ole32.CoTaskMemFree(found)
    except (AttributeError, OSError, TypeError):
        return Path.home() / "Music"


def default_target() -> Path:
    return music_folder() / "playback-capture"


def safe_output() -> None:
    """Output that goes to a pipe or a file is written as UTF-8 rather than in the ANSI code page,
    which holds only some scripts (cp1252 has no Korean); a character a stream still cannot take
    is replaced, never raised. A console takes any text."""
    for stream in (sys.stdout, sys.stderr):
        if stream.isatty():
            stream.reconfigure(errors="replace")
        else:
            stream.reconfigure(encoding="utf-8", errors="replace")


def own_window() -> bool:
    """Whether this process (with its launcher, for a one-file exe) is alone in its console: a
    double-click or a drop on the exe. Then the window closes when the program ends, so it waits
    for a key first. Run from a terminal, the terminal's shell shares the console."""
    try:
        pids = (ctypes.c_uint32 * 16)()
        n = ctypes.windll.kernel32.GetConsoleProcessList(pids, 16)
    except AttributeError:
        return False
    return 0 < n <= 16 and set(pids[:n]) <= {os.getpid(), os.getppid()}
