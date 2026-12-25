"""Battute e "uno" con il modello beat-this, eseguito da ONNX Runtime.

Riproduce in numpy il percorso di beat_this.inference.Audio2Beats: spettrogramma,
finestre da 30 secondi, picchi. tests/test_beats.py lo confronta con l'originale.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import librosa
import numpy as np
import onnxruntime as ort
import soxr
from scipy.ndimage import maximum_filter1d

MODEL = Path(__file__).parent / "assets" / "beat_this.onnx"
RATE, N_FFT, HOP, FPS = 22050, 1024, 441, 50
CHUNK, BORDER = 1500, 6


@lru_cache(maxsize=1)
def _session() -> ort.InferenceSession:
    options = ort.SessionOptions()
    options.intra_op_num_threads = max(1, min(8, (os.cpu_count() or 4) - 1))
    options.log_severity_level = 3
    return ort.InferenceSession(str(MODEL), options, providers=["CPUExecutionProvider"])


@lru_cache(maxsize=1)
def _mel_filters() -> np.ndarray:
    return librosa.filters.mel(sr=RATE, n_fft=N_FFT, n_mels=128, fmin=30, fmax=11000, htk=False, norm=None)


def log_mel(y: np.ndarray, sr: int) -> np.ndarray:
    if sr != RATE:
        y = soxr.resample(y, sr, RATE)
    spec = np.abs(librosa.stft(y.astype(np.float32), n_fft=N_FFT, hop_length=HOP, pad_mode="reflect"))
    return np.log1p(1000 * (_mel_filters() @ spec) / np.sqrt(N_FFT)).T.astype(np.float32)


def _frames(spect: np.ndarray, progress=None) -> tuple[np.ndarray, np.ndarray]:
    size = len(spect)
    starts = np.arange(-BORDER, size - BORDER, CHUNK - 2 * BORDER)
    if size > CHUNK - 2 * BORDER:
        starts[-1] = size - (CHUNK - BORDER)
    beat, downbeat = np.full(size, -1000.0, np.float32), np.full(size, -1000.0, np.float32)
    # dall'ultima alla prima: dove si sovrappongono vince la finestra precedente
    for done, start in enumerate(starts[::-1], 1):
        chunk = np.zeros((1, CHUNK, spect.shape[1]), np.float32)
        a, b = max(start, 0), min(start + CHUNK, size)
        chunk[0, a - start : b - start] = spect[a:b]
        out_beat, out_down = _session().run(None, {"spect": chunk})
        a, b = start + BORDER, min(start + CHUNK - BORDER, size)
        beat[a:b] = out_beat[0, a - start : b - start]
        downbeat[a:b] = out_down[0, a - start : b - start]
        if progress:
            progress(done / len(starts))
    return beat, downbeat


def _peaks(logits: np.ndarray) -> np.ndarray:
    peaks = np.flatnonzero((logits == maximum_filter1d(logits, 7, mode="constant", cval=-1000)) & (logits > 0))
    if not len(peaks):
        return np.empty(0)
    # picchi adiacenti: ne resta uno, al centro
    groups = np.split(peaks, np.flatnonzero(np.diff(peaks) > 1) + 1)
    return np.array([g.mean() for g in groups]) / FPS


def detect(y: np.ndarray, sr: int, progress=None) -> tuple[np.ndarray, np.ndarray]:
    """Audio mono -> (secondi delle battute, secondi degli "uno")."""
    beat_logits, down_logits = _frames(log_mel(y, sr), progress)
    beats, downs = _peaks(beat_logits), _peaks(down_logits)
    if len(beats) and len(downs):
        downs = np.unique(beats[np.argmin(np.abs(beats[None] - downs[:, None]), axis=1)])
    return beats, downs
