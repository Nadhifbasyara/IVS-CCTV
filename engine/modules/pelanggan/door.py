"""Orang yang melewati garis pintu."""

import math
from dataclasses import dataclass, replace

from ivs_engine.modules import Frame, Track
from ivs_engine.records import Crossing
from ivs_engine.work_area import GAP_MS, ZoneConfig

# Sedekat ini dari garis, sisinya belum pasti. Kotak orang yang diam pun selalu bergoyang.
MARGIN = 0.01
# Selama ini di seberang garis baru dihitung lewat. Goyangan kotak bisa lebih besar dari MARGIN.
HOLD_MS = 800

Point = tuple[float, float]


@dataclass
class _Switch:
    """Sudah di seberang, tetapi belum cukup lama."""

    at_ms: int
    foot: Point
    person: int | None
    returning: bool


@dataclass
class _Side:
    """Tempat terakhir yang sisinya pasti."""

    right: bool
    foot: Point
    seen_ms: int
    switch: _Switch | None = None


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
        # Lintasan yang orangnya belum dikenali, per ID pelacakan.
        self._unknown: dict[int, list[Crossing]] = {}

    def update(self, frame: Frame) -> list[Crossing]:
        t_ms = frame.t_ms
        if self._last_ms is not None and t_ms <= self._last_ms:
            return []
        self._last_ms = t_ms
        crossings = []
        # Setelah lama tidak terlihat, jalan yang ditempuh orang itu tidak diketahui.
        for id in [id for id, side in self._sides.items() if t_ms - side.seen_ms > GAP_MS]:
            crossings += self._settle(id, self._sides.pop(id))
            self._unknown.pop(id, None)
        for track in frame.tracks:
            distance = _cross(self._a, self._b, track.foot) / self._length
            certain, right = abs(distance) > MARGIN, distance > 0
            side = self._sides.get(track.id)
            if side is None:
                if certain:
                    self._sides[track.id] = _Side(right, track.foot, t_ms)
                continue
            side.seen_ms = t_ms
            if not certain:
                side.switch = None
            elif right == side.right:
                side.foot, side.switch = track.foot, None
            elif side.switch is None:
                side.switch = _Switch(t_ms, track.foot, track.person, track.returning)
            else:
                side.switch.person, side.switch.returning = track.person, track.returning
        # Termasuk yang sudah tidak terlihat: orang sering hilang dari gambar tepat setelah pintu.
        for id, side in self._sides.items():
            if side.switch is not None and t_ms - side.switch.at_ms >= HOLD_MS:
                crossings += self._settle(id, side)
        for track in frame.tracks:
            if track.person is not None:
                crossings += self._complete(track)
        return crossings

    def _complete(self, track: Track) -> list[Crossing]:
        """Catatan yang sama, sekarang dengan nomor orangnya."""
        completed, returning = [], track.returning
        for crossing in self._unknown.pop(track.id, ()):
            completed.append(replace(crossing, person=track.person, returning=returning))
            returning = returning or crossing.direction == "in"
        return completed

    def _settle(self, track_id: int, side: _Side) -> list[Crossing]:
        """Sisi yang baru menjadi pasti. Waktunya tetap saat garis dilewati."""
        switch = side.switch
        if switch is None:
            return []
        passed = self._passes(side.foot, switch.foot)
        side.right, side.foot, side.switch = not side.right, switch.foot, None
        if not passed:
            return []
        direction = "in" if side.right else "out"
        crossing = Crossing(self._zone_id, track_id, switch.at_ms, direction, switch.person, switch.returning)
        if crossing.person is None:
            self._unknown.setdefault(track_id, []).append(crossing)
        return [crossing]

    def _passes(self, start: Point, end: Point) -> bool:
        """Kedua titik sudah pasti berseberangan, jadi cukup diperiksa bahwa jalurnya melewati
        garis pintu, bukan perpanjangannya."""
        return _cross(start, end, self._a) * _cross(start, end, self._b) <= 0
