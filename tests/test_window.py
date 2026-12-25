import pytest

from beatreel.main import window_shape


@pytest.mark.parametrize("width, height, maximized", [
    (1920, 1080, False),
    (1280, 720, True),  # common laptop: 1920x1080 at 150% scaling
    (1366, 768, True),
    (1470, 956, False),  # MacBook Air
])
def test_window_fits_the_screen(width, height, maximized):
    shape = window_shape(width, height)
    assert shape["maximized"] is maximized
    assert shape["height"] <= height - 80 and shape["width"] <= width - 40
