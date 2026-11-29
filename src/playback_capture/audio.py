"""Level checks, trimming, file names and writing; no device access, so it can be tested anywhere."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np
import soundfile as sf

SOUND_DBFS = -50.0
EDGE_DBFS = -70.0
LOW_PEAK_DBFS = -3.0


def db_to_amp(db: float) -> float:
    return 10 ** (db / 20)


def peak_dbfs(x: np.ndarray) -> float:
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    return 20 * np.log10(peak) if peak > 0 else float("-inf")


def is_sound(block: np.ndarray) -> bool:
    return block.size > 0 and float(np.max(np.abs(block))) > db_to_amp(SOUND_DBFS)


def trim(x: np.ndarray, rate: int, lead: float = 0.02, tail: float = 0.5) -> np.ndarray:
    """Cut the silence before the first and after the last sample above EDGE_DBFS, keeping `lead`
    and `tail` seconds around the sound."""
    loud = np.flatnonzero(np.max(np.abs(x), axis=1) > db_to_amp(EDGE_DBFS))
    if loud.size == 0:
        return x[:0]
    start = max(0, loud[0] - int(lead * rate))
    end = min(len(x), loud[-1] + 1 + int(tail * rate))
    return x[start:end]


def default_name(now: datetime) -> str:
    return f"recording-{now:%Y%m%d-%H%M%S}.flac"


def target_path(target: Path, now: datetime) -> Path:
    """The FLAC to write: a folder gets a date-time name inside it; a file name keeps its stem and
    takes the .flac suffix."""
    if target.is_dir() or not target.suffix:
        return target / default_name(now)
    return target.with_suffix(".flac")


def free_path(flac: Path, wav: bool) -> Path:
    """`flac`, or `<stem>-2.flac`, `<stem>-3.flac`, ... when it (or its WAV twin, if one is
    written) already exists: nothing is overwritten."""
    candidate, n = flac, 1
    while candidate.exists() or (wav and candidate.with_suffix(".wav").exists()):
        n += 1
        candidate = flac.with_name(f"{flac.stem}-{n}.flac")
    return candidate


@dataclass
class Saved:
    flac: Path
    wav: Path | None
    seconds: float
    peak_dbfs: float
    scaled: bool


def save(x: np.ndarray, rate: int, flac: Path, wav: bool = False, seed: int | None = None) -> Saved:
    """FLAC 24-bit always; with `wav` also a 16-bit WAV beside it, TPDF dithered. A recording over
    0 dBFS is scaled down as a whole to fit."""
    peak = float(np.max(np.abs(x)))
    scaled = peak > 1.0
    if scaled:
        x = x * (0.999 / peak)
    flac = free_path(flac, wav)
    flac.parent.mkdir(parents=True, exist_ok=True)
    sf.write(flac, x, rate, subtype="PCM_24")
    twin = None
    if wav:
        twin = flac.with_suffix(".wav")
        rng = np.random.default_rng(seed)
        lsb = 1 / 32768
        dither = (rng.random(x.shape) - rng.random(x.shape)) * lsb
        sf.write(twin, np.clip(x + dither, -1.0, 1.0 - lsb), rate, subtype="PCM_16")
    return Saved(flac, twin, len(x) / rate, peak_dbfs(np.array([peak])), scaled)
