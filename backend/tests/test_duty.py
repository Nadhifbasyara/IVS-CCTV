from datetime import UTC, date, datetime, time

import pytest

from app.duty import duty_at, duty_on, zone_hours
from app.models import ZoneKind

JAKARTA = "Asia/Jakarta"
ALWAYS = (datetime.min.replace(tzinfo=UTC), datetime.max.replace(tzinfo=UTC))


def at(text):
    return datetime.fromisoformat(text)


def clock(text):
    return time.fromisoformat(text) if text else None


@pytest.mark.parametrize("now, starts, ends, expected", [
    ("2026-12-24T03:00Z", "08:00", "17:00", ("2026-12-24T01:00Z", "2026-12-24T10:00Z")),
    ("2026-12-24T01:00Z", "08:00", "17:00", ("2026-12-24T01:00Z", "2026-12-24T10:00Z")),  # awal termasuk
    ("2026-12-24T00:59Z", "08:00", "17:00", None),
    ("2026-12-24T10:00Z", "08:00", "17:00", None),  # akhir tidak termasuk
    ("2026-12-24T18:00Z", "17:00", "02:00", ("2026-12-24T10:00Z", "2026-12-24T19:00Z")),  # lewat tengah malam
    ("2026-12-24T03:00Z", None, None, "always"),
    ("2026-12-24T03:00Z", "08:00", "08:00", "always"),
])
def test_duty_at_jakarta(now, starts, ends, expected):
    if expected == "always":
        expected = ALWAYS
    elif expected is not None:
        expected = tuple(at(text) for text in expected)
    assert duty_at(at(now), clock(starts), clock(ends), JAKARTA) == expected


@pytest.mark.parametrize("starts, ends, expected", [
    ("08:00", "17:00", ("2026-12-24T01:00Z", "2026-12-24T10:00Z")),
    ("17:00", "02:00", ("2026-12-24T10:00Z", "2026-12-24T19:00Z")),
    (None, None, ("2026-12-23T17:00Z", "2026-12-24T17:00Z")),
    ("08:00", "08:00", ("2026-12-24T01:00Z", "2026-12-25T01:00Z")),
])
def test_duty_on_jakarta(starts, ends, expected):
    assert duty_on(date(2026, 12, 24), clock(starts), clock(ends), JAKARTA) == tuple(at(text) for text in expected)


def test_zone_hours_follow_store_until_set(db, make_store, make_camera, make_zone):
    store = make_store(opens_at=time(9), closes_at=time(21))
    zone = make_zone(make_camera(store), kind=ZoneKind.work_area)
    assert zone_hours(zone) == (time(9), time(21))
    zone.starts_at, zone.ends_at = time(10), time(18)
    assert zone_hours(zone) == (time(10), time(18))
