import numpy as np
import pytest

from ivs_engine.packet import Box
from ivs_engine.similarity import compare, overlap

X, Y = np.array([1.0, 0.0]), np.array([0.6, 0.8])


def test_pairs():
    looks = {1: [(0, X), (5_000, X), (12_000, Y)], 2: [(0, Y)], 3: [(0, X)]}
    same, different = compare(looks, {frozenset((1, 2))})
    # Selisih 5 dan 7 detik terlalu dekat. Orang 3 tidak pernah terlihat bersama yang lain.
    assert same == pytest.approx([0.6])
    assert different == pytest.approx([0.6, 0.6, 1.0])


def test_overlap():
    box = Box(0.1, 0.1, 0.2, 0.2, 1)
    assert overlap(box, box) == pytest.approx(1)
    assert overlap(box, Box(0.2, 0.1, 0.2, 0.2, 1)) == pytest.approx(1 / 3)
    assert overlap(box, Box(0.5, 0.5, 0.2, 0.2, 1)) == 0
