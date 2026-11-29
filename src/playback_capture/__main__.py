"""Record what a program plays on Windows, digitally, to FLAC (and WAV on request)."""

import argparse
import msvcrt
import sys
import traceback
from datetime import datetime

from playback_capture.audio import LOW_PEAK_DBFS, save, target_path, trim
from playback_capture.cli import default_target, own_window, parse, safe_output
from playback_capture.ending import EndWatch
from playback_capture.programs import by_name, by_pid, with_sessions
from playback_capture.text import Say, system_lang


def clock(seconds: float) -> str:
    minutes, rest = divmod(seconds, 60)
    return f"{int(minutes)}:{rest:04.1f}"


def listed(say: Say) -> list[int]:
    """Print the programs with sound, numbered; returns their root PIDs in that order."""
    found = with_sessions()
    if not found:
        say.out("list_none")
        return []
    say.out("list_head")
    for n, (pid, name) in enumerate(found.items(), 1):
        print(f"  {n}. {name} (PID {pid})")
    return list(found)


def run(args: argparse.Namespace) -> None:

    say = Say(args.lang)
    if args.list:
        listed(say)
        return

    from playback_capture.recorder import AppSources, Limits, WholeOutput, record
    from playback_capture.volume import quiet_apps

    target = args.target or default_target()
    if not target.suffix:
        target.mkdir(parents=True, exist_ok=True)
    elif not target.parent.is_dir():
        raise SystemExit(say("no_folder", path=target.parent))
    flac = target_path(target, datetime.now())
    say.out("to", path=flac)
    if apps := quiet_apps():
        say.out("quiet", apps=", ".join(apps))

    choices = None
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
        choices = listed(say)
        sources = AppSources(with_sessions, say, say("none_sound"))
        say.out("pick")
    watch = EndWatch(sources.rate, args.length, args.gap_stop)
    limits = Limits(args.wait, args.silence, args.max)
    audio, reason = record(sources, watch, limits, choices)
    if reason:
        say.out("stopped", reason=reason)
    audio = trim(audio, sources.rate)
    if len(audio) == 0:
        raise SystemExit(say("nothing"))

    saved = save(audio, sources.rate, flac, args.wav)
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
        run(args)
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
