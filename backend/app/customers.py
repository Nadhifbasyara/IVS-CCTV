"""Merangkum catatan mesin analitik untuk halaman Ringkasan dan Pelanggan. Tanpa HTTP.

Waktu yang tidak teramati selalu None, tidak pernah 0.
"""

from collections.abc import Iterable
from datetime import UTC, date, datetime, time, timedelta
from statistics import median
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel
from sqlalchemy import Select, delete, select
from sqlalchemy.orm import Session

from app.alerts import is_fresh, latest_period, open_visits, watched_cameras
from app.duty import ALWAYS, duty_at, duty_on
from app.models import (
    AreaStatus,
    Camera,
    CameraHour,
    Direction,
    DoorCrossing,
    ModuleState,
    Store,
    VisitState,
    Zone,
    ZoneKind,
    ZoneVisit,
)

COLUMNS, ROWS = 32, 18
HOUR = timedelta(hours=1)
KINDS = (ZoneKind.door, ZoneKind.table, ZoneKind.queue, ZoneKind.work_area)


class Hour(BaseModel):
    starts_at: datetime
    visitors: int | None
    returning: int | None


class TablesNow(BaseModel):
    occupied: int
    total: int
    unknown: int


class QueueNow(BaseModel):
    # Hanya dari antrean yang diketahui.
    people: int | None
    zones: int
    unknown: int


class AreasNow(BaseModel):
    empty: int
    total: int
    unknown: int


class Summary(BaseModel):
    day: date
    visitors: int | None
    tables: TablesNow
    queue: QueueNow
    areas: AreasNow
    hours: list[Hour]
    sample: bool
    missing: list[Literal["door", "table", "queue", "work_area"]]


class TableDay(BaseModel):
    zone_id: int
    name: str
    # Tanpa ini, 0 kunjungan bisa berarti kameranya tidak diamati.
    observed: bool
    visits: int
    occupied_seconds: int
    median_seconds: int | None
    incomplete: int


class QueueDay(BaseModel):
    zone_id: int
    name: str
    observed: bool
    people: int
    median_seconds: int | None
    max_seconds: int | None
    incomplete: int


class Customers(BaseModel):
    starts_at: datetime
    ends_at: datetime
    hours: list[Hour]
    out: int | None
    tables: list[TableDay]
    queues: list[QueueDay]
    sample: bool


class Heat(BaseModel):
    columns: int
    rows: int
    seconds: list[float]
    observed_seconds: float
    sample: bool


def business_day(store: Store, now: datetime) -> date:
    """Toko yang buka sampai lewat tengah malam masih menghitung hari sebelumnya."""
    duty = duty_at(now, store.opens_at, store.closes_at, store.timezone)
    moment = now if duty is None or duty == ALWAYS else duty[0]
    return moment.astimezone(ZoneInfo(store.timezone)).date()


def day_start(store: Store) -> time:
    """Jam `business_day` berganti, untuk mesin analitik."""
    opens, closes = store.opens_at, store.closes_at
    return closes if opens is not None and closes is not None and opens > closes else time()


def _floor(moment: datetime) -> datetime:
    return moment.astimezone(UTC).replace(minute=0, second=0, microsecond=0)


