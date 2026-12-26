from datetime import UTC, date, datetime, time, timedelta

import pytest

from app.customers import business_day, customers, day_start, heatmap, purge_states, summary
from app.models import ModuleState, ZoneKind

DAY = date(2026, 12, 24)
LINE = [(0.1, 0.5), (0.9, 0.5)]


def jakarta(hour, minute=0, second=0):
    return datetime(2026, 12, 24, tzinfo=UTC) + timedelta(hours=hour - 7, minutes=minute, seconds=second)


@pytest.fixture
def store(make_store):
    return make_store()


@pytest.fixture
def camera(store, make_camera):
    return make_camera(store)


@pytest.fixture
def door(camera, make_zone):
    return make_zone(camera, name="Pintu", kind=ZoneKind.door, points=LINE)


@pytest.fixture
def table(camera, make_zone):
    return make_zone(camera, name="Meja 1")


@pytest.fixture
def queue(camera, make_zone):
    return make_zone(camera, name="Kasir", kind=ZoneKind.queue)


def by_hour(hours, tz_hours=7):
    """Jam setempat ke (pengunjung, kembali), hanya yang punya data."""
    return {
        (h.starts_at + timedelta(hours=tz_hours)).hour: (h.visitors, h.returning) for h in hours if h.visitors is not None
    }


def test_no_door_is_null_not_zero(db, store, camera, table, make_hour):
    make_hour(camera, jakarta(9))
    answer = summary(db, store, jakarta(10))
    assert answer.visitors is None
    assert all(hour.visitors is None for hour in answer.hours)
    assert answer.missing == ["door", "queue", "work_area"]


def test_door_without_visitors_is_zero(db, store, camera, door, make_hour):
    make_hour(camera, jakarta(9), observed_seconds=1200)
    answer = summary(db, store, jakarta(10))
    assert answer.visitors == 0
    assert len(answer.hours) == 24
    assert by_hour(answer.hours) == {9: (0, 0)}


def test_door_without_data_is_null(db, store, door):
    assert summary(db, store, jakarta(10)).visitors is None
    answer = customers(db, store, DAY, jakarta(10))
    assert (answer.out, by_hour(answer.hours)) == (None, {})


def test_door_on_unobserved_camera_is_null(db, store, door, make_camera, make_hour):
    """Kamera lain teramati, tetapi kamera pintunya tidak."""
    make_hour(make_camera(store), jakarta(9))
    assert summary(db, store, jakarta(10)).visitors is None


def test_returning_not_counted(db, store, camera, door, make_hour, make_crossing):
    make_hour(camera, jakarta(9))
    make_hour(camera, jakarta(10))
    make_crossing(door, jakarta(9, 5))
    make_crossing(door, jakarta(9, 10))
    make_crossing(door, jakarta(9, 20), direction="out")
    make_crossing(door, jakarta(10, 5), returning=True)
    assert summary(db, store, jakarta(11)).visitors == 2
    answer = customers(db, store, DAY, jakarta(11))
    assert by_hour(answer.hours) == {9: (2, 0), 10: (0, 1)}
    assert answer.out == 1


def test_table_median_skips_incomplete(db, store, table, make_visit):
    for index, minutes in enumerate((10, 20, 60)):
        make_visit(table, jakarta(9 + 2 * index), jakarta(9 + 2 * index, minutes))
    make_visit(table, jakarta(16), jakarta(18), state="incomplete")
    (row,) = customers(db, store, DAY, jakarta(20)).tables
    assert (row.name, row.visits, row.median_seconds, row.incomplete) == ("Meja 1", 4, 20 * 60, 1)
    assert row.occupied_seconds == (90 + 120) * 60


def test_table_without_finished_visit_has_no_median(db, store, table, make_visit):
    make_visit(table, jakarta(9), jakarta(9, 30), state="open")
    (row,) = customers(db, store, DAY, jakarta(9, 30, 5)).tables
    assert (row.visits, row.median_seconds, row.incomplete) == (1, None, 0)
    (row,) = customers(db, store, DAY, jakarta(9, 30, 11)).tables
    assert (row.visits, row.median_seconds, row.incomplete) == (1, None, 1)


