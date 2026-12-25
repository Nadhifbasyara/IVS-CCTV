from datetime import UTC, datetime, time, timedelta

import pytest
from sqlalchemy.orm import Session

from app.alerts import CameraWatch, check_areas, check_queues
from app.models import Alert, VisitState, ZoneKind

# 10.00 di Jakarta.
START = datetime(2026, 12, 24, 3, tzinfo=UTC)


def after(minutes=0, seconds=0):
    return START + timedelta(minutes=minutes, seconds=seconds)


def alerts(db):
    db.expire_all()
    return db.query(Alert).order_by(Alert.id).all()


def move(db, period, until):
    period.until_at = period.observed_at = until
    db.commit()


@pytest.fixture
def camera(make_store, make_camera):
    return make_camera(make_store())


@pytest.fixture
def area(camera, make_zone):
    return make_zone(camera, name="Kasir", kind=ZoneKind.work_area)


@pytest.fixture
def opened(db, area, make_period):
    """Alert yang terbuka di menit ke-5, beserta periodenya."""
    period = make_period(area, "empty", START, after(5))
    check_areas(db, after(5))
    (alert,) = alerts(db)
    return alert, period


def test_empty_below_limit_no_alert(db, area, make_period):
    period = make_period(area, "empty", START, after(4, 59))
    check_areas(db, after(4, 59))
    assert alerts(db) == []
    move(db, period, after(5))
    check_areas(db, after(5))
    (alert,) = alerts(db)
    assert (alert.kind, alert.subject, alert.source, alert.ended_at) == ("area_empty", "Kasir", "sample", None)
    assert (alert.store_id, alert.camera_id, alert.zone_id) == (area.store_id, area.camera_id, area.id)
    assert (alert.started_at, alert.opened_at) == (START, after(5))


def test_limit_follows_zone(db, area, make_period):
    area.alert_after_minutes = 1
    make_period(area, "empty", START, after(1))
    check_areas(db, after(1))
    assert len(alerts(db)) == 1


def test_one_alert_per_event(db, area, make_period):
    make_period(area, "occupied", after(-10), START)
    period = make_period(area, "empty", START, after(5))
    for step in range(100):
        now = after(5, step * 9)
        move(db, period, now)
        check_areas(db, now)
    (alert,) = alerts(db)
    assert (alert.started_at, alert.ended_at) == (START, None)


def test_filled_closes_alert(db, area, make_period, opened):
    _, period = opened
    move(db, period, after(9))
    make_period(area, "occupied", after(9), after(9, 1))
    check_areas(db, after(9, 2))
    (alert,) = alerts(db)
    assert (alert.end_reason, alert.ended_at) == ("filled", after(9))


def test_unknown_closes_and_restarts(db, area, make_period, opened):
    _, period = opened
    move(db, period, after(6))
    check_areas(db, after(6, 10))
    assert alerts(db)[0].ended_at is None
    check_areas(db, after(6, 11))
    (first,) = alerts(db)
    assert (first.end_reason, first.ended_at) == ("unknown", after(6))
    again = make_period(area, "empty", after(8), after(12, 59))
    check_areas(db, after(12, 59))
    assert len(alerts(db)) == 1
    move(db, again, after(13))
    check_areas(db, after(13))
    assert [a.started_at for a in alerts(db)] == [START, after(8)]


def test_gap_not_noticed_still_closes_unknown(db, area, make_period, opened):
    """Celahnya sudah lewat saat diperiksa, misalnya karena backend mati."""
    _, period = opened
    move(db, period, after(6))
    make_period(area, "occupied", after(8), after(9))
    check_areas(db, after(9))
    (alert,) = alerts(db)
    assert (alert.end_reason, alert.ended_at) == ("unknown", after(6))


def test_late_write_reopens_alert(db, area, opened):
    """Database sempat mati: periode yang sama tersambung lagi setelah alertnya telanjur ditutup."""
    _, period = opened
    check_areas(db, after(6))
    assert alerts(db)[0].end_reason == "unknown"
    move(db, period, after(6, 2))
    check_areas(db, after(6, 2))
    (alert,) = alerts(db)
    assert (alert.ended_at, alert.end_reason, alert.started_at) == (None, None, START)


def test_never_empty_when_not_observed(db, area, make_period):
    make_period(area, "empty", after(-60), START, observed_at=START)
    check_areas(db, after(0, 11))
    assert alerts(db) == []


def test_restart_does_not_duplicate(db, engine, area, opened):
    _, period = opened
    move(db, period, after(6))
    with Session(engine) as fresh:
        check_areas(fresh, after(6))
    assert len(alerts(db)) == 1


