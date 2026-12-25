"""Menulis catatan modul langsung ke PostgreSQL."""

import logging
import threading
from collections.abc import Callable, Iterable

import psycopg
from psycopg.errors import DataError, ForeignKeyViolation, IntegrityError

from ivs_engine.records import Record

CLOSE_STALE = "UPDATE zone_visits SET state = 'incomplete' WHERE state = 'open' AND source = %(source)s"

log = logging.getLogger(__name__)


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
        self._pending: dict[tuple, Record] = {}
        self._stale: str | None = None

    def put(self, records: Iterable[Record]) -> None:
        with self._lock:
            for record in records:
                self._pending[record.key] = record

    def close_stale(self, source: str) -> None:
        """Kunjungan yang masih terbuka dari mesin sebelumnya menjadi tidak lengkap.

        Dijalankan `flush` sebelum menulis apa pun, supaya kunjungan baru tidak ikut tertutup."""
        self._stale = source

    def flush(self) -> bool:
        """False jika database bermasalah. Yang belum tertulis dicoba lagi berikutnya."""
        with self._lock:
            waiting = sorted(self._pending.items(), key=lambda item: item[0])
        gone: set[tuple[str, int]] = set()
        try:
            if self._stale is not None:
                self._execute(CLOSE_STALE, {"source": self._stale})
                self._stale = None
            for key, record in waiting:
                if record.owner not in gone and not self._save(record):
                    gone.add(record.owner)
                self._drop(key, record)
        except psycopg.Error as error:
            log.warning("catatan belum tersimpan (%s), mencoba lagi", type(error).__name__)
            self._disconnect()
            return False
        return True

    def _save(self, record: Record) -> bool:
        """False jika zona atau kameranya sudah dihapus."""
        try:
            self._execute(record.SAVE, record.row() | {"source": self._source})
        except ForeignKeyViolation:
            log.info("%s %d sudah dihapus", *record.owner)
            return False
        except (DataError, IntegrityError, TypeError, ValueError, OverflowError) as error:
            # Nilai yang salah tidak akan pernah berhasil, dan tidak boleh menahan yang lain.
            log.error("catatan %s dibuang: %s", record.key, type(error).__name__)
        return True

    def _execute(self, sql: str, row: dict[str, object]) -> None:
        if self._connection is None:
            self._connection = self._connect()
        self._connection.execute(sql, row)

    def _drop(self, key: tuple, record: Record) -> None:
        with self._lock:
            # Selama ditulis, catatannya bisa sudah diperbarui.
            if self._pending.get(key) is record:
                del self._pending[key]

    def _disconnect(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None
