"""Apakah mesin analitik berjalan, dan apakah datanya buatan."""

import time
from collections.abc import Callable
from typing import Literal

Source = Literal["sample", "marker", "python", "deepstream"]
Status = Literal["live", "sample", "stopped"]

STOPPED_AFTER_SECONDS = 10


class AnalyticsStatus:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._last: tuple[Source, float] | None = None

    def observe(self, source: Source) -> None:
        self._last = (source, self._clock())

    def current(self) -> Status:
        if self._last is None or self._clock() - self._last[1] > STOPPED_AFTER_SECONDS:
            return "stopped"
        return "sample" if self._last[0] in ("sample", "marker") else "live"