def test_filled_while_backend_down(db, area, make_period, opened):
    _, period = opened
    move(db, period, after(7))
    make_period(area, "occupied", after(7), after(8))
    make_period(area, "empty", after(8), after(20))
    check_areas(db, after(20))
    first, second = alerts(db)
    assert (first.end_reason, first.ended_at) == ("filled", after(7))
    assert (second.started_at, second.ended_at) == (after(8), None)


def test_counts_from_duty_start(db, area, make_period):
    area.starts_at, area.ends_at = time(8), time(17)
    eight = datetime(2026, 12, 24, 1, tzinfo=UTC)
    period = make_period(area, "empty", eight - timedelta(hours=9), eight)
    for minutes, count in ((0, 0), (4, 0), (5, 1)):
        now = eight + timedelta(minutes=minutes)
        move(db, period, now)
        check_areas(db, now)
        assert len(alerts(db)) == count
    assert alerts(db)[0].started_at == eight


def test_off_duty_closes(db, area, make_period):
    area.starts_at, area.ends_at = time(8), time(10, 6)  # sampai menit ke-6
    period = make_period(area, "empty", START, after(5))
    check_areas(db, after(5))
    move(db, period, after(6, 2))
    check_areas(db, after(6, 2))
    (alert,) = alerts(db)
    assert (alert.end_reason, alert.ended_at) == ("off_duty", after(6))
    move(db, period, after(30))
    check_areas(db, after(30))
    assert len(alerts(db)) == 1


@pytest.mark.parametrize("what", ["zone", "camera", "store"])
def test_removed_closes(db, client, area, camera, opened, what):
    if what == "zone":
        db.delete(area)
    elif what == "camera":
        camera.enabled = False
    else:
        camera.store.active = False
    db.commit()
    check_areas(db, after(5, 2))
    (alert,) = alerts(db)
    assert (alert.end_reason, alert.ended_at, alert.subject) == ("removed", after(5, 2), "Kasir")


def test_camera_offline(db, camera):
    watch = CameraWatch()
    watch.check(db, {camera.path}, START)
    watch.check(db, set(), after(1))
    watch.check(db, set(), after(1, 59))
    assert alerts(db) == []
    watch.check(db, set(), after(2))
    watch.check(db, set(), after(3))
    (alert,) = alerts(db)
    assert (alert.kind, alert.subject, alert.started_at) == ("camera_offline", camera.name, after(1))
    watch.check(db, {camera.path}, after(4))
    (alert,) = alerts(db)
    assert (alert.end_reason, alert.ended_at) == ("online", after(4))


def test_restart_keeps_camera_alert(db, camera):
    watch = CameraWatch()
    watch.check(db, set(), START)
    watch.check(db, set(), after(1))
    CameraWatch().check(db, set(), after(5))
    (alert,) = alerts(db)
    assert alert.ended_at is None


def test_media_server_down_is_not_camera_offline(db, camera):
    watch = CameraWatch()
    watch.check(db, set(), START)
    for minute in range(1, 6):
        watch.check(db, None, after(minute))
    watch.check(db, set(), after(6))
    assert alerts(db) == []


def test_media_server_down_keeps_alert_open(db, camera):
    watch = CameraWatch()
    watch.check(db, set(), START)
    watch.check(db, set(), after(1))
    watch.check(db, None, after(2))
    assert alerts(db)[0].ended_at is None


def test_camera_offline_only_in_opening_hours(db, camera):
    camera.store.opens_at, camera.store.closes_at = time(10, 5), time(10, 10)
    db.commit()
    watch = CameraWatch()
    for second in range(0, 5 * 60 + 60, 30):
        watch.check(db, set(), after(0, second))
    assert alerts(db) == []
    watch.check(db, set(), after(6))
    assert alerts(db)[0].started_at == after(5)
    watch.check(db, set(), after(10, 1))
    (alert,) = alerts(db)
    assert (alert.end_reason, alert.ended_at) == ("off_duty", after(10))


def test_disabled_camera_closes_alert(db, camera):
    watch = CameraWatch()
    watch.check(db, set(), START)
    watch.check(db, set(), after(1))
    camera.enabled = False
    db.commit()
    watch.check(db, set(), after(2))
    assert alerts(db)[0].end_reason == "removed"


