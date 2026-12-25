"""Menulis periode area kerja langsung ke PostgreSQL."""

import logging
import threading
from collections.abc import Callable, Iterable
from datetime import UTC, datetime

import psycopg
from psycopg.errors import ForeignKeyViolation

from ivs_engine.work_area import Period

SAVE = """
INSERT INTO work_area_periods (zone_id, status, source, started_at, until_at, observed_at)
VALUES (%(zone_id)s, %(status)s, %(source)s, %(started_at)s, %(until_at)s, %(observed_at)s)
ON CONFLICT (zone_id, started_at) DO UPDATE
SET status = EXCLUDED.status, until_at = EXCLUDED.until_at, observed_at = EXCLUDED.observed_at
"""
# Statusnya ikut diganti: orang yang terlihat satu frame saja menghasilkan periode terisi tanpa
# panjang, dan periode kosong sesudahnya mulai di waktu yang sama.

log = logging.getLogger(__name__)


def _time(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, UTC)


class Recorder:
    """`put` dipanggil dari thread kamera, `flush` dari satu thread lain.

    `connect` harus menghasilkan sambungan autocommit, supaya satu baris yang gagal
    tidak membatalkan baris sebelumnya.
    """

    def __init__(self, connect: Callable[[], psycopg.Connection], source: str) -> None:
        self._connect = connect
        self._source = source
        self._connection: psycopg.Connection | None = None
        self._lock = threading.Lock()
        self._pending: dict[tuple[int, int], Period] = {}

    def put(self, periods: Iterable[Period]) -> None:
        with self._lock:
            for period in periods:
                self._pending[period.zone_id, period.started_ms] = period

    def forget(self, zone_id: int) -> None:
        with self._lock:
            self._pending = {key: period for key, period in self._pending.items() if key[0] != zone_id}

    def flush(self) -> bool:
        """False jika database bermasalah. Yang belum tertulis dicoba lagi berikutnya."""
        with self._lock:
            waiting = sorted(self._pending.items())
        gone: set[int] = set()
        try:
            for key, period in waiting:
                if period.zone_id in gone:
                    continue
                if self._connection is None:
                    self._connection = self._connect()
                try:
                    self._connection.execute(SAVE, self._row(period))
                except ForeignKeyViolation:
                    log.info("zona %d sudah dihapus", period.zone_id)
                    gone.add(period.zone_id)
                    self.forget(period.zone_id)
                else:
                    self._written(key, period)
        except psycopg.Error as error:
            log.warning("status area belum tersimpan (%s), mencoba lagi", type(error).__name__)
            self._disconnect()
            return False
        return True

    def _row(self, period: Period) -> dict[str, object]:
        return {
            "zone_id": period.zone_id,
            "status": period.status,
            "source": self._source,
            "started_at": _time(period.started_ms),
            "until_at": _time(period.until_ms),
            "observed_at": _time(period.observed_ms),
        }

    def _written(self, key: tuple[int, int], period: Period) -> None:
        with self._lock:
            # Selama ditulis, periodenya bisa sudah diperbarui.
            if self._pending.get(key) is period:
                del self._pending[key]

    def _disconnect(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None
