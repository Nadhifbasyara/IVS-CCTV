"""Analitik pelanggan di satu kamera. Setiap zona dihitung sendiri-sendiri."""

import uuid
from collections.abc import Sequence

from ivs_engine.modules import Frame
from ivs_engine.records import Record
from ivs_engine.work_area import ZoneConfig

from .door import Door
from .heatmap import Heatmap
from .visits import QueueVisits, TableVisits

COUNTERS = {"door": Door, "table": TableVisits, "queue": QueueVisits}


class Analyzer:
    def __init__(self, zones: Sequence[ZoneConfig]) -> None:
        self._heatmap = Heatmap(uuid.uuid4().hex)
        self._counters: dict[int, tuple[ZoneConfig, Door | TableVisits | QueueVisits]] = {}
        self.set_zones(zones)

    def set_zones(self, zones: Sequence[ZoneConfig]) -> None:
        """Zona yang tidak berubah meneruskan hitungannya."""
        known = self._counters
        self._counters = {
            zone.id: known[zone.id]
            if zone.id in known and known[zone.id][0] == zone
            else (zone, COUNTERS[zone.kind](zone))
            for zone in zones
        }

    def update(self, frame: Frame) -> list[Record]:
        records: list[Record] = []
        for _zone, counter in self._counters.values():
            records += counter.update(frame)
        return records + self._heatmap.update(frame)

    def state(self) -> dict:
        return {}

    def restore(self, state: dict) -> None:
        pass
