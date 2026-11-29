import numpy as np
import pytest

from playback_capture.ending import EndWatch

RATE = 48000
BLOCK = 4800


def tone(seconds: float, amp: float = 0.5) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    mono = amp * np.sin(2 * np.pi * 440 * t)
    return np.stack([mono, mono], axis=1).astype(np.float32)


def zeros(seconds: float) -> np.ndarray:
    return np.zeros((int(seconds * RATE), 2), np.float32)


def noise(seconds: float, dbfs: float) -> np.ndarray:
    rng = np.random.default_rng(0)
    amp = 10 ** (dbfs / 20)
    return (rng.uniform(-amp, amp, (int(seconds * RATE), 2))).astype(np.float32)


def two_tracks() -> np.ndarray:
    """A track, its fade tail near -73 dBFS, 0.37 s of exact zero, the next track."""
    return np.concatenate([zeros(0.3), tone(10), noise(0.3, -73), zeros(0.37), tone(5, 0.4)])


def run(watch: EndWatch, x: np.ndarray):
    for i in range(0, len(x), BLOCK):
        if stop := watch.feed(x[i : i + BLOCK]):
            return stop
    return None


def test_nothing_stops_by_default():
    assert run(EndWatch(RATE), two_tracks()) is None


def test_gap_stop_ends_inside_the_digital_silence():
    stop = run(EndWatch(RATE, gap=0.25), two_tracks())
    gap_start = int((0.3 + 10 + 0.3) * RATE)
    assert stop.rule == "gap"
    assert stop.end == gap_start + int(0.25 * RATE)


def test_fade_tails_and_short_zero_runs_do_not_stop():
    x = np.concatenate([tone(2), noise(3, -80), zeros(0.2), tone(2), noise(1, -85)])
    assert run(EndWatch(RATE, gap=0.25), x) is None


def test_zeros_before_the_first_sound_do_not_count():
    assert run(EndWatch(RATE, gap=0.25), np.concatenate([zeros(2), tone(1)])) is None


def test_a_gap_split_across_blocks_is_found():
    x = np.concatenate([tone(1.05), zeros(0.3), tone(1)])
    stop = run(EndWatch(RATE, gap=0.25), x)
    assert stop.rule == "gap" and stop.end == int(1.05 * RATE) + int(0.25 * RATE)


@pytest.mark.parametrize("lead", [0.0, 0.3, 2.0])
def test_length_counts_from_the_first_sound(lead):
    stop = run(EndWatch(RATE, length=4.0), np.concatenate([zeros(lead), tone(10)]))
    first = int(lead * RATE) + 1  # sin(0) is 0: the sound starts one sample later
    assert stop.rule == "length" and stop.end == first + 4 * RATE


def test_the_earlier_of_gap_and_length_wins():
    gap_first = run(EndWatch(RATE, length=30.0, gap=0.25), two_tracks())
    assert gap_first.rule == "gap"
    length_first = run(EndWatch(RATE, length=3.0, gap=0.25), two_tracks())
    assert length_first.rule == "length"
