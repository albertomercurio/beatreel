"""Un beat sintetico di cui conosciamo tempo, "uno" e drop. Nessuna musica vera nel repo."""

import numpy as np
import pytest
import soundfile as sf

SR = 44100
BPM = 140
OFFSET = 0.37  # silenzio prima della prima barra
BAR = 4 * 60 / BPM
#            intro  drop A  pausa  drop A  variazione  finale
SECTIONS = [("intro", 8), ("full", 8), ("break", 8), ("full", 8), ("other", 8), ("intro", 4)]
DROPS = (8, 24)


def _burst(freq, length, decay, rng=None):
    t = np.arange(int(length * SR)) / SR
    body = rng.standard_normal(len(t)) if rng is not None else np.sin(2 * np.pi * freq * t + 6 * np.exp(-t * 40))
    return body * np.exp(-t / decay)


def make_beat() -> np.ndarray:
    rng = np.random.default_rng(7)
    total = sum(n for _, n in SECTIONS)
    y = np.zeros(int((OFFSET + total * BAR + 1) * SR))

    def add(sound, bar, beat, gain):
        a = int(round((OFFSET + bar * BAR + beat * BAR / 4) * SR))
        y[a : a + len(sound)] += gain * sound[: len(y) - a]

    kick, snare = _burst(50, 0.45, 0.16), _burst(0, 0.18, 0.05, rng)
    hat = np.diff(_burst(0, 0.05, 0.012, rng), prepend=0)
    melodies = {"a": [220, 262, 330, 262, 220, 196, 220, 330], "b": [247, 294, 370, 440, 370, 294, 247, 185]}
    bar = 0
    for kind, length in SECTIONS:
        for i in range(bar, bar + length):
            melody = melodies["b" if kind == "other" else "a"]
            for k, freq in enumerate(melody):
                add(_burst(freq * (1 if i % 2 == 0 else 1.122), 0.3, 0.14), i, k / 2, 0.06)
            if kind in ("full", "other"):
                for beat in (0, 1.5, 2.5) if kind == "full" else (0, 0.75, 2.75):
                    add(kick, i, beat, 0.7)
                for beat in (1, 3):
                    add(snare, i, beat, 0.22)
                for k in range(8):
                    add(hat, i, k / 2, 0.12)
        bar += length
    return (y / np.abs(y).max() * 0.9).astype(np.float32)


@pytest.fixture(scope="session")
def beat(tmp_path_factory):
    y = make_beat()
    path = tmp_path_factory.mktemp("beat") / "audio.wav"
    sf.write(path, y, SR)
    return y, path


@pytest.fixture(scope="session")
def analyzed(beat):
    from beatreel.analysis import analyze

    return analyze(beat[1], BPM)
