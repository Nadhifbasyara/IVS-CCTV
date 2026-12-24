"""Detektor kotak merah, pengganti DeepStream di laptop."""

import numpy as np

from ivs_engine.packet import Box

# Baris atau kolom dengan piksel merah lebih sedikit dari ini dianggap derau.
MIN_RED_PIXELS = 20


def find_red_square(rgb: np.ndarray) -> Box | None:
    red = (rgb[..., 0] > 180) & (rgb[..., 1] < 80) & (rgb[..., 2] < 80)
    columns = np.flatnonzero(red.sum(axis=0) >= MIN_RED_PIXELS)
    rows = np.flatnonzero(red.sum(axis=1) >= MIN_RED_PIXELS)
    if not columns.size or not rows.size:
        return None
    height, width = red.shape
    left, right = int(columns[0]), int(columns[-1]) + 1
    top, bottom = int(rows[0]), int(rows[-1]) + 1
    return Box(left / width, top / height, (right - left) / width, (bottom - top) / height, 1.0)