class _Day:
    """Catatan satu toko dalam satu hari buka."""

    def __init__(self, db: Session, store: Store, day: date) -> None:
        self._db, self._store = db, store
        self.starts_at, self.ends_at = duty_on(day, store.opens_at, store.closes_at, store.timezone)
        sources = {
            source
            for query in (
                self._hours(CameraHour.source),
                self._crossings(DoorCrossing.source),
                self._visits(ZoneVisit.source),
            )
            for source in db.scalars(query.distinct())
        }
        real = sources - {"sample"}
        # Data contoh tidak boleh tercampur dengan data asli.
        self.sources = real or sources
        self.sample = bool(sources) and not real
        self.observed = self._observed()

    def _hours(self, *columns) -> Select:
        return (
            select(*columns)
            .join(Camera, Camera.id == CameraHour.camera_id)
            .where(
                Camera.store_id == self._store.id,
                CameraHour.hour >= _floor(self.starts_at),
                CameraHour.hour < self.ends_at,
            )
        )

    def _crossings(self, *columns) -> Select:
        return (
            select(*columns)
            .join(Zone, Zone.id == DoorCrossing.zone_id)
            .where(Zone.store_id == self._store.id, DoorCrossing.at >= self.starts_at, DoorCrossing.at < self.ends_at)
        )

    def _visits(self, *columns) -> Select:
        """Kunjungan masuk ke hari mulainya."""
        return (
            select(*columns)
            .join(Zone, Zone.id == ZoneVisit.zone_id)
            .where(
                Zone.store_id == self._store.id,
                ZoneVisit.started_at >= self.starts_at,
                ZoneVisit.started_at < self.ends_at,
            )
        )

    def heat(self, camera_id: int) -> list[tuple[float, list[float]]]:
        query = self._hours(CameraHour.observed_seconds, CameraHour.cells)
        query = query.where(CameraHour.camera_id == camera_id, CameraHour.source.in_(self.sources))
        return [(seconds, cells) for seconds, cells in self._db.execute(query)]

    def _observed(self) -> list[tuple[int, datetime, datetime]]:
        """Kamera, jam, dan frame terakhirnya di jam itu."""
        query = self._hours(CameraHour.camera_id, CameraHour.hour, CameraHour.observed_at)
        query = query.where(CameraHour.observed_seconds > 0, CameraHour.source.in_(self.sources))
        return [tuple(row) for row in self._db.execute(query)]

    def observed_hours(self, zone: Zone) -> set[datetime]:
        """Jam saat zona ini teramati. Sebelum zonanya digambar, kameranya belum menghitung apa pun."""
        return {
            _floor(hour)
            for camera_id, hour, last in self.observed
            if camera_id == zone.camera_id and last > zone.created_at
        }

    def visits(self) -> dict[int, list[ZoneVisit]]:
        found: dict[int, list[ZoneVisit]] = {}
        for visit in self._db.scalars(self._visits(ZoneVisit).where(ZoneVisit.source.in_(self.sources))):
            found.setdefault(visit.zone_id, []).append(visit)
        return found

    def doors(self, zones: Iterable[Zone]) -> tuple[list[Hour], int | None]:
        """Pengunjung per jam, dan jumlah yang keluar."""
        observed = {hour for zone in zones if zone.kind is ZoneKind.door for hour in self.observed_hours(zone)}
        new, returning, out = {}, {}, 0
        query = self._crossings(DoorCrossing.at, DoorCrossing.direction, DoorCrossing.returning)
        for at, direction, again in self._db.execute(query.where(DoorCrossing.source.in_(self.sources))):
            hour = _floor(at)
            # Lamanya baru ditulis tiap beberapa detik, jadi lintasan bisa datang lebih dulu.
            observed.add(hour)
            if direction is Direction.leave:
                out += 1
            else:
                counter = returning if again else new
                counter[hour] = counter.get(hour, 0) + 1
        hours, hour = [], _floor(self.starts_at)
        while hour < self.ends_at:
            known = hour in observed
            hours.append(
                Hour(
                    starts_at=hour,
                    visitors=new.get(hour, 0) if known else None,
                    returning=returning.get(hour, 0) if known else None,
                )
            )
            hour += HOUR
        return hours, out if observed else None


def _zones(db: Session, store: Store) -> list[Zone]:
    return list(db.scalars(select(Zone).where(Zone.store_id == store.id).order_by(Zone.name)))


def _total(hours: Iterable[Hour]) -> int | None:
    known = [hour.visitors for hour in hours if hour.visitors is not None]
    return sum(known) if known else None


