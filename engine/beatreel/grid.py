"""From the beats found in the audio to a constant-tempo grid of bars.

Beats are made in a DAW, so the tempo is fixed: all we need is period, phase and
downbeat position. beat-this is accurate to 20 ms, which is then refined on the
real onsets of the audio.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, sosfilt

BEATS_PER_BAR = 4


@dataclass
class Grid:
    bpm: float
    first_bar: float  # seconds of the first downbeat (>= 0)
    duration: float
    downbeat_confidence: float  # 0..1, how consistent beat-this is about the downbeat
    tempo_error_ms: float  # median gap between detected beats and grid
    declared_bpm: float | None = None
    declared_ok: bool = True

    @property
    def bar(self) -> float:
        return BEATS_PER_BAR * 60 / self.bpm

    @property
    def n_bars(self) -> int:
        return max(0, int((self.duration - self.first_bar) / self.bar + 0.02))

    def time(self, bar_index: float) -> float:
        return self.first_bar + bar_index * self.bar


def _agreement(beats: np.ndarray, bpm: float | np.ndarray) -> np.ndarray:
    """0..1: how well all the beats fall on one grid at this tempo."""
    bpm = np.atleast_1d(bpm)
    return np.abs(np.exp(2j * np.pi * np.outer(bpm / 60, beats)).mean(axis=1))


def _fit_tempo(beats: np.ndarray) -> float:
    """The tempo most beats agree on.

    Counting them in a row is not enough: during breaks the model skips or invents
    a few, and the error would add up until the end of the track.
    """
    rough = 60 / float(np.median(np.diff(beats)))
    scan = np.arange(rough * 0.92, rough * 1.08, 0.01)
    bpm = float(scan[np.argmax(_agreement(beats, scan))])
    period = 60 / bpm
    phase = _circular_phase(beats, period)
    k = np.round((beats - phase) / period)
    keep = np.abs(beats - phase - k * period) < 0.05
    if keep.sum() >= 8:
        period = float(np.polyfit(k[keep], beats[keep], 1)[0])
    return 60 / period


def _circular_phase(times: np.ndarray, period: float) -> float:
    angles = 2 * np.pi * times / period
    center = np.angle(np.mean(np.exp(1j * angles)))
    # refine with the median, less sensitive to wrong beats
    residual = (times - center * period / (2 * np.pi) + period / 2) % period - period / 2
    return float((center * period / (2 * np.pi) + np.median(residual)) % period)


def _refine_phase(y: np.ndarray, sr: int, phase: float, period: float, duration: float) -> float:
    """Shifts the grid (40 ms at most) to where the hits really start."""
    # above 2 kHz only: the slow 808 oscillations would look like onsets
    sharp = sosfilt(butter(4, 2000, "highpass", fs=sr, output="sos"), y)
    hop = max(1, sr // 1000)
    n = len(sharp) // hop
    energy = np.sqrt(np.mean(sharp[: n * hop].reshape(n, hop) ** 2, axis=1))
    energy = np.convolve(energy, np.ones(3) / 3, mode="same")
    log = 20 * np.log10(energy + 1e-3)
    rise = np.zeros(n)
    rise[2:-2] = np.clip(log[4:] - log[:-4], 0, 24)  # rise over 4 ms, centered
    times = np.arange(phase, duration, period)
    offsets = np.arange(-40, 41)
    score = np.array([
        np.mean(rise[np.clip(np.round(times * sr / hop).astype(int) + o, 0, len(rise) - 1)]) for o in offsets
    ])
    score = np.convolve(score, np.ones(3) / 3, mode="same")
    if score.max() < 1.3 * np.median(score):
        return phase
    return phase + offsets[int(np.argmax(score))] / 1000


def build_grid(
    y: np.ndarray, sr: int, beats: np.ndarray, downbeats: np.ndarray, declared_bpm: float | None = None,
    force: bool = False,
) -> Grid:
    duration = len(y) / sr
    if len(beats) < 8:
        raise ValueError("Too few beats detected: a longer track is needed.")

    fitted = _fit_tempo(beats)

    # the declared tempo wins if it explains the beats (even when heard at half or double time)
    declared_ok = True
    if declared_bpm:
        ratio = min((0.5, 1, 2), key=lambda r: abs(np.log(declared_bpm * r / fitted)))
        same = declared_bpm * ratio
        declared_ok = bool(
            abs(same / fitted - 1) < 0.02
            or (abs(same / fitted - 1) < 0.05 and _agreement(beats, same)[0] > 0.8 * _agreement(beats, fitted)[0])
        )
        if declared_ok:
            fitted = declared_bpm if abs(same - fitted) < 0.15 else fitted / ratio
    if declared_bpm and force:  # set by hand: the user is right
        fitted, declared_ok = declared_bpm, True
    if not declared_bpm and fitted < 85:
        # in trap the model hears half time (65 for a 130 BPM beat)
        fitted *= 2
    if abs(fitted - round(fitted)) < 0.06:
        fitted = float(round(fitted))
    period = 60 / fitted

    phase = _circular_phase(beats, period)
    phase = _refine_phase(y, sr, phase, period, duration)
    error = np.abs((beats - phase + period / 2) % period - period / 2)

    # vote on which of the 4 beats is the downbeat
    k = np.round((downbeats - phase) / period).astype(int) % BEATS_PER_BAR
    votes = np.bincount(k, minlength=BEATS_PER_BAR) if len(k) else np.array([1, 0, 0, 0])
    one = int(np.argmax(votes))
    bar = BEATS_PER_BAR * period
    first = (phase + one * period) % bar
    if first > bar - 0.06:  # downbeat just before the start of the file
        first = max(0.0, first - bar)

    return Grid(
        bpm=fitted, first_bar=float(first), duration=duration,
        downbeat_confidence=float(votes[one] / max(1, votes.sum())),
        tempo_error_ms=float(np.median(error) * 1000),
        declared_bpm=declared_bpm, declared_ok=bool(declared_ok),
    )
