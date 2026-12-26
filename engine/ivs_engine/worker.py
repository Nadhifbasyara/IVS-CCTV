"""Pekerjaan yang lebih lambat dari video, misalnya deteksi, di thread tersendiri."""

import logging
import threading
from collections.abc import Callable
from typing import Any

LOG_EVERY = 300
STOP_SECONDS = 5

log = logging.getLogger(__name__)


class Throttle:
    """Memilih frame supaya tidak lebih dari `fps` per detik."""

    def __init__(self, fps: float) -> None:
        self._interval_ms = 1000 / fps
        self._last_ms: int | None = None

    def due(self, t_ms: int) -> bool:
        # Waktu frame bisa bergeser beberapa milidetik, jadi diberi kelonggaran sepersepuluh.
        if self._last_ms is not None and 0 <= t_ms - self._last_ms < self._interval_ms * 0.9:
            return False
        self._last_ms = t_ms
        return True


class LatestWorker:
    """Hanya frame terbaru yang menunggu. Yang tertinggal dilewati, supaya hasilnya tidak makin telat."""

    def __init__(self, work: Callable[[int, Any], None], fps: float) -> None:
        self._work = work
        self._throttle = Throttle(fps)
        self._changed = threading.Condition()
        self._waiting: tuple[int, Any] | None = None
        self._stopped = False
        self._errors = 0
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def put(self, t_ms: int, item: Any) -> bool:
        """False jika frame ini tidak perlu diproses."""
        if not self._throttle.due(t_ms):
            return False
        with self._changed:
            self._waiting = t_ms, item
            self._changed.notify()
        return True

    def stop(self) -> None:
        """Menunggu frame yang sedang diproses. Sesudah ini tidak ada lagi yang berjalan."""
        with self._changed:
            self._stopped = True
            self._changed.notify()
        self._thread.join(STOP_SECONDS)

    def _run(self) -> None:
        while True:
            with self._changed:
                self._changed.wait_for(lambda: self._waiting is not None or self._stopped)
                if self._stopped:
                    return
                (t_ms, item), self._waiting = self._waiting, None
            try:
                self._work(t_ms, item)
            except Exception:
                if self._errors % LOG_EVERY == 0:
                    log.exception("frame gagal diproses")
                self._errors += 1
