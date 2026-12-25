"""Lama orang berada di tiap bagian gambar, per jam."""

from ivs_engine.modules import Frame
from ivs_engine.records import CameraHourRow
from ivs_engine.work_area import GAP_MS

COLUMNS, ROWS = 32, 18
HOUR_MS = 3_600_000
# Satu frame tidak boleh memberi lebih dari ini ke satu kotak.
MAX_STEP_MS = 1_000
# Barisnya cukup besar, jadi tidak ditulis di setiap frame.
SAVE_MS = 10_000


def _split(start_ms: int, end_ms: int) -> list[tuple[int, int]]:
    """Jam dan lamanya, untuk selang yang bisa melewati pergantian jam."""
    parts = []
    while start_ms < end_ms:
        hour = start_ms - start_ms % HOUR_MS
        until = min(end_ms, hour + HOUR_MS)
        parts.append((hour, until - start_ms))
        start_ms = until
    return parts


class _Hour:
    def __init__(self) -> None:
        self.observed_ms = 0
        self.last_ms = 0
        self.cells = [0] * (COLUMNS * ROWS)


class Heatmap:
    def __init__(self, run: str) -> None:
        self._run = run
        self._last_ms: int | None = None
        self._saved_ms = 0
        self._hours: dict[int, _Hour] = {}

    def update(self, frame: Frame) -> list[CameraHourRow]:
        t_ms, last_ms = frame.t_ms, self._last_ms
        if last_ms is None:
            self._last_ms = self._saved_ms = t_ms
            return []
        if t_ms <= last_ms:
            return []
        self._last_ms = t_ms
        # Selama kamera terputus tidak ada yang teramati.
        if t_ms - last_ms <= GAP_MS:
            self._add(frame, last_ms)
        current = t_ms - t_ms % HOUR_MS
        finished = any(hour < current for hour in self._hours)
        if not finished and t_ms - self._saved_ms < SAVE_MS:
            return []
        self._saved_ms = t_ms
        rows = [self._row(hour) for hour in self._hours]
        self._hours = {hour: data for hour, data in self._hours.items() if hour >= current}
        return rows

    def _add(self, frame: Frame, last_ms: int) -> None:
        for hour, length in _split(last_ms, frame.t_ms):
            data = self._hours.setdefault(hour, _Hour())
            data.observed_ms += length
            data.last_ms = min(frame.t_ms, hour + HOUR_MS)
        cells = []
        for x, y in (track.foot for track in frame.tracks):
            column = min(max(int(x * COLUMNS), 0), COLUMNS - 1)
            row = min(max(int(y * ROWS), 0), ROWS - 1)
            cells.append(row * COLUMNS + column)
        for hour, length in _split(max(last_ms, frame.t_ms - MAX_STEP_MS), frame.t_ms):
            for cell in cells:
                self._hours[hour].cells[cell] += length

    def _row(self, hour: int) -> CameraHourRow:
        data = self._hours[hour]
        cells = tuple(ms / 1000 for ms in data.cells)
        return CameraHourRow(hour, self._run, data.observed_ms / 1000, cells, data.last_ms)
