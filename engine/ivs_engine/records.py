"""Catatan yang dihasilkan modul, dan perintah untuk menyimpannya.

Setiap perintah menulis nilai akhir, bukan menambah, jadi aman diulang.
"""

from dataclasses import dataclass, fields, replace
from datetime import UTC, datetime
from operator import index
from typing import ClassVar

from psycopg.types.json import Jsonb


def _time(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, UTC)


@dataclass(frozen=True)
class Period:
    """Area kerja terisi atau kosong."""

    zone_id: int
    status: str
    started_ms: int
    # Akhir status yang sudah pasti: orang terakhir terlihat, atau frame terakhir yang kosong.
    until_ms: int
    observed_ms: int

    # Statusnya ikut diganti: orang yang terlihat satu frame saja menghasilkan periode terisi tanpa
    # panjang, dan periode kosong sesudahnya mulai di waktu yang sama.
    SAVE: ClassVar[str] = """
        INSERT INTO work_area_periods (zone_id, status, source, started_at, until_at, observed_at)
        VALUES (%(zone_id)s, %(status)s, %(source)s, %(started_at)s, %(until_at)s, %(observed_at)s)
        ON CONFLICT (zone_id, started_at) DO UPDATE
        SET status = EXCLUDED.status, until_at = EXCLUDED.until_at, observed_at = EXCLUDED.observed_at
    """

    @property
    def owner(self) -> tuple[str, int]:
        return "zona", self.zone_id

    @property
    def key(self) -> tuple:
        return "period", self.zone_id, self.started_ms

    def row(self) -> dict[str, object]:
        return {
            "zone_id": self.zone_id,
            "status": self.status,
            "started_at": _time(self.started_ms),
            "until_at": _time(self.until_ms),
            "observed_at": _time(self.observed_ms),
        }


@dataclass(frozen=True)
class Visit:
    """Rombongan di meja (`person` = 0), atau satu orang di antrean."""

    zone_id: int
    person: int
    started_ms: int
    # Orang terakhir terlihat.
    until_ms: int
    # Frame terakhir yang diperiksa.
    observed_ms: int
    # "open", "done", atau "incomplete".
    state: str

    SAVE: ClassVar[str] = """
        INSERT INTO zone_visits (zone_id, person, source, started_at, until_at, observed_at, state)
        VALUES (%(zone_id)s, %(person)s, %(source)s, %(started_at)s, %(until_at)s, %(observed_at)s, %(state)s)
        ON CONFLICT (zone_id, started_at, person) DO UPDATE
        SET until_at = EXCLUDED.until_at, observed_at = EXCLUDED.observed_at, state = EXCLUDED.state
    """

    @property
    def owner(self) -> tuple[str, int]:
        return "zona", self.zone_id

    @property
    def key(self) -> tuple:
        return "visit", self.zone_id, self.started_ms, self.person

    def row(self) -> dict[str, object]:
        return {
            "zone_id": self.zone_id,
            "person": self.person,
            "started_at": _time(self.started_ms),
            "until_at": _time(self.until_ms),
            "observed_at": _time(self.observed_ms),
            "state": self.state,
        }


@dataclass(frozen=True)
class Crossing:
    """Satu orang melewati garis pintu."""

    zone_id: int
    track_id: int
    at_ms: int
    # "in" atau "out".
    direction: str
    # Nomor dari Re-ID. Dilengkapi belakangan pada catatan yang sama.
    person: int | None = None
    returning: bool = False

    SAVE: ClassVar[str] = """
        INSERT INTO door_crossings (zone_id, track_id, source, at, direction, person, "returning")
        VALUES (%(zone_id)s, %(track_id)s, %(source)s, %(at)s, %(direction)s, %(person)s, %(returning)s)
        ON CONFLICT (zone_id, at, track_id) DO UPDATE
        SET direction = EXCLUDED.direction, person = EXCLUDED.person, "returning" = EXCLUDED."returning"
    """

    @property
    def owner(self) -> tuple[str, int]:
        return "zona", self.zone_id

    @property
    def key(self) -> tuple:
        return "crossing", self.zone_id, self.at_ms, self.track_id

    def row(self) -> dict[str, object]:
        return {
            "zone_id": self.zone_id,
            "track_id": self.track_id,
            "at": _time(self.at_ms),
            "direction": self.direction,
            "person": self.person,
            "returning": self.returning,
        }


@dataclass(frozen=True)
class CameraHourRow:
    """Lama kamera teramati dalam satu jam, dan lama orang berada di tiap kotak gambarnya."""

    hour_ms: int
    # Berbeda setiap kali mesin dijalankan.
    run: str
    observed_seconds: float
    cells: tuple[float, ...]
    # Frame terakhir yang diperiksa.
    observed_ms: int
    # Diisi kode inti, karena modul tidak tahu kameranya.
    camera_id: int = 0

    SAVE: ClassVar[str] = """
        INSERT INTO camera_hours (camera_id, source, hour, run, observed_seconds, observed_at, cells)
        VALUES (%(camera_id)s, %(source)s, %(hour)s, %(run)s, %(observed_seconds)s, %(observed_at)s, %(cells)s)
        ON CONFLICT (camera_id, hour, run) DO UPDATE
        SET observed_seconds = EXCLUDED.observed_seconds, observed_at = EXCLUDED.observed_at,
            cells = EXCLUDED.cells
    """

    @property
    def owner(self) -> tuple[str, int]:
        return "kamera", self.camera_id

    @property
    def key(self) -> tuple:
        return "hour", self.camera_id, self.hour_ms, self.run

    def row(self) -> dict[str, object]:
        return {
            "camera_id": self.camera_id,
            "hour": _time(self.hour_ms),
            "run": self.run,
            "observed_seconds": self.observed_seconds,
            "observed_at": _time(self.observed_ms),
            "cells": Jsonb(list(self.cells)),
        }


Record = Period | Visit | Crossing | CameraHourRow


def _text(value: object) -> str:
    if not isinstance(value, str):
        raise TypeError(f"harus teks, bukan {type(value).__name__}")
    return str(value)


_PLAIN = {
    int: lambda value: int(index(value)),
    int | None: lambda value: None if value is None else int(index(value)),
    float: float,
    bool: bool,
    str: _text,
    tuple[float, ...]: lambda values: tuple(map(float, values)),
}


def plain(record: Record) -> Record:
    """Isi catatan sebagai tipe Python biasa, karena modul bisa menghasilkan angka numpy.

    Nilai yang tipenya salah ditolak di sini, sebelum masuk antrean yang dipakai semua kamera."""
    return replace(record, **{f.name: _PLAIN[f.type](getattr(record, f.name)) for f in fields(record)})
