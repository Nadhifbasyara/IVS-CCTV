"""Memuat modul analitik, menjalankannya, dan menahan kesalahannya.

Kontraknya dijelaskan di docs/kontrak-modul.md.
"""

import importlib
import json
import logging
import re
import sys
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from types import ModuleType
from typing import Protocol

import yaml

from ivs_engine.packet import Box
from ivs_engine.records import CameraHourRow, Record, plain
from ivs_engine.work_area import ZoneConfig

CONTRACT = "2.0"
ZONE_KINDS = {"door", "table", "queue", "work_area"}
LOG_SECONDS = 60

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Track:
    id: int
    box: Box
    # Dari Re-ID. Kosong selama belum dikenali.
    person: int | None
    returning: bool

    @property
    def foot(self) -> tuple[float, float]:
        return self.box.x + self.box.w / 2, self.box.y + self.box.h


@dataclass(frozen=True)
class Frame:
    t_ms: int
    tracks: tuple[Track, ...]


def numbered_boxes(tracks: Iterable[Track]) -> tuple[Box, ...]:
    """Kotak untuk website, beserta nomor orangnya."""
    return tuple(replace(track.box, person=track.person) for track in tracks)


class Analyzer(Protocol):
    def __init__(self, zones: Sequence[ZoneConfig]) -> None: ...
    def set_zones(self, zones: Sequence[ZoneConfig]) -> None: ...
    def update(self, frame: Frame) -> list[Record]: ...
    def state(self) -> dict: ...
    def restore(self, state: dict) -> None: ...


@dataclass(frozen=True)
class ModuleSpec:
    name: str
    version: str
    description: str
    zones: frozenset[str]
    analyzer: type[Analyzer]


def load_modules(root: Path) -> dict[str, ModuleSpec]:
    """Modul yang rusak dilewati supaya yang lain tetap jalan."""
    specs = {}
    for file in sorted(root.glob("*/module.yaml")):
        name = file.parent.name
        try:
            specs[name] = _load(file)
        except Exception as error:
            log.error("modul %s dilewati: %s: %s", name, type(error).__name__, error)
    return specs


def _load(file: Path) -> ModuleSpec:
    folder = file.parent
    data = yaml.safe_load(file.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("module.yaml kosong")
    if str(data.get("contract")) != CONTRACT:
        raise ValueError(f"contract harus {CONTRACT}")
    if data.get("name") != folder.name or not re.fullmatch(r"[a-z][a-z0-9_]*", folder.name):
        raise ValueError("name harus sama dengan nama folder: huruf kecil, angka, dan garis bawah")
    zones = frozenset(data.get("zones") or ())
    if not zones <= ZONE_KINDS:
        raise ValueError(f"jenis zona tidak dikenal: {', '.join(sorted(zones - ZONE_KINDS))}")
    return ModuleSpec(
        name=folder.name,
        version=str(data.get("version", "")),
        description=str(data.get("description", "")),
        zones=zones,
        analyzer=_import(folder).Analyzer,
    )


def _import(folder: Path) -> ModuleType:
    """Foldernya dijadikan paket, supaya analyzer.py bisa mengimpor file di sebelahnya."""
    package = f"ivs_module_{folder.name}"
    for known in [name for name in sys.modules if name == package or name.startswith(f"{package}.")]:
        del sys.modules[known]
    parent = ModuleType(package)
    parent.__path__ = [str(folder)]
    sys.modules[package] = parent
    return importlib.import_module(f"{package}.analyzer")


class ModuleRunner:
    """Modul yang menyala di satu kamera.

    `update` dipanggil dari thread kamera. `configure` boleh dari thread lain, dan berlaku
    mulai frame berikutnya, jadi modul sendiri tidak perlu aman terhadap thread.
    """

    def __init__(
        self,
        specs: Mapping[str, ModuleSpec],
        enabled: Iterable[str],
        zones: Iterable[ZoneConfig],
        camera_id: int = 0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._specs = specs
        self._camera_id = camera_id
        self._clock = clock
        self._running: dict[str, Analyzer] = {}
        self._logged: dict[str, float] = {}
        self._remembered: dict[str, dict] = {}
        self._applied: tuple[tuple[str, ...], tuple[ZoneConfig, ...]] | None = None
        self.configure(enabled, zones)

    def configure(self, enabled: Iterable[str], zones: Iterable[ZoneConfig]) -> None:
        self._wanted = tuple(enabled), tuple(zones)

    def names(self) -> tuple[str, ...]:
        return self._wanted[0]

    def state(self) -> dict[str, dict]:
        """Ingatan setiap modul. Dipanggil dari thread yang sama dengan `update`."""
        states = {}
        for name, analyzer in self._running.items():
            try:
                state = analyzer.state()
                json.dumps(state)
                if not isinstance(state, dict):
                    raise TypeError("ingatannya bukan dict")
            except Exception as error:
                self._failed(name, error)
            else:
                states[name] = state
        return states

    def restore(self, states: Mapping[str, dict]) -> None:
        """Dipanggil dari thread yang sama dengan `update`. Modul yang belum mulai menerimanya saat mulai."""
        self._remembered = dict(states)
        for name in self._running:
            self._give_back(name)

    def _give_back(self, name: str) -> None:
        state = self._remembered.pop(name, None)
        if state is not None:
            try:
                self._running[name].restore(state)
            except Exception as error:
                self._failed(name, error)

    def update(self, frame: Frame) -> list[Record]:
        wanted = self._wanted
        if wanted != self._applied:
            self._apply(*wanted)
            self._applied = wanted
        records: list[Record] = []
        for name, analyzer in self._running.items():
            try:
                found = list(analyzer.update(frame))
                if not all(isinstance(record, Record) for record in found):
                    raise TypeError("hasilnya bukan catatan")
                found = [plain(record) for record in found]
            except Exception as error:
                self._failed(name, error)
            else:
                records += found
        return [
            replace(record, camera_id=self._camera_id) if isinstance(record, CameraHourRow) else record
            for record in records
        ]

    def _apply(self, enabled: tuple[str, ...], zones: tuple[ZoneConfig, ...]) -> None:
        for name in self._running.keys() - set(enabled):
            del self._running[name]
        for name in enabled:
            spec = self._specs.get(name)
            if spec is None:
                log.warning("modul %s tidak ada", name)
                continue
            own = [zone for zone in zones if zone.kind in spec.zones]
            try:
                if name in self._running:
                    self._running[name].set_zones(own)
                else:
                    self._running[name] = spec.analyzer(own)
                    self._give_back(name)
            except Exception as error:
                self._failed(name, error)

    def _failed(self, name: str, error: Exception) -> None:
        now = self._clock()
        if name not in self._logged or now - self._logged[name] >= LOG_SECONDS:
            self._logged[name] = now
            log.error("modul %s gagal di kamera %d", name, self._camera_id, exc_info=error)