@pytest.fixture
def line(db, camera, make_zone, make_visit, make_hour):
    """Antrean dengan batas 5. Setiap orang disebut dengan detik datangnya."""
    zone = make_zone(camera, name="Kasir", kind=ZoneKind.queue)
    watched = make_hour(camera, START, observed_at=START)

    class Line:
        def __init__(self):
            self.zone = zone
            self.people = {}

        def join(self, person, second):
            self.people[person] = make_visit(zone, after(0, second), after(0, second), state="open", person=person)

        def leave(self, person, second, state="done"):
            visit = self.people.pop(person)
            visit.until_at = visit.observed_at = after(0, second)
            visit.state = VisitState(state)
            db.commit()

        def check(self, second, seen=None):
            """Mesin terakhir melihat pada detik `seen`, lalu alert diperiksa pada `second`."""
            seen = after(0, second if seen is None else seen)
            for visit in self.people.values():
                visit.until_at = visit.observed_at = seen
            watched.observed_at = seen
            db.commit()
            check_queues(db, after(0, second))
            return [(a.started_at, a.end_reason, a.ended_at) for a in alerts(db)]

    return Line()


@pytest.fixture
def long_line(line):
    """Lima orang, yang kelima datang di detik 0. Alertnya terbuka di detik 30."""
    for person in range(1, 6):
        line.join(person, (person - 5) * 10)
    assert line.check(29) == []
    assert line.check(30) == [(START, None, None)]
    return line


def test_queue_alert(db, long_line):
    (alert,) = alerts(db)
    assert (alert.kind, alert.subject, alert.people, alert.source) == ("queue_long", "Kasir", 5, "sample")
    assert (alert.store_id, alert.camera_id, alert.zone_id) == (
        long_line.zone.store_id, long_line.zone.camera_id, long_line.zone.id,
    )


def test_queue_below_limit_no_alert(line):
    for person in range(1, 5):
        line.join(person, 0)
    assert line.check(300) == []


def test_queue_limit_follows_zone(line):
    line.zone.queue_limit = 2
    line.join(1, 0)
    line.join(2, 0)
    assert len(line.check(30)) == 1


def test_queue_replacement_keeps_one_alert(long_line):
    long_line.leave(1, 40)
    long_line.check(49)
    long_line.join(6, 50)
    for second in range(60, 200, 10):
        assert long_line.check(second) == [(START, None, None)]


def test_queue_back_to_normal(long_line):
    long_line.leave(1, 40)
    assert long_line.check(69) == [(START, None, None)]
    assert long_line.check(70) == [(START, "normal", after(0, 40))]
    assert len(long_line.check(100)) == 1


def test_queue_emptied_is_normal(long_line):
    for person in range(1, 6):
        long_line.leave(person, 40)
    assert long_line.check(70) == [(START, "normal", after(0, 40))]


def test_queue_data_stops(long_line):
    assert long_line.check(50, seen=40) == [(START, None, None)]
    assert long_line.check(51, seen=40) == [(START, "unknown", after(0, 40))]


def test_queue_camera_lost_after_everyone_left(long_line):
    """Tidak ada lagi kunjungan terbuka, jadi hanya catatan kamera yang bisa memberi tahu."""
    for person in range(1, 6):
        long_line.leave(person, 40)
    assert long_line.check(66, seen=40) == [(START, "unknown", after(0, 40))]


def test_queue_interrupted_is_unknown_not_normal(long_line):
    for person in range(1, 6):
        long_line.leave(person, 40, state="incomplete")
    assert long_line.check(50) == [(START, "unknown", after(0, 40))]


def test_queue_late_write_reopens(long_line):
    long_line.check(51, seen=40)
    assert long_line.check(53) == [(START, None, None)]


def test_queue_after_closing_time(db, long_line):
    store = long_line.zone.camera.store
    store.opens_at, store.closes_at = time(8), time(10, 1)
    db.commit()
    assert long_line.check(59) == [(START, None, None)]
    closed = [(START, "off_duty", after(1))]
    assert long_line.check(61) == closed and long_line.check(120) == closed


def test_queue_counts_from_opening(db, line):
    store = line.zone.camera.store
    store.opens_at, store.closes_at = time(10, 1), time(22)
    for person in range(1, 6):
        line.join(person, 0)
    assert line.check(59) == []
    assert line.check(89) == []
    assert line.check(90) == [(after(1), None, None)]


def test_queue_removed(db, long_line):
    db.delete(long_line.zone)
    db.commit()
    check_queues(db, after(1))
    (alert,) = alerts(db)
    assert (alert.end_reason, alert.ended_at, alert.subject) == ("removed", after(1), "Kasir")


def test_area_check_leaves_queue_alert(db, long_line):
    check_areas(db, after(1))
    assert alerts(db)[0].ended_at is None
