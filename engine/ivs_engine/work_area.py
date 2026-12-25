"""Status area kerja dari kotak orang. Tanpa database, supaya aturannya mudah diuji.

"Tidak diketahui" tidak menghasilkan periode, jadi terlihat sebagai celah.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

from ivs_engine.packet import Box

GAP_MS = 5_000

Points = Sequence[tuple[float, float]]


@dataclass(frozen=True)
class ZoneConfig:
    id: int
    points: tuple[tuple[float, float], ...]
    empty_after_ms: int


@dataclass(frozen=True)
class Period:
    zone_id: int
    status: str
    started_ms: int
    # Akhir status yang sudah pasti: orang terakhir terlihat, atau frame terakhir yang kosong.
    until_ms: int
    observed_ms: int


def inside(points: Points, x: float, y: float) -> bool:
    """Menghitung berapa sisi yang dilewati garis mendatar ke kanan dari titik itu."""
    result = False
    for (ax, ay), (bx, by) in zip(points, [*points[1:], points[0]]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            result = not result
    return result


class WorkArea:
    def __init__(self, zone_id: int, points: Points, empty_after_ms: int) -> None:
        self.zone_id = zone_id
        self.points = points
        self.empty_after_ms = empty_after_ms
        self._first_ms = 0
        self._last_ms: int | None = None
        self._period: Period | None = None

    def update(self, t_ms: int, boxes: Iterable[Box]) -> list[Period]:
        """Periode yang berubah karena frame ini, dari yang lama."""
        if self._last_ms is not None and t_ms <= self._last_ms:
            return []
        if self._last_ms is None or t_ms - self._last_ms > GAP_MS:
            self._first_ms, self._period = t_ms, None
        self._last_ms = t_ms
        if any(inside(self.points, box.x + box.w / 2, box.y + box.h) for box in boxes):
            return self._occupied(t_ms)
        return self._nobody(t_ms)

    def _occupied(self, t_ms: int) -> list[Period]:
        before = self._period
        if before is not None and before.status == "occupied":
            self._period = replace(before, until_ms=t_ms, observed_ms=t_ms)
            return [self._period]
        self._period = Period(self.zone_id, "occupied", t_ms, t_ms, t_ms)
        if before is None:
            return [self._period]
        return [replace(before, until_ms=t_ms, observed_ms=t_ms), self._period]

    def _nobody(self, t_ms: int) -> list[Period]:
        before = self._period
        if before is not None and before.status == "empty":
            self._period = replace(before, until_ms=t_ms, observed_ms=t_ms)
            return [self._period]
        changed = []
        if before is not None:
            self._period = replace(before, observed_ms=t_ms)
            changed.append(self._period)
        since = self._first_ms if before is None else before.until_ms
        if t_ms - since >= self.empty_after_ms:
            self._period = Period(self.zone_id, "empty", since, t_ms, t_ms)
            changed.append(self._period)
        return changed


class AreaTracker:
    """Semua area kerja, dikelompokkan per aliran kamera."""

    def __init__(self) -> None:
        self._areas: dict[str, dict[int, WorkArea]] = {}

    def apply(self, zones: Mapping[str, Iterable[ZoneConfig]]) -> None:
        """Area yang titiknya tidak berubah meneruskan hitungannya."""
        areas: dict[str, dict[int, WorkArea]] = {}
        for path, configs in zones.items():
            known = self._areas.get(path, {})
            areas[path] = {}
            for config in configs:
                area = known.get(config.id)
                if area is None or area.points != config.points:
                    area = WorkArea(config.id, config.points, config.empty_after_ms)
                area.empty_after_ms = config.empty_after_ms
                areas[path][config.id] = area
        # Diganti sekaligus, karena thread kamera membacanya bersamaan.
        self._areas = areas

    def update(self, path: str, t_ms: int, boxes: Sequence[Box]) -> list[Period]:
        return [period for area in self._areas.get(path, {}).values() for period in area.update(t_ms, boxes)]