def test_queue_rows(db, store, queue, make_visit):
    for person, seconds in enumerate((60, 120, 600), start=1):
        make_visit(queue, jakarta(9), jakarta(9, 0, seconds), person=person)
    make_visit(queue, jakarta(9), jakarta(10), person=4, state="incomplete")
    (row,) = customers(db, store, DAY, jakarta(12)).queues
    assert (row.name, row.people, row.median_seconds, row.max_seconds, row.incomplete) == ("Kasir", 4, 120, 600, 1)


def test_visit_over_midnight_belongs_to_start_day(db, make_store, make_camera, make_zone, make_visit):
    store = make_store(opens_at=time(17), closes_at=time(2))
    table = make_zone(make_camera(store))
    make_visit(table, jakarta(23, 30), jakarta(25, 30))
    make_visit(table, jakarta(25, 40), jakarta(25, 50))
    make_visit(table, jakarta(16), jakarta(16, 30))  # sebelum buka
    answer = customers(db, store, DAY, jakarta(30))
    assert (answer.starts_at, answer.ends_at) == (jakarta(17), jakarta(26))
    assert (answer.tables[0].visits, len(answer.hours)) == (2, 9)
    assert customers(db, store, date(2026, 12, 25), jakarta(30)).tables[0].visits == 0


def test_business_day(make_store):
    late = make_store(opens_at=time(17), closes_at=time(2))
    assert business_day(late, jakarta(25)) == DAY
    assert business_day(late, jakarta(16)) == DAY
    assert business_day(make_store(), jakarta(25)) == date(2026, 12, 25)
    assert business_day(make_store(timezone="Asia/Jayapura"), jakarta(22, 30)) == date(2026, 12, 25)


def test_opening_at_half_past(db, make_store, make_camera, make_zone, make_hour, make_crossing):
    store = make_store(opens_at=time(8, 30), closes_at=time(10))
    camera = make_camera(store)
    door = make_zone(camera, kind=ZoneKind.door, points=LINE)
    make_hour(camera, jakarta(8))
    make_crossing(door, jakarta(8, 10))  # sebelum buka
    make_crossing(door, jakarta(8, 40))
    assert by_hour(customers(db, store, DAY, jakarta(12)).hours) == {8: (1, 0)}


def test_real_data_hides_sample(db, store, camera, door, table, make_hour, make_crossing, make_visit):
    make_hour(camera, jakarta(9))
    make_crossing(door, jakarta(9))
    make_visit(table, jakarta(9), jakarta(10))
    answer = customers(db, store, DAY, jakarta(12))
    assert (answer.sample, by_hour(answer.hours), answer.tables[0].visits) == (True, {9: (1, 0)}, 1)
    make_hour(camera, jakarta(11), observed_seconds=60, cells=[1.0] * 576, source="python")
    answer = customers(db, store, DAY, jakarta(12))
    assert (answer.sample, by_hour(answer.hours), answer.tables[0].visits) == (False, {11: (0, 0)}, 0)
    heat = heatmap(db, camera, DAY)
    assert (heat.sample, heat.observed_seconds, sum(heat.seconds)) == (False, 60, 576)


def test_day_without_data_is_not_sample(db, store, camera, door):
    assert customers(db, store, DAY, jakarta(12)).sample is False
    heat = heatmap(db, camera, DAY)
    assert (heat.sample, heat.observed_seconds, heat.columns, heat.rows, len(heat.seconds)) == (False, 0, 32, 18, 576)


def test_heatmap_sums_runs(db, camera, make_camera, store, make_hour):
    make_hour(camera, jakarta(9), observed_seconds=100, cells=[1.0] + [0.0] * 575)
    make_hour(camera, jakarta(9), observed_seconds=200, cells=[2.0] + [0.5] * 575)
    make_hour(camera, jakarta(10), observed_seconds=300, cells=[4.0] + [0.0] * 575)
    make_hour(camera, jakarta(33), cells=[9.0] * 576)  # besoknya
    make_hour(make_camera(store), jakarta(9), cells=[9.0] * 576)
    heat = heatmap(db, camera, DAY)
    assert (heat.seconds[0], heat.seconds[1], heat.observed_seconds) == (7.0, 0.5, 600)


def test_rows_tell_whether_camera_was_observed(db, store, camera, table, queue, make_camera, make_zone, make_hour):
    make_zone(make_camera(store), name="Meja 2")
    make_hour(camera, jakarta(9))
    answer = customers(db, store, DAY, jakarta(12))
    assert [(row.name, row.observed) for row in answer.tables] == [("Meja 1", True), ("Meja 2", False)]
    assert [row.observed for row in answer.queues] == [True]


