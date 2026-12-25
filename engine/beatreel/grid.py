"""Dalle battute trovate nell'audio a una griglia di barre a tempo costante.

I beat nascono in una DAW, quindi il tempo è fisso: basta trovare periodo, fase
e posizione dell'"uno". beat-this dà una stima ogni 20 ms, che poi si affina
sugli attacchi veri dell'audio.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, sosfilt

BEATS_PER_BAR = 4


@dataclass
class Grid:
    bpm: float
    first_bar: float  # secondi del primo "uno" (>= 0)
    duration: float
    downbeat_confidence: float  # 0..1, quanto beat-this è coerente sull'"uno"
    tempo_error_ms: float  # scarto mediano tra battute trovate e griglia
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
    """0..1: quanto le battute cadono tutte sulla stessa griglia a questo tempo."""
    bpm = np.atleast_1d(bpm)
    return np.abs(np.exp(2j * np.pi * np.outer(bpm / 60, beats)).mean(axis=1))


def _fit_tempo(beats: np.ndarray) -> float:
    """Il tempo su cui concordano più battute.

    Contarle in fila non basta: nelle pause il modello ne salta o ne inventa
    qualcuna, e l'errore si accumulerebbe fino alla fine del pezzo.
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
    # raffina con la mediana, meno sensibile alle battute sbagliate
    residual = (times - center * period / (2 * np.pi) + period / 2) % period - period / 2
    return float((center * period / (2 * np.pi) + np.median(residual)) % period)


def _refine_phase(y: np.ndarray, sr: int, phase: float, period: float, duration: float) -> float:
    """Sposta la griglia (max 40 ms) dove iniziano davvero i colpi."""
    # solo sopra i 2 kHz: le oscillazioni lente degli 808 sembrerebbero attacchi
    sharp = sosfilt(butter(4, 2000, "highpass", fs=sr, output="sos"), y)
    hop = max(1, sr // 1000)
    n = len(sharp) // hop
    energy = np.sqrt(np.mean(sharp[: n * hop].reshape(n, hop) ** 2, axis=1))
    energy = np.convolve(energy, np.ones(3) / 3, mode="same")
    log = 20 * np.log10(energy + 1e-3)
    rise = np.zeros(n)
    rise[2:-2] = np.clip(log[4:] - log[:-4], 0, 24)  # salita in 4 ms, centrata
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
        raise ValueError("Troppe poche battute riconosciute: serve il BPM e un pezzo più lungo.")

    fitted = _fit_tempo(beats)

    # il tempo dichiarato vince se spiega le battute (anche sentite a metà o doppio tempo)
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
    if declared_bpm and force:  # corretto a mano dall'utente: ha ragione lui
        fitted, declared_ok = declared_bpm, True
    if not declared_bpm and fitted < 85:
        # nella trap il modello sente il mezzo tempo (65 per un beat a 130)
        fitted *= 2
    if abs(fitted - round(fitted)) < 0.06:
        fitted = float(round(fitted))
    period = 60 / fitted

    phase = _circular_phase(beats, period)
    phase = _refine_phase(y, sr, phase, period, duration)
    error = np.abs((beats - phase + period / 2) % period - period / 2)

    # vota quale delle 4 battute è l'"uno"
    k = np.round((downbeats - phase) / period).astype(int) % BEATS_PER_BAR
    votes = np.bincount(k, minlength=BEATS_PER_BAR) if len(k) else np.array([1, 0, 0, 0])
    one = int(np.argmax(votes))
    bar = BEATS_PER_BAR * period
    first = (phase + one * period) % bar
    if first > bar - 0.06:  # "uno" un soffio prima dell'inizio del file
        first = max(0.0, first - bar)

    return Grid(
        bpm=fitted, first_bar=float(first), duration=duration,
        downbeat_confidence=float(votes[one] / max(1, votes.sum())),
        tempo_error_ms=float(np.median(error) * 1000),
        declared_bpm=declared_bpm, declared_ok=bool(declared_ok),
    )
