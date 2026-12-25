"""Il flusso completo di analisi, con memoria su disco delle parti lente."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

from . import beats as beat_model
from . import features, grid, highlights


@dataclass
class Analysis:
    grid: grid.Grid
    features: features.BarFeatures

    @property
    def end_bar(self) -> int:
        """Prima barra dopo la fine della musica (il silenzio in coda non conta)."""
        return highlights.music_end(self.features.loudness)

    def pick(self, bars: int = 8, count: int = 5) -> list[highlights.Highlight]:
        return highlights.pick(self.grid, self.features, bars, count)


def analyze(wav: str | Path, bpm: float | None = None, progress=None, force_bpm: bool = False) -> Analysis:
    wav = Path(wav)
    y, sr = sf.read(wav, dtype="float32", always_2d=True)
    y = y.mean(axis=1)
    cache = wav.with_name("beats.npz")
    if cache.exists() and cache.stat().st_mtime >= wav.stat().st_mtime:
        saved = np.load(cache)
        beats, downbeats = saved["b"], saved["d"]
    else:
        beats, downbeats = beat_model.detect(y, sr, progress)
        np.savez(cache, b=beats, d=downbeats)
    g = grid.build_grid(y, sr, beats, downbeats, bpm, force_bpm)
    return Analysis(g, features.compute(y, sr, g))
