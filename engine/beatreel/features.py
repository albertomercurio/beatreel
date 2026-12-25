"""Per-bar measurements: how loud it is, how much bass it has, how similar it is to the rest."""

from __future__ import annotations

from dataclasses import dataclass

import librosa
import numpy as np
from scipy.signal import butter, sosfiltfilt

from .grid import Grid

SUBDIVISIONS = 16  # sixteenth notes: they keep the order of the notes inside the bar


@dataclass
class BarFeatures:
    loudness: np.ndarray  # dB
    bass: np.ndarray  # dB below 120 Hz
    onsets: np.ndarray  # onset density
    similarity: np.ndarray  # bars x bars, 0..1
    novelty: np.ndarray  # 0..1, how much the bar opens a new section


def _bar_rms_db(x: np.ndarray, sr: int, grid: Grid) -> np.ndarray:
    out = np.empty(grid.n_bars)
    for i in range(grid.n_bars):
        a, b = int(grid.time(i) * sr), int(grid.time(i + 1) * sr)
        out[i] = 10 * np.log10(np.mean(x[a:b] ** 2) + 1e-9)
    return out


def _bar_matrix(frames: np.ndarray, times: np.ndarray, grid: Grid) -> np.ndarray:
    """(dim, frames) -> (bars, SUBDIVISIONS, dim), averaging within each sixteenth."""
    edges = grid.first_bar + np.arange(grid.n_bars * SUBDIVISIONS + 1) * grid.bar / SUBDIVISIONS
    idx = np.clip(np.searchsorted(times, edges), 0, frames.shape[1] - 1)
    cells = [frames[:, a : max(b, a + 1)].mean(axis=1) for a, b in zip(idx[:-1], idx[1:])]
    return np.asarray(cells).reshape(grid.n_bars, SUBDIVISIONS, -1)


def _cosine(blocks: np.ndarray) -> np.ndarray:
    flat = blocks.reshape(len(blocks), -1)
    flat = flat / (np.linalg.norm(flat, axis=1, keepdims=True) + 1e-9)
    return np.clip(flat @ flat.T, 0, 1)


def _novelty(similarity: np.ndarray, half: int = 4) -> np.ndarray:
    """Foote's checkerboard kernel over the similarity matrix."""
    n = len(similarity)
    padded = np.pad(similarity, half, mode="edge")
    sign = np.r_[-np.ones(half), np.ones(half)]
    taper = np.exp(-0.5 * ((np.arange(2 * half) - half + 0.5) / (half * 0.6)) ** 2)
    kernel = np.outer(sign * taper, sign * taper)
    value = np.array([np.sum(padded[i : i + 2 * half, i : i + 2 * half] * kernel) for i in range(n)])
    value = np.maximum(0, value)
    peak = np.percentile(value, 98) if n else 0
    return np.clip(value / (peak + 1e-9), 0, 1)


def compute(y: np.ndarray, sr: int, grid: Grid) -> BarFeatures:
    low = sosfiltfilt(butter(4, 120, "lowpass", fs=sr, output="sos"), y).astype(np.float32)

    sr2 = 22050
    small = librosa.resample(y, orig_sr=sr, target_sr=sr2) if sr != sr2 else y
    hop = 512
    spec = np.abs(librosa.stft(small, n_fft=2048, hop_length=hop))
    times = librosa.frames_to_time(np.arange(spec.shape[1]), sr=sr2, hop_length=hop)
    chroma = librosa.feature.chroma_stft(S=spec**2, sr=sr2, tuning=0)
    mel = librosa.power_to_db(librosa.feature.melspectrogram(S=spec**2, sr=sr2, n_mels=32), top_db=60)
    mel = mel - mel.min()

    envelope = librosa.onset.onset_strength(S=librosa.power_to_db(spec**2, ref=np.max), sr=sr2)
    onsets = _bar_matrix(envelope[None, :], times, grid)[..., 0].mean(axis=1)

    # timbre and harmony together: the same theme with different drums stays similar, not identical
    mel_blocks = _bar_matrix(mel, times, grid)
    mel_blocks = mel_blocks - mel_blocks.mean(axis=(0, 1), keepdims=True)
    chroma_blocks = _bar_matrix(chroma, times, grid)
    chroma_blocks = chroma_blocks - chroma_blocks.mean(axis=2, keepdims=True)
    similarity = 0.5 * _cosine(mel_blocks) + 0.5 * _cosine(chroma_blocks)

    # for section changes what matters is the bar's average color, not its single notes
    color = _cosine(mel_blocks.mean(axis=1))
    return BarFeatures(
        loudness=_bar_rms_db(y, sr, grid), bass=_bar_rms_db(low, sr, grid), onsets=onsets,
        similarity=similarity, novelty=_novelty(color),
    )
