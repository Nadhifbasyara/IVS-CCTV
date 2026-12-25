"""Lama di meja dan lama antre."""

from dataclasses import dataclass, replace

from ivs_engine.modules import Frame, Track
from ivs_engine.records import Visit
from ivs_engine.work_area import GAP_MS, ZoneConfig, inside

SETTLE_MS = 30_000
SETTLE_PAUSE_MS = 5_000
LEAVE_MS = 30_000
MIN_QUEUE_MS = 10_000
LOST_MS = 5_000

# Meja dihitung per rombongan, jadi tidak punya nomor orang.
GROUP = 0


class TableVisits:
    """Hanya melihat ada tidaknya orang, jadi ID pelacakan yang berganti tidak memutus."""

    def __init__(self, zone: ZoneConfig) -> None:
        self._zone = zone
        self._last_ms: int | None = None
        # Orang pertama dan terakhir terlihat, sejak meja mulai ditempati.
        self._first_ms: int | None = None
        self._seen_ms = 0
        self._visit: Visit | None = None

    def update(self, frame: Frame) -> list[Visit]:
        t_ms = frame.t_ms
        if self._last_ms is not None and t_ms <= self._last_ms:
            return []
        changed = []
        if self._last_ms is not None and t_ms - self._last_ms > GAP_MS:
            if self._visit is not None:
                changed.append(replace(self._visit, state="incomplete"))
            self._visit = self._first_ms = None
        self._last_ms = t_ms
        if any(inside(self._zone.points, *track.foot) for track in frame.tracks):
            changed += self._present(t_ms)
        else:
            changed += self._absent(t_ms)
        return changed

    def _present(self, t_ms: int) -> list[Visit]:
        if self._first_ms is None:
            self._first_ms = t_ms
        self._seen_ms = t_ms
        if self._visit is None and t_ms - self._first_ms < SETTLE_MS:
            return []
        self._visit = Visit(self._zone.id, GROUP, self._first_ms, t_ms, t_ms, "open")
        return [self._visit]

    def _absent(self, t_ms: int) -> list[Visit]:
        away_ms = t_ms - self._seen_ms
        if self._visit is None:
            if away_ms > SETTLE_PAUSE_MS:
                self._first_ms = None
            return []
        self._visit = replace(self._visit, observed_ms=t_ms)
        if away_ms < LEAVE_MS:
            return [self._visit]
        done = replace(self._visit, state="done")
        self._visit = self._first_ms = None
        return [done]


@dataclass
class _Waiting:
    track_id: int
    # Nomor dari Re-ID, jika sudah diketahui.
    known: int | None
    # Nomor di catatan. Tidak berubah walaupun orangnya baru dikenali belakangan.
    person: int
    first_ms: int
    seen_ms: int
    visit: Visit | None = None


class QueueVisits:
    def __init__(self, zone: ZoneConfig) -> None:
        self._zone = zone
        self._last_ms: int | None = None
        self._waiting: list[_Waiting] = []

    def update(self, frame: Frame) -> list[Visit]:
        t_ms = frame.t_ms
        if self._last_ms is not None and t_ms <= self._last_ms:
            return []
        changed = []
        if self._last_ms is not None and t_ms - self._last_ms > GAP_MS:
            changed += [replace(one.visit, state="incomplete") for one in self._waiting if one.visit]
            self._waiting = []
        self._last_ms = t_ms
        for track in frame.tracks:
            if inside(self._zone.points, *track.foot):
                self._seen(track, t_ms)
        staying = []
        for one in self._waiting:
            gone = t_ms - one.seen_ms > LOST_MS
            if one.seen_ms == t_ms and t_ms - one.first_ms >= MIN_QUEUE_MS:
                one.visit = Visit(self._zone.id, one.person, one.first_ms, t_ms, t_ms, "open")
            elif one.visit is not None:
                one.visit = replace(one.visit, observed_ms=t_ms, state="done" if gone else "open")
            if one.visit is not None:
                changed.append(one.visit)
            if not gone:
                staying.append(one)
        self._waiting = staying
        return changed

    def _seen(self, track: Track, t_ms: int) -> None:
        one = self._find(track)
        if one is None:
            person = -track.id if track.person is None else track.person
            one = _Waiting(track.id, track.person, person, t_ms, t_ms)
            self._waiting.append(one)
        one.track_id, one.seen_ms = track.id, t_ms
        if track.person is not None:
            one.known = track.person

    def _find(self, track: Track) -> _Waiting | None:
        """Nomor Re-ID didahulukan, karena ID pelacakan bisa berganti di tengah antre."""
        if track.person is not None:
            for one in self._waiting:
                if one.known == track.person:
                    return one
        for one in self._waiting:
            if one.track_id == track.id and (one.known is None or track.person is None):
                return one
        return None
