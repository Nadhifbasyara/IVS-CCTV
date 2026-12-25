"""Status area kerja. Aturannya ada di ivs_engine/work_area.py."""

from collections.abc import Sequence

from ivs_engine.modules import Frame
from ivs_engine.records import Record
from ivs_engine.work_area import AreaTracker, ZoneConfig

# AreaTracker mengelompokkan area per kamera, sedangkan modul hanya mengurus satu kamera.
CAMERA = ""


class Analyzer:
    def __init__(self, zones: Sequence[ZoneConfig]) -> None:
        self._areas = AreaTracker()
        self.set_zones(zones)

    def set_zones(self, zones: Sequence[ZoneConfig]) -> None:
        self._areas.apply({CAMERA: zones})

    def update(self, frame: Frame) -> list[Record]:
        return self._areas.update(CAMERA, frame.t_ms, [track.box for track in frame.tracks])

    def state(self) -> dict:
        return {}

    def restore(self, state: dict) -> None:
        pass
