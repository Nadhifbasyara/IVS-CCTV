"""Orang yang melewati garis pintu."""

import math
from dataclasses import dataclass

from ivs_engine.modules import Frame
from ivs_engine.records import Crossing
from ivs_engine.work_area import GAP_MS, ZoneConfig

# Sedekat ini dari garis, sisinya belum pasti. Kotak orang yang diam pun selalu bergoyang.
MARGIN = 0.01

Point = tuple[float, float]


@dataclass
class _Side:
    """Tempat terakhir yang sisinya pasti."""

    right: bool
    foot: Point
    seen_ms: int


def _cross(a: Point, b: Point, p: Point) -> float:
    """Positif jika p di kanan arah a ke b."""
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


class Door:
    def __init__(self, zone: ZoneConfig) -> None:
        self._zone_id = zone.id
        self._a, self._b = zone.points
        self._length = math.dist(self._a, self._b)
        self._last_ms: int | None = None
        self._sides: dict[int, _Side] = {}

    def update(self, frame: Frame) -> list[Crossing]:
        t_ms = frame.t_ms
        if self._last_ms is not None and t_ms <= self._last_ms:
            return []
        self._last_ms = t_ms
        # Setelah lama tidak terlihat, jalan yang ditempuh orang itu tidak diketahui.
        self._sides = {id: side for id, side in self._sides.items() if t_ms - side.seen_ms <= GAP_MS}
        crossings = []
        for track in frame.tracks:
            before = self._sides.get(track.id)
            if before is not None:
                before.seen_ms = t_ms
            distance = _cross(self._a, self._b, track.foot) / self._length
            if abs(distance) <= MARGIN:
                continue
            now = _Side(distance > 0, track.foot, t_ms)
            self._sides[track.id] = now
            if before is not None and before.right != now.right and self._passes(before.foot, now.foot):
                direction = "in" if now.right else "out"
                crossings.append(
                    Crossing(self._zone_id, track.id, t_ms, direction, track.person, track.returning)
                )
        return crossings

    def _passes(self, start: Point, end: Point) -> bool:
        """Kedua titik sudah pasti berseberangan, jadi cukup diperiksa bahwa jalurnya melewati
        garis pintu, bukan perpanjangannya."""
        return _cross(start, end, self._a) * _cross(start, end, self._b) <= 0