def test_time_before_zone_was_drawn_is_null(db, store, camera, make_zone, make_hour):
    """Kamera sudah diamati sejak pukul 8, tetapi zonanya baru digambar 10.30."""
    drawn = {"created_at": jakarta(10, 30)}
    make_zone(camera, name="Pintu", kind=ZoneKind.door, points=LINE, **drawn)
    make_zone(camera, name="Meja 1", **drawn)
    make_zone(camera, name="Kasir", kind=ZoneKind.queue, **drawn)
    for hour in (8, 9, 10, 11):
        make_hour(camera, jakarta(hour))
        make_hour(camera, jakarta(hour - 24))
    today = customers(db, store, DAY, jakarta(12))
    assert by_hour(today.hours) == {10: (0, 0), 11: (0, 0)}
    assert today.tables[0].observed and today.queues[0].observed
    yesterday = customers(db, store, date(2026, 12, 23), jakarta(12))
    assert (by_hour(yesterday.hours), yesterday.out) == ({}, None)
    assert not yesterday.tables[0].observed and not yesterday.queues[0].observed


def test_new_door_does_not_borrow_hours_from_other_camera(db, store, make_camera, make_zone, make_hour):
    old, new = make_camera(store), make_camera(store)
    make_zone(old, kind=ZoneKind.door, points=LINE)
    make_zone(new, kind=ZoneKind.door, points=LINE, created_at=jakarta(11))
    make_hour(new, jakarta(9))
    assert by_hour(customers(db, store, DAY, jakarta(12)).hours) == {}


def test_store_open_around_the_clock(db, make_store, make_camera, make_zone, make_hour):
    """08.00-08.00 berarti 24 jam, jadi dini hari tidak boleh berada di hari yang belum mulai."""
    store = make_store(opens_at=time(8), closes_at=time(8))
    camera = make_camera(store)
    make_zone(camera, kind=ZoneKind.door, points=LINE)
    make_hour(camera, jakarta(3))
    answer = summary(db, store, jakarta(4))
    assert (answer.day, answer.visitors, answer.hours[0].starts_at) == (DAY, 0, jakarta(0))


def test_purge_states(db, make_store, make_camera):
    """Pukul 23.30 di Jakarta sudah pukul 01.30 besoknya di Jayapura."""
    now = jakarta(23, 30)
    cameras = {zone: make_camera(make_store(timezone=zone)).id for zone in ("Asia/Jakarta", "Asia/Jayapura")}
    for camera_id in cameras.values():
        for days in (-1, 0, 1):
            db.add(ModuleState(camera_id=camera_id, module=f"hari{days}", day=DAY + timedelta(days=days), state={}))
    db.commit()
    purge_states(db, now)
    left = {(state.camera_id, state.module) for state in db.query(ModuleState)}
    assert left == {
        (cameras["Asia/Jakarta"], "hari0"),
        (cameras["Asia/Jakarta"], "hari1"),
        (cameras["Asia/Jayapura"], "hari1"),
    }


def test_states_of_a_store_open_past_midnight_stay_until_it_closes(db, make_store, make_camera):
    camera = make_camera(make_store(opens_at=time(17), closes_at=time(2)))
    db.add(ModuleState(camera_id=camera.id, module="_reid", day=DAY, state={}))
    db.commit()
    purge_states(db, jakarta(25, 59))
    assert db.query(ModuleState).count() == 1
    purge_states(db, jakarta(26, 0))
    assert db.query(ModuleState).count() == 0


@pytest.mark.parametrize("opens, closes", [(None, None), (8, 22), (17, 2), (9, 9), (17, 0)])
def test_day_start_matches_business_day(make_store, opens, closes):
    """Mesin analitik memakai `day_start`, halaman memakai `business_day`. Harinya harus sama."""
    store = make_store(opens_at=opens and time(opens), closes_at=None if closes is None else time(closes))
    for minutes in range(0, 48 * 60, 30):
        now = jakarta(0, minutes)
        local = now + timedelta(hours=7)
        day = local.date() - timedelta(days=local.time() < day_start(store))
        assert day == business_day(store, now), local
