"""The lightweight model must give the same beats as the original PyTorch one."""

import numpy as np
import pytest

from beatreel import beats


def test_silence_has_no_beats():
    found, downs = beats.detect(np.zeros(22050 * 5, np.float32), 22050)
    assert len(found) == 0 and len(downs) == 0


def test_same_as_original(beat):
    inference = pytest.importorskip("beat_this.inference")
    y, _ = beat
    expected = inference.Audio2Beats("final0", "cpu")(y, 44100)
    ours = beats.detect(y, 44100)
    for a, b in zip(ours, expected):
        assert len(a) == len(b)
        assert np.abs(a - b).max() <= 0.021
