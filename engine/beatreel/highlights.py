"""Dà un punteggio a ogni finestra di N barre e sceglie i momenti migliori."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np

from .features import BarFeatures
from .grid import Grid

WEIGHTS = {"energy": 0.22, "bass": 0.13, "repetition": 0.25, "boundary": 0.15, "drop": 0.25}
# la musica si muove a gruppi di 8 barre: iniziare altrove suona "tagliato a metà"
ALIGNMENT = {0: 1.0, 4: 0.8, 2: 0.7, 6: 0.7}
ODD_BAR = 0.45
DIVERSITY = 0.6  # quanto pesa somigliare a un momento già scelto: due reel uguali non servono
QUIET_DB = 14


@dataclass
class Highlight:
    start_bar: int
    bars: int
    start: float
    end: float
    score: float
    parts: dict[str, float]
    reasons: list[str] = field(default_factory=list)
    opening_rule: bool = False  # aggiunto solo perché è l'apertura del pezzo

    def as_dict(self) -> dict:
        return asdict(self)


def _db(power: np.ndarray) -> np.ndarray:
    return 10 * np.log10(power + 1e-9)


def _window_mean(values: np.ndarray, n: int) -> np.ndarray:
    return np.convolve(values, np.ones(n) / n, mode="valid")


def _phrase_phase(f: BarFeatures) -> int:
    """A quale barra (0-7) cadono di solito i cambi di sezione."""
    strength = f.novelty.copy()
    totals = np.array([strength[p::8].mean() if len(strength[p::8]) else 0 for p in range(8)])
    totals[0] *= 1.25  # nel dubbio il pezzo parte dalla prima barra
    return int(np.argmax(totals))


def _window_similarity(similarity: np.ndarray, n: int) -> np.ndarray:
    """Somiglianza tra finestre: media lungo la diagonale delle barre corrispondenti."""
    count = len(similarity) - n + 1
    out = np.zeros((count, count))
    for lag in range(count):
        diagonal = _window_mean(np.diagonal(similarity, lag), n)
        idx = np.arange(len(diagonal))
        out[idx, idx + lag] = out[idx + lag, idx] = diagonal
    return out


def _music_end(loudness: np.ndarray) -> int:
    audible = np.flatnonzero(loudness > loudness.max() - 30)
    return int(audible[-1]) + 1 if len(audible) else len(loudness)


def score_windows(grid: Grid, f: BarFeatures, bars: int) -> tuple[np.ndarray, dict[str, np.ndarray], np.ndarray]:
    end = _music_end(f.loudness)
    if end < bars:
        raise ValueError(f"Il pezzo dura solo {end} barre: scegli una durata più corta.")
    loud, bass = f.loudness[:end], f.bass[:end]
    count = end - bars + 1

    def level(db: np.ndarray, span: float) -> np.ndarray:
        window = _db(_window_mean(10 ** (db / 10), bars))
        return np.clip(1 - (window.max() - window) / span, 0, 1)

    similarity = _window_similarity(f.similarity[:end, :end], bars)
    repetition = np.zeros(count)
    for s in range(count):
        far = similarity[s, np.abs(np.arange(count) - s) >= bars]
        repetition[s] = np.mean(np.sort(far)[-3:]) if len(far) else 0
    repetition = np.clip((repetition - 0.4) / 0.5, 0, 1)

    # drop: quanto salgono le prime 2 barre rispetto alle 2 prima (prima del file c'è silenzio)
    power = 10 ** (loud / 10)
    padded = np.concatenate([[1e-9, 1e-9], power])
    before = _db((padded[:-2] + padded[1:-1]) / 2)[:count]
    after = _db(np.array([power[s : s + 2].mean() for s in range(count)]))
    immediate = np.clip(1 - (loud.max() - after) / 10, 0, 1)
    drop = np.clip((after - before) / 12, 0, 1) * immediate

    parts = {
        "energy": level(loud, 12), "bass": level(bass, 15), "repetition": repetition,
        "boundary": f.novelty[:count].copy(), "drop": drop,
    }
    parts["boundary"][0] = max(parts["boundary"][0], 0.6)  # l'inizio è sempre un inizio di sezione
    score = sum(WEIGHTS[k] * parts[k] for k in WEIGHTS)

    phase = _phrase_phase(f)
    factor = np.array([ALIGNMENT.get((s - phase) % 8, ODD_BAR) for s in range(count)])

    # due o più barre vuote di fila, oppure un finale che sfuma
    quiet = loud < loud.max() - QUIET_DB
    hole = quiet & (np.r_[quiet[1:], False] | np.r_[False, quiet[:-1]])
    for s in range(count):
        factor[s] *= 1 - 0.6 * hole[s : s + bars].mean()
        # un cambio di sezione netto dentro la finestra, fuori dai gruppi di 8, spezza il discorso
        inside = [f.novelty[s + k] for k in range(2, bars - 1) if k % 8]
        factor[s] *= 1 - 0.35 * max(0.0, max(inside, default=0) - 0.5) / 0.5
        tail = loud[s + bars - 4 : s + bars]
        if len(tail) == 4 and np.all(np.diff(tail) < -0.5) and tail[0] - tail[-1] > 4:
            factor[s] *= 0.5
    return score * factor, parts, similarity


def _reasons(parts: dict[str, float], start_bar: int) -> list[str]:
    texts = []
    if start_bar == 0:
        texts.append("Apertura del pezzo")
    elif parts["drop"] > 0.45:
        texts.append("Parte su un drop")
    elif parts["boundary"] > 0.55:
        texts.append("Inizia una sezione nuova")
    if parts["repetition"] > 0.8:
        texts.append("tema principale")
    if parts["energy"] > 0.85 and parts["bass"] > 0.85:
        texts.append("piena energia e bassi forti")
    elif parts["energy"] < 0.4:
        texts.append("momento più calmo")
    if not texts:
        texts.append("Variazione rispetto agli altri momenti")
    texts[0] = texts[0][0].upper() + texts[0][1:]
    return texts


def pick(grid: Grid, f: BarFeatures, bars: int = 8, count: int = 5) -> list[Highlight]:
    score, parts, similarity = score_windows(grid, f, bars)

    chosen: list[int] = []
    while len(chosen) < count:
        best, best_value = None, 0.0
        for s in np.argsort(-score, kind="stable"):
            if any(abs(s - c) < bars for c in chosen):  # niente sovrapposizioni
                continue
            closest = max((similarity[s, c] for c in chosen), default=0)
            value = score[s] * (1 - DIVERSITY * np.clip((closest - 0.6) / 0.4, 0, 1))
            if value > best_value + 1e-3 or (best is not None and abs(value - best_value) <= 1e-3 and s < best):
                best, best_value = int(s), float(value)
        if best is None:
            break
        chosen.append(best)

    by_rule = 0 not in chosen and all(c >= bars for c in chosen[:-1])
    if by_rule and chosen:
        chosen[-1] = 0

    result = []
    for s in chosen:
        own = {k: round(float(v[s]), 3) for k, v in parts.items()}
        result.append(Highlight(
            start_bar=s, bars=bars, start=grid.time(s), end=grid.time(s + bars), score=round(float(score[s]), 3),
            parts=own, reasons=_reasons(own, s), opening_rule=by_rule and s == 0,
        ))
    return result
