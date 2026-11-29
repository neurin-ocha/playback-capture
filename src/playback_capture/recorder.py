"""Capture sources and the recording loop: wait for the first sound, keep that source, stop."""

import msvcrt
import queue
import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pyaudiowpatch as pyaudio
from comtypes import COMError

from playback_capture.app_loopback import AppLoopback, mix_rate
from playback_capture.audio import is_sound
from playback_capture.ending import EndWatch
from playback_capture.text import Say

BLOCK_SECONDS = 0.1
PREROLL_SECONDS = 1.0
POLL_SECONDS = 1.0


class Sources:
    """Capture sources feeding one queue of (key, float32 block or error)."""

    def __init__(self, rate: int, say: Say) -> None:
        self.rate, self.say = rate, say
        self.blocks: queue.Queue[tuple[object, np.ndarray | BaseException]] = queue.Queue()
        self.labels: dict[object, str] = {}
        self.only: object = None
        self._closers: dict[object, Callable[[], None]] = {}
        self._dropped: set[object] = set()

    def add(self, key: object, label: str, close: Callable[[], None]) -> None:
        self.labels[key], self._closers[key] = label, close

    def open(self, key: object) -> bool:
        return key in self._closers

    def poll(self) -> None:
        """Open the sources that appeared since the last call."""

    def drop(self, key: object) -> None:
        self._dropped.add(key)
        if close := self._closers.pop(key, None):
            close()

    def pick(self, key: object) -> None:
        """Record only `key` from now on."""
        self.only = key
        for other in [k for k in self._closers if k != key]:
            self._closers.pop(other)()

    def close(self) -> None:
        for close in self._closers.values():
            close()
        self._closers.clear()


class WholeOutput(Sources):
    """Everything Windows plays on the default output device (WASAPI loopback)."""

    def __init__(self, say: Say) -> None:
        pa = pyaudio.PyAudio()
        dev = pa.get_default_wasapi_loopback()
        rate, channels = int(dev["defaultSampleRate"]), dev["maxInputChannels"]
        super().__init__(rate, say)

        def on_block(data, frames, info, status):
            block = np.frombuffer(data, dtype=np.float32).reshape(-1, channels)[:, :2].copy()
            self.blocks.put(("all", block))
            return None, pyaudio.paContinue

        stream = pa.open(
            format=pyaudio.paFloat32,
            channels=channels,
            rate=rate,
            input=True,
            input_device_index=dev["index"],
            frames_per_buffer=int(rate * BLOCK_SECONDS),
            stream_callback=on_block,
        )

        def close() -> None:
            stream.stop_stream()
            stream.close()
            pa.terminate()

        self.add("all", f"{dev['name']} ({rate} Hz, {channels} ch)", close)
        say.out("device", label=self.labels["all"])


class AppSources(Sources):
    """One application-loopback capture per process tree that `find` returns as {pid: name}."""

    def __init__(self, find: Callable[[], dict[int, str]], say: Say, missing: str) -> None:
        super().__init__(mix_rate(), say)
        self._find = find
        self._missing = missing
        self._warned = False

    def poll(self) -> None:
        found = self._find()
        if self.only is not None:
            found = {k: v for k, v in found.items() if k == self.only}
        for gone in [pid for pid in self._closers if pid not in found]:
            self._closers.pop(gone)()
        if not found and not self._warned:
            print(self._missing, flush=True)
            self._warned = True
        for pid, name in found.items():
            if pid in self._closers or pid in self._dropped:
                continue
            label = f"{name} (PID {pid})"
            try:
                capture = AppLoopback(pid, self.rate, int(self.rate * BLOCK_SECONDS), self.blocks)
            except (OSError, COMError) as exc:
                self.say.out("cannot", label=label, exc=exc)
                self.say.out("needs")
                self._dropped.add(pid)
                continue
            self.add(pid, label, capture.close)
            self.say.out("program", label=label, rate=self.rate)


@dataclass
class Limits:
    wait_minutes: float
    silence: float
    max_minutes: float


def record(
    sources: Sources, watch: EndWatch, limits: Limits, choices: list[int] | None = None
) -> tuple[np.ndarray, str]:
    """Wait for sound from any source, then record that one until a stop; returns the audio and
    why it stopped. Before the first sound, a number and Enter pick one of `choices`; Enter alone
    (or after the start) stops."""
    say = sources.say
    prerolls: defaultdict[object, deque[np.ndarray]] = defaultdict(
        lambda: deque(maxlen=int(PREROLL_SECONDS / BLOCK_SECONDS))
    )
    kept: list[np.ndarray] = []
    opened = time.monotonic()
    next_poll = opened
    chosen: object = None
    started: float | None = None
    last_sound = 0.0
    end: int | None = None
    reason = ""
    typed = ""
    say.out("enter")
    try:
        while True:
            now = time.monotonic()
            if msvcrt.kbhit():
                ch = msvcrt.getwch()
                if ch in "\r\n":
                    if started is None and typed and choices:
                        n = int(typed)
                        typed = ""
                        print(flush=True)
                        if 1 <= n <= len(choices) and sources.open(choices[n - 1]):
                            sources.pick(choices[n - 1])
                            say.out("picked", label=sources.labels[choices[n - 1]])
                        else:
                            say.out("bad_pick", n=n)
                        continue
                    reason = "Enter"
                    break
                if started is None and choices and ch.isdigit():
                    typed += ch
                    print(ch, end="", flush=True)
            if started is None and now - opened > limits.wait_minutes * 60:
                say.out("waited", minutes=limits.wait_minutes)
                break
            if started is not None and now - last_sound > limits.silence:
                reason = say("r_silence", seconds=limits.silence)
                break
            if started is not None and now - started > limits.max_minutes * 60:
                reason = say("r_max", minutes=limits.max_minutes)
                break
            if started is None and now >= next_poll:
                sources.poll()
                next_poll = now + POLL_SECONDS
            try:
                key, block = sources.blocks.get(timeout=BLOCK_SECONDS)
            except queue.Empty:
                continue
            if (started is not None and key != chosen) or (
                sources.only is not None and key != sources.only
            ):
                continue
            if isinstance(block, BaseException):
                say.out("broken", label=sources.labels.get(key, key), exc=block)
                if started is not None:
                    reason = say("r_broken")
                    break
                sources.drop(key)
                continue
            if started is None:
                preroll = prerolls[key]
                preroll.append(block)
                if not is_sound(block):
                    continue
                chosen, started, last_sound = key, now, now
                kept.extend(preroll)
                prerolls.clear()
                sources.pick(key)
                say.out("recording", label=sources.labels[key])
                stop = watch.feed(np.concatenate(kept))
            else:
                kept.append(block)
                if is_sound(block):
                    last_sound = now
                stop = watch.feed(block)
            if stop:
                end = stop.end
                reason = (
                    say("r_gap", seconds=watch.gap)
                    if stop.rule == "gap"
                    else say("r_length", seconds=watch.length)
                )
                break
    except KeyboardInterrupt:
        reason = "Ctrl+C"
    finally:
        sources.close()
    audio = np.concatenate(kept) if kept else np.zeros((0, 2), np.float32)
    return audio[:end], reason
