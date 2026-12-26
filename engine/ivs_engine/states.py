"""Menyimpan ingatan Re-ID dan modul, supaya bertahan saat mesin dimulai ulang di hari yang sama."""

import logging
import threading
import time
from collections.abc import Callable
from datetime import UTC, date, datetime, time as Time, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

import psycopg
from psycopg.types.json import Jsonb

# Garis bawah di depan tidak boleh dipakai nama modul, jadi tidak akan bentrok.
REID = "_reid"
SAVE_MS = 30_000
RETRY_SECONDS = 10

LOAD = "SELECT state FROM module_states WHERE camera_id = %s AND module = %s AND day = %s"
SAVE = """
    INSERT INTO module_states (camera_id, module, day, state) VALUES (%s, %s, %s, %s)
    ON CONFLICT (camera_id, module) DO UPDATE SET day = EXCLUDED.day, state = EXCLUDED.state
"""

log = logging.getLogger(__name__)


def day_of(t_ms: int, timezone: str, starts_at: Time) -> date:
    """Hari buka toko. Sebelum `starts_at` masih termasuk hari sebelumnya, sama seperti di website."""
    local = datetime.fromtimestamp(t_ms / 1000, UTC).astimezone(ZoneInfo(timezone))
    return local.date() - timedelta(days=local.time() < starts_at)


class Store(Protocol):
    def load(self, camera: int, module: str, day: date) -> dict | None: ...
    def save(self, camera: int, module: str, day: date, state: dict) -> None: ...


class StateStore:
    """`connect` harus menghasilkan sambungan autocommit."""

    def __init__(self, connect: Callable[[], psycopg.Connection]) -> None:
        self._connect = connect

    def load(self, camera: int, module: str, day: date) -> dict | None:
        """None jika belum ada, atau isinya dari hari lain."""
        with self._connect() as connection:
            row = connection.execute(LOAD, (camera, module, day)).fetchone()
        return row[0] if row else None

    def save(self, camera: int, module: str, day: date, state: dict) -> None:
        with self._connect() as connection:
            connection.execute(SAVE, (camera, module, day, Jsonb(state)))


class Remembers(Protocol):
    def state(self) -> dict: ...
    def restore(self, state: dict) -> None: ...


class RemembersPeople(Remembers, Protocol):
    def new_day(self) -> None: ...


class Modules(Remembers, Protocol):
    def names(self) -> tuple[str, ...]: ...


class Memory:
    """Ingatan satu kamera. `ready` dan `keep` dari thread deteksi, `flush` dari thread lain."""

    def __init__(
        self,
        store: Store,
        camera: int,
        timezone: str,
        day_starts_at: Time,
        reid: RemembersPeople,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._store, self._camera, self._reid, self._clock = store, camera, reid, clock
        self._timezone, self._day_starts_at = timezone, day_starts_at
        self._day: date | None = None
        self._retry_at = 0.0
        self._kept_ms = 0
        self._lock = threading.Lock()
        self._pending: tuple[date, dict[str, dict]] | None = None

    def ready(self, t_ms: int, modules: Modules) -> bool:
        """False jika ingatan hari ini belum bisa dibaca. Sampai saat itu, orang tidak boleh diberi
        nomor, karena nomor yang sudah dipakai hari ini bisa terpakai lagi."""
        day = day_of(t_ms, self._timezone, self._day_starts_at)
        if self._day is not None and day <= self._day:
            return True
        if self._day is not None:
            self._day = day
            self._reid.new_day()
            # Langsung disimpan, supaya ciri orang kemarin ikut tertimpa.
            self._kept_ms = 0
            return True
        if self._clock() < self._retry_at:
            return False
        try:
            reid = self._store.load(self._camera, REID, day)
            states = {name: self._store.load(self._camera, name, day) for name in modules.names()}
        except psycopg.Error as error:
            log.warning("ingatan kamera %d belum terbaca (%s)", self._camera, type(error).__name__)
            self._retry_at = self._clock() + RETRY_SECONDS
            return False
        self._day, self._kept_ms = day, t_ms
        self._reid.restore(reid or {})
        modules.restore({name: state for name, state in states.items() if state})
        return True

    def keep(self, t_ms: int, modules: Modules, now: bool = False) -> None:
        """Disalin tiap 30 detik, lalu ditulis oleh `flush`."""
        if self._day is None or (not now and t_ms - self._kept_ms < SAVE_MS):
            return
        self._kept_ms = t_ms
        states = {name: state for name, state in {REID: self._reid.state(), **modules.state()}.items() if state}
        with self._lock:
            self._pending = self._day, states

    def flush(self) -> None:
        with self._lock:
            pending, self._pending = self._pending, None
        if pending is None:
            return
        day, states = pending
        try:
            for name, state in states.items():
                self._store.save(self._camera, name, day, state)
        except psycopg.errors.ForeignKeyViolation:
            log.info("kamera %d sudah dihapus", self._camera)
        except psycopg.Error as error:
            log.warning("ingatan kamera %d belum tersimpan (%s)", self._camera, type(error).__name__)
            with self._lock:
                self._pending = self._pending or pending
