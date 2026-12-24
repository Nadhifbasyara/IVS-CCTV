import numpy as np

from ivs_engine.marker import find_red_square


def test_find_red_square():
    img = np.full((720, 1280, 3), 128, np.uint8)
    img[310:410, 640:740] = (255, 0, 0)
    b = find_red_square(img)
    assert abs(b.x - 0.5) < 0.005 and abs(b.w - 100 / 1280) < 0.005
    assert abs(b.y - 310 / 720) < 0.005 and abs(b.h - 100 / 720) < 0.005


def test_no_square():
    assert find_red_square(np.full((720, 1280, 3), 128, np.uint8)) is None


def test_few_red_pixels_are_noise():
    img = np.full((720, 1280, 3), 128, np.uint8)
    img[5:8, 5:8] = (255, 0, 0)
    assert find_red_square(img) is None
