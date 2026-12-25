import numpy as np
import pytest
from conftest import BAR, BPM, DROPS, OFFSET

from beatreel.analysis import analyze
from beatreel.highlights import score_windows


def test_grid_matches_known_beat(analyzed):
    g = analyzed.grid
    assert g.bpm == BPM
    true_bars = OFFSET + np.arange(g.n_bars) * BAR
    ours = np.array([g.time(i) for i in range(g.n_bars)])
    error = (ours - true_bars + BAR / 2) % BAR - BAR / 2
    assert np.abs(error).max() < 0.030


def test_grid_without_declared_bpm(beat):
    assert analyze(beat[1]).grid.bpm == pytest.approx(BPM, abs=0.1)


def test_wrong_declared_bpm_is_reported(beat):
    g = analyze(beat[1], 117).grid
    assert not g.declared_ok
    assert g.bpm == pytest.approx(BPM, abs=0.1)


def test_drop_is_among_the_best_two(analyzed):
    best = [round((h.start - OFFSET) / BAR) for h in analyzed.pick()[:2]]
    assert set(best) & set(DROPS), best


@pytest.mark.parametrize("bars", [4, 8, 12, 16])
def test_picks_are_whole_bars_and_do_not_overlap(analyzed, bars):
    picks = analyzed.pick(bars)
    assert picks
    for h in picks:
        assert h.end - h.start == pytest.approx(bars * BAR, abs=1e-6)
        assert h.end <= analyzed.grid.duration + 0.05
        assert h.reasons
    starts = sorted(h.start_bar for h in picks)
    assert all(b - a >= bars for a, b in zip(starts, starts[1:]))


def test_opening_is_always_offered(analyzed):
    assert any(h.start_bar == 0 for h in analyzed.pick())


def test_too_long_is_explained(analyzed):
    with pytest.raises(ValueError, match="durata più corta"):
        analyzed.pick(bars=400)


def test_best_two_are_not_the_same_music(analyzed):
    """Il beat ha due drop identici: non devono uscire entrambi come prime scelte."""
    first, second = analyzed.pick()[:2]
    _, _, similarity = score_windows(analyzed.grid, analyzed.features, 8)
    assert similarity[DROPS[0], DROPS[1]] > 0.9
    assert similarity[first.start_bar, second.start_bar] < 0.9
