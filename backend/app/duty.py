"""Jam kerja area. Jam yang berakhir sebelum mulai berarti melewati tengah malam."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.models import Zone

Duty = tuple[datetime, datetime]

ALWAYS: Duty = (datetime.min.replace(tzinfo=UTC), datetime.max.replace(tzinfo=UTC))


def duty_on(day: date, starts: time | None, ends: time | None, tz: str) -> Duty:
    """Jam kerja yang mulai pada `day`, dalam UTC. Tanpa jam, atau dengan jam mulai dan selesai
    yang sama, berarti sehari penuh sejak tengah malam."""
    starts, ends = starts or time(), ends or time()
    if starts == ends:
        starts = ends = time()
    last_day = day if starts < ends else day + timedelta(days=1)
    zone = ZoneInfo(tz)
    begin, end = datetime.combine(day, starts, zone), datetime.combine(last_day, ends, zone)
    return begin.astimezone(UTC), end.astimezone(UTC)


def duty_at(now: datetime, starts: time | None, ends: time | None, tz: str) -> Duty | None:
    """Jam kerja yang memuat `now`. Tanpa jam, hitungan tidak boleh terputus tengah malam."""
    if starts is None or ends is None or starts == ends:
        return ALWAYS
    today = now.astimezone(ZoneInfo(tz)).date()
    for day in (today, today - timedelta(days=1)):
        begin, end = duty_on(day, starts, ends, tz)
        if begin <= now < end:
            return begin, end
    return None


def zone_hours(zone: Zone) -> tuple[time | None, time | None]:
    if zone.starts_at is None and zone.ends_at is None:
        store = zone.camera.store
        return store.opens_at, store.closes_at
    return zone.starts_at, zone.ends_at
