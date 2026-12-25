from datetime import UTC, date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import AfterValidator, BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.access import CurrentUser, get_store
from app.alerts import is_fresh, latest_period
from app.db import Db
from app.duty import duty_at, duty_on, zone_hours
from app.models import AreaStatus, Store, WorkAreaPeriod, Zone, ZoneKind

router = APIRouter(prefix="/api/stores/{store_id}/work-areas")


def _day(value: date) -> date:
    if not 2000 <= value.year <= 2100:
        raise ValueError("Tanggal tidak valid")
    return value


Day = Annotated[date, AfterValidator(_day), Query()]


class AreaOut(BaseModel):
    zone_id: int
    camera_id: int
    name: str
    status: Literal["occupied", "empty", "unknown"]
    since: datetime | None
    on_duty: bool


class Span(BaseModel):
    starts_at: datetime
    ends_at: datetime


class PeriodOut(BaseModel):
    status: AreaStatus
    started_at: datetime
    ended_at: datetime


class AreaHistory(BaseModel):
    zone_id: int
    name: str
    duty: Span
    periods: list[PeriodOut]
    occupied_seconds: int
    empty_seconds: int


class History(BaseModel):
    starts_at: datetime
    ends_at: datetime
    areas: list[AreaHistory]
    sample: bool


def _areas(db: Session, store: Store) -> list[Zone]:
    query = select(Zone).where(Zone.store_id == store.id, Zone.kind == ZoneKind.work_area)
    return list(db.scalars(query.order_by(Zone.name)))


@router.get("")
def current(store_id: int, user: CurrentUser, db: Db) -> list[AreaOut]:
    store = get_store(db, user, store_id, manage=False)
    now = datetime.now(UTC)
    rows = []
    for zone in _areas(db, store):
        duty = duty_at(now, *zone_hours(zone), store.timezone)
        period = latest_period(db, zone.id)
        status, since = "unknown", None
        if period is not None and is_fresh(period, now):
            status, since = period.status.value, period.started_at
            if period.status is AreaStatus.empty and duty is not None:
                # Sama dengan hitungan alert: kosong sebelum jam kerja tidak dihitung.
                since = max(since, duty[0])
        rows.append(
            AreaOut(
                zone_id=zone.id,
                camera_id=zone.camera_id,
                name=zone.name,
                status=status,
                since=since,
                on_duty=duty is not None,
            )
        )
    return rows


@router.get("/history")
def history(store_id: int, user: CurrentUser, db: Db, day: Day) -> History:
    store = get_store(db, user, store_id, manage=True)
    areas, sources = [], set()
    for zone in _areas(db, store):
        begin, end = duty_on(day, *zone_hours(zone), store.timezone)
        query = select(WorkAreaPeriod).where(
            WorkAreaPeriod.zone_id == zone.id, WorkAreaPeriod.started_at < end, WorkAreaPeriod.until_at > begin
        )
        periods, seconds = [], dict.fromkeys(AreaStatus, 0.0)
        for period in db.scalars(query.order_by(WorkAreaPeriod.started_at)):
            started_at, ended_at = max(period.started_at, begin), min(period.until_at, end)
            periods.append(PeriodOut(status=period.status, started_at=started_at, ended_at=ended_at))
            seconds[period.status] += (ended_at - started_at).total_seconds()
            sources.add(period.source)
        areas.append(
            AreaHistory(
                zone_id=zone.id,
                name=zone.name,
                duty=Span(starts_at=begin, ends_at=end),
                periods=periods,
                occupied_seconds=round(seconds[AreaStatus.occupied]),
                empty_seconds=round(seconds[AreaStatus.empty]),
            )
        )
    open_from, open_to = duty_on(day, store.opens_at, store.closes_at, store.timezone)
    return History(
        starts_at=min((area.duty.starts_at for area in areas), default=open_from),
        ends_at=max((area.duty.ends_at for area in areas), default=open_to),
        areas=areas,
        sample="sample" in sources,
    )
