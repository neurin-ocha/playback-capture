"""Stops measured on the samples themselves: a run of digital silence, or a length from the first
sound."""

from dataclasses import dataclass

import numpy as np

from playback_capture.audio import EDGE_DBFS, db_to_amp

DIGITAL_SILENCE_DBFS = -90.0


@dataclass(frozen=True)
class Stop:
    rule: str  # "gap" or "length"
    end: int  # samples from the first sample fed


class EndWatch:
    """Fed the recording block by block from the preroll on; says where it should end.

    gap: once the sound has started, `gap` seconds of samples all below DIGITAL_SILENCE_DBFS end
    the recording inside that run. A player that leaves a moment of exact zero between tracks
    stops here; a fade-out (around -70 dBFS) is not digital silence.
    length: `length` seconds after the first sample above EDGE_DBFS.
    """

    def __init__(self, rate: int, length: float | None = None, gap: float | None = None) -> None:
        self.rate = rate
        self.length, self.gap = length, gap
        self.first: int | None = None
        self._pos = 0
        self._run = 0
        self._gap = int(gap * rate) if gap else 0
        self._digital = db_to_amp(DIGITAL_SILENCE_DBFS)
        self._edge = db_to_amp(EDGE_DBFS)

    def feed(self, block: np.ndarray) -> Stop | None:
        level = np.max(np.abs(block), axis=1) if block.size else np.zeros(0)
        offset = 0
        if self.first is None:
            loud = np.flatnonzero(level > self._edge)
            if loud.size == 0:
                self._pos += len(level)
                return None
            offset = int(loud[0])
            self.first = self._pos + offset
        stop = self._gap_stop(level[offset:], self._pos + offset) if self._gap else None
        self._pos += len(level)
        if self.length is not None:
            end = self.first + int(self.length * self.rate)
            if self._pos >= end and (stop is None or stop.end > end):
                stop = Stop("length", end)
        return stop

    def _gap_stop(self, level: np.ndarray, base: int) -> Stop | None:
        """Track the run of digital silence; `base` is the stream index of level[0]."""
        n = len(level)
        loud = np.flatnonzero(level >= self._digital)
        starts = np.concatenate([[0], loud + 1])
        lengths = np.concatenate([loud, [n]]) - starts
        carry = self._run
        lengths[0] += carry
        for k in np.flatnonzero(lengths >= self._gap):
            gap_start = base + int(starts[k]) - (carry if k == 0 else 0)
            return Stop("gap", gap_start + self._gap)
        self._run = int(lengths[-1])
        return None