def summary(db: Session, store: Store, now: datetime) -> Summary:
    zones = _zones(db, store)
    by_kind = {kind: [zone for zone in zones if zone.kind is kind] for kind in KINDS}
    watched = watched_cameras(db, now)
    today = business_day(store, now)
    day = _Day(db, store, today)
    hours, _out = day.doors(zones)
    current = open_visits(db, [zone.id for zone in zones], now)

    tables = TablesNow(occupied=0, total=len(by_kind[ZoneKind.table]), unknown=0)
    for zone in by_kind[ZoneKind.table]:
        visits = current.get(zone.id, [])
        if not zone.camera.enabled:
            tables.unknown += 1
        elif any(is_fresh(visit, now) for visit in visits):
            tables.occupied += 1
        elif visits or zone.camera_id not in watched:
            tables.unknown += 1

    queues, people = QueueNow(people=None, zones=len(by_kind[ZoneKind.queue]), unknown=0), 0
    for zone in by_kind[ZoneKind.queue]:
        visits = current.get(zone.id, [])
        waiting = sum(is_fresh(visit, now) for visit in visits)
        if not zone.camera.enabled or not waiting and (visits or zone.camera_id not in watched):
            queues.unknown += 1
        else:
            people += waiting
    if queues.unknown < queues.zones:
        queues.people = people

    areas = AreasNow(empty=0, total=len(by_kind[ZoneKind.work_area]), unknown=0)
    sample_area = False
    for zone in by_kind[ZoneKind.work_area]:
        period = latest_period(db, zone.id)
        if period is None or not is_fresh(period, now):
            areas.unknown += 1
            continue
        sample_area = sample_area or period.source == "sample"
        if period.status is AreaStatus.empty:
            areas.empty += 1

    return Summary(
        day=today,
        visitors=_total(hours),
        tables=tables,
        queue=queues,
        areas=areas,
        hours=hours,
        sample=day.sample or sample_area,
        missing=[kind.value for kind in KINDS if not by_kind[kind]],
    )


def _seconds(visit: ZoneVisit) -> float:
    return (visit.until_at - visit.started_at).total_seconds()


def _measured(visits: Iterable[ZoneVisit], now: datetime) -> tuple[list[float], int]:
    """Lama kunjungan yang selesai, dan jumlah yang tidak lengkap."""
    finished, incomplete = [], 0
    for visit in visits:
        if visit.state is VisitState.done:
            finished.append(_seconds(visit))
        elif visit.state is VisitState.incomplete or not is_fresh(visit, now):
            incomplete += 1
    return finished, incomplete


def customers(db: Session, store: Store, day: date, now: datetime) -> Customers:
    zones = _zones(db, store)
    data = _Day(db, store, day)
    hours, out = data.doors(zones)
    visits = data.visits()
    tables, queues = [], []
    for zone in zones:
        own = visits.get(zone.id, [])
        finished, incomplete = _measured(own, now)
        middle = round(median(finished)) if finished else None
        if zone.kind is ZoneKind.table:
            occupied = round(sum(map(_seconds, own)))
            tables.append(
                TableDay(
                    zone_id=zone.id,
                    name=zone.name,
                    observed=bool(own) or bool(data.observed_hours(zone)),
                    visits=len(own),
                    occupied_seconds=occupied,
                    median_seconds=middle,
                    incomplete=incomplete,
                )
            )
        elif zone.kind is ZoneKind.queue:
            longest = round(max(finished)) if finished else None
            queues.append(
                QueueDay(
                    zone_id=zone.id,
                    name=zone.name,
                    observed=bool(own) or bool(data.observed_hours(zone)),
                    people=len(own),
                    median_seconds=middle,
                    max_seconds=longest,
                    incomplete=incomplete,
                )
            )
    return Customers(
        starts_at=data.starts_at,
        ends_at=data.ends_at,
        hours=hours,
        out=out,
        tables=tables,
        queues=queues,
        sample=data.sample,
    )


def heatmap(db: Session, camera: Camera, day: date) -> Heat:
    data = _Day(db, camera.store, day)
    seconds, observed = [0.0] * (COLUMNS * ROWS), 0.0
    for length, cells in data.heat(camera.id):
        observed += length
        seconds = [total + cell for total, cell in zip(seconds, cells, strict=True)]
    return Heat(
        columns=COLUMNS, rows=ROWS, seconds=seconds, observed_seconds=observed, sample=data.sample and observed > 0
    )


def purge_states(db: Session, now: datetime) -> None:
    """Ciri penampilan hanya boleh disimpan sampai harinya berakhir, menurut hari buka tokonya."""
    for store in db.scalars(select(Store)):
        cameras = select(Camera.id).where(Camera.store_id == store.id)
        db.execute(delete(ModuleState).where(ModuleState.camera_id.in_(cameras), ModuleState.day < business_day(store, now)))
    db.commit()
