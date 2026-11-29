"""Record what a program plays on Windows, digitally, to FLAC (and WAV on request)."""

import argparse
import msvcrt
import sys
import traceback
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from playback_capture.audio import LOW_PEAK_DBFS, default_name, save, target_path, trim
from playback_capture.cli import default_target, own_window, parse, safe_output
from playback_capture.dialog import save_dialog
from playback_capture.ending import EndWatch
from playback_capture.programs import by_name, by_pid, with_sessions
from playback_capture.text import Say, system_lang


def clock(seconds: float) -> str:
    minutes, rest = divmod(seconds, 60)
    return f"{int(minutes)}:{rest:04.1f}"


def listed(say: Say) -> None:
    """Print the programs with sound, by the name and PID that --app and --pid take."""
    found = with_sessions()
    if not found:
        say.out("list_none")
        return
    say.out("list_head")
    for pid, name in found.items():
        print(f"  {name} (PID {pid})")


class Cancelled(Exception):
    """The save window was closed without a name: nothing is recorded."""


def asks_where(args: argparse.Namespace, alone: bool) -> bool:
    """A double-click (the program alone in its window, no target) asks where to save. A file or
    folder dropped on the exe is a target, and a terminal uses the default folder."""
    return alone and args.target is None and not args.list


Ask = Callable[[Path, str], Path | None]


def default_folder(say: Say) -> Path:
    """Music\\playback-capture, made when missing; a folder the user names must already exist."""
    folder = default_target()
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError:
        raise SystemExit(say("no_folder", path=folder)) from None
    return folder


def run(args: argparse.Namespace, ask: Ask | None = None) -> None:
    """Record once. With `ask` (the save window), the file name is asked first; None from it
    raises Cancelled."""
    say = Say(args.lang)
    if args.list:
        listed(say)
        return

    now = datetime.now()
    if args.target is None:
        folder = default_folder(say)
        if not ask:
            target = folder
        elif (target := ask(folder / default_name(now), say("dialog"))) is None:
            raise Cancelled
    else:
        target = args.target
        folder = target if target.is_dir() or not target.suffix else target.parent
        if not folder.is_dir():
            raise SystemExit(say("no_folder", path=folder))
    flac = target_path(target, now)

    from playback_capture.recorder import AppSources, Limits, WholeOutput, record
    from playback_capture.volume import quiet_apps

    say.out("to", path=flac)
    if apps := quiet_apps():
        say.out("quiet", apps=", ".join(apps))

    if args.all:
        sources = WholeOutput(say)
        say.out("all")
        say.out("play")
    elif args.pid:
        sources = AppSources(by_pid(args.pid), say, say("none_pid", pid=args.pid))
        say.out("play")
    elif args.app:
        sources = AppSources(by_name(args.app), say, say("none_named", name=args.app))
        say.out("play")
    else:
        sources = AppSources(with_sessions, say, say("none_sound"), name_each=False)
        say.out("play_any")
    watch = EndWatch(sources.rate, args.length, args.gap_stop)
    limits = Limits(args.wait, args.silence, args.max)
    audio, reason = record(sources, watch, limits)
    if reason:
        say.out("stopped", reason=reason)
    audio = trim(audio, sources.rate)
    if len(audio) == 0:
        raise SystemExit(say("nothing"))

    try:
        saved = save(audio, sources.rate, flac, args.wav)
    except OSError:
        # save() makes the folder again if it went away while recording; this is when it cannot.
        if flac.parent.is_dir():
            raise
        raise SystemExit(say("no_folder", path=flac.parent)) from None
    say.out("saved", path=saved.flac)
    if saved.wav:
        say.out("saved", path=saved.wav)
    say.out("summary", length=clock(saved.seconds), peak=saved.peak_dbfs, rate=sources.rate)
    if saved.scaled:
        say.out("scaled")
    elif saved.peak_dbfs < LOW_PEAK_DBFS:
        say.out("low", limit=LOW_PEAK_DBFS)


def main() -> None:
    safe_output()
    alone = own_window()
    lang = system_lang()
    code = 0
    try:
        args = parse()
        lang = args.lang
        run(args, save_dialog if asks_where(args, alone) else None)
    except Cancelled:
        alone = False
    except SystemExit as exc:
        code = exc.code
        if isinstance(code, str):
            print(code, flush=True)
            code = 1
    except Exception:  # noqa: BLE001 - shown before the window waits for its key
        traceback.print_exc()
        code = 1
    finally:
        if alone:
            print(Say(lang)("key"), flush=True)
            msvcrt.getwch()
    sys.exit(code)


if __name__ == "__main__":
    main()
