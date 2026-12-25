import pytest

from beatreel.main import window_shape


@pytest.mark.parametrize("width, height, maximized", [
    (1920, 1080, False),
    (1280, 720, True),  # portatile comune: 1920x1080 ingrandito al 150%
    (1366, 768, True),
    (1470, 956, False),  # MacBook Air
])
def test_window_fits_the_screen(width, height, maximized):
    shape = window_shape(width, height)
    assert shape["maximized"] is maximized
    assert shape["height"] <= height - 80 and shape["width"] <= width - 40
