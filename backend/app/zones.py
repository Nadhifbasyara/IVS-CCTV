"""Aturan bentuk zona. Titik bernilai 0-1 terhadap gambar video.

Pintu punya arah: dari titik pertama ke titik kedua, sisi kanan adalah "masuk".
"""

import math
from itertools import combinations

from app.models import ZoneKind

Point = tuple[float, float]

MIN_POINTS, MAX_POINTS = 3, 20
MIN_SIDE = 0.005
MIN_DOOR = 0.02
MIN_AREA = 0.0005
EPSILON = 1e-9


def check_shape(kind: ZoneKind, points: list[Point]) -> None:
    """Melempar ValueError dengan pesan untuk pengguna jika bentuknya tidak bisa dipakai."""
    if kind is ZoneKind.door:
        if len(points) != 2:
            raise ValueError("Pintu harus berupa garis dengan 2 titik")
        if math.dist(*points) < MIN_DOOR:
            raise ValueError("Ada titik yang terlalu berdekatan")
        return
    if not MIN_POINTS <= len(points) <= MAX_POINTS:
        raise ValueError(f"Area harus memiliki {MIN_POINTS} sampai {MAX_POINTS} titik")
    sides = list(zip(points, [*points[1:], points[0]], strict=True))
    if any(math.dist(*side) < MIN_SIDE for side in sides):
        raise ValueError("Ada titik yang terlalu berdekatan")
    for (i, first), (j, second) in combinations(enumerate(sides), 2):
        adjacent = j - i in (1, len(sides) - 1)
        if not adjacent and _touch(first, second):
            raise ValueError("Garis area tidak boleh saling memotong")
    if abs(sum(ax * by - bx * ay for (ax, ay), (bx, by) in sides)) / 2 < MIN_AREA:
        raise ValueError("Area terlalu kecil")


def _side(a: Point, b: Point, p: Point) -> int:
    """1 jika p di kanan arah a ke b, -1 jika di kiri, 0 jika segaris."""
    cross = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    return 0 if abs(cross) < EPSILON else 1 if cross > 0 else -1


def _within(a: Point, b: Point, p: Point) -> bool:
    return all(min(a[i], b[i]) - EPSILON <= p[i] <= max(a[i], b[i]) + EPSILON for i in (0, 1))


def _touch(first: tuple[Point, Point], second: tuple[Point, Point]) -> bool:
    (a, b), (c, d) = first, second
    if _side(a, b, c) * _side(a, b, d) < 0 and _side(c, d, a) * _side(c, d, b) < 0:
        return True
    return any(
        _side(*line, p) == 0 and _within(*line, p) for line, p in ((first, c), (first, d), (second, a), (second, b))
    )
