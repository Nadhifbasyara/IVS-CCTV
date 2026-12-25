from datetime import UTC, datetime, time, timedelta

import pytest

from app.models import Alert, AlertKind, Role, ZoneKind
from tests.helpers import login_as

DAY = "2026-12-24"


def jakarta(hour, minute=0):
    return datetime(2026, 12, 24, tzinfo=UTC) + timedelta(hours=hour - 7, minutes=minute)


def same(text, moment):
    return datetime.fromisoformat(text) == moment


@pytest.fixture
def shop(client, db, make_store, make_user, make_camera, make_zone):
    store = make_store()
    login_as(client, db, make_user(Role.admin, store))
    return store, make_zone(make_camera(store), name="Kasir", kind=ZoneKind.work_area)


@pytest.fixture
def make_alert(db):
    def make(store, **fields):
        now = datetime.now(UTC)
        values = {"kind": AlertKind.area_empty, "subject": "Kasir", "source": "sample", "started_at": now, "opened_at": now}
        alert = Alert(store_id=store.id, **(values | fields))
        db.add(alert)
        db.commit()
        return alert

    return make


def test_status(client, shop, make_zone, make_camera, make_period):
    store, area = shop
    now = datetime.now(UTC)
    camera = area.camera
    make_zone(camera, name="Meja 1")
    dapur, gudang, baru = (make_zone(camera, name=n, kind=ZoneKind.work_area) for n in ("Dapur", "Gudang", "Baru"))
    ago = lambda **t: now - timedelta(**t)  # noqa: E731
    make_period(area, "occupied", ago(hours=1), ago(minutes=3))
    make_period(area, "empty", ago(minutes=3), now)
    make_period(dapur, "occupied", ago(minutes=9), ago(seconds=8), observed_at=now)
    make_period(gudang, "empty", ago(minutes=9), ago(seconds=20))
    rows = {row["name"]: row for row in client.get(f"/api/stores/{store.id}/work-areas").json()}
    assert {name: row["status"] for name, row in rows.items()} == {
        "Kasir": "empty", "Dapur": "occupied", "Gudang": "unknown", "Baru": "unknown",
    }
    assert same(rows["Kasir"]["since"], ago(minutes=3)) and same(rows["Dapur"]["since"], ago(minutes=9))
    assert rows["Gudang"]["since"] is None
    assert (rows["Kasir"]["zone_id"], rows["Kasir"]["camera_id"], rows["Kasir"]["on_duty"]) == (area.id, camera.id, True)


def test_history_clips_to_duty(client, db, shop, make_period):
    store, area = shop
    area.starts_at, area.ends_at = time(8), time(17)
    db.commit()
    make_period(area, "occupied", jakarta(7), jakarta(9))
    make_period(area, "empty", jakarta(16, 30), jakarta(18))
    make_period(area, "occupied", jakarta(18), jakarta(19))
    answer = client.get(f"/api/stores/{store.id}/work-areas/history", params={"day": DAY}).json()
    (row,) = answer["areas"]
    assert (row["occupied_seconds"], row["empty_seconds"]) == (3600, 1800)
    assert [(p["status"], same(p["started_at"], a), same(p["ended_at"], b)) for p, a, b in zip(
        row["periods"], (jakarta(8), jakarta(16, 30)), (jakarta(9), jakarta(17)), strict=True
    )] == [("occupied", True, True), ("empty", True, True)]
    assert same(answer["starts_at"], jakarta(8)) and same(answer["ends_at"], jakarta(17))
    assert same(row["duty"]["starts_at"], jakarta(8)) and same(row["duty"]["ends_at"], jakarta(17))
    assert answer["sample"] is True


def test_history_leaves_gaps(client, shop, make_period):
    store, area = shop
    make_period(area, "occupied", jakarta(8), jakarta(9), source="deepstream")
    make_period(area, "empty", jakarta(10), jakarta(10, 10), source="deepstream")
    answer = client.get(f"/api/stores/{store.id}/work-areas/history", params={"day": DAY}).json()
    (row,) = answer["areas"]
    assert (row["occupied_seconds"], row["empty_seconds"]) == (3600, 600)
    assert answer["sample"] is False


def test_history_spans_all_duties(client, db, shop, make_zone):
    store, area = shop
    make_zone(area.camera, name="Dapur", kind=ZoneKind.work_area, starts_at=time(6), ends_at=time(12))
    area.starts_at, area.ends_at = time(9), time(20)
    db.commit()
    answer = client.get(f"/api/stores/{store.id}/work-areas/history", params={"day": DAY}).json()
    assert same(answer["starts_at"], jakarta(6)) and same(answer["ends_at"], jakarta(20))
    assert [row["name"] for row in answer["areas"]] == ["Dapur", "Kasir"]


@pytest.mark.parametrize("day", ["kemarin", "0001-01-01", "9999-12-31"])
def test_history_bad_day(client, shop, day):
    assert client.get(f"/api/stores/{shop[0].id}/work-areas/history", params={"day": day}).status_code == 422


@pytest.mark.parametrize("role, own, view, manage", [
    (Role.superadmin, False, 200, 200),
    (Role.admin, True, 200, 200),
    (Role.employee, True, 200, 403),
    (Role.admin, False, 404, 404),
])
def test_roles(client, db, make_store, make_user, role, own, view, manage):
    store, other = make_store(), make_store()
    login_as(client, db, make_user(role, None if role is Role.superadmin else store if own else other))
    base = f"/api/stores/{store.id}"
    for path in ("work-areas", "alerts", "alerts?open=true", "alerts/unread"):
        assert client.get(f"{base}/{path}").status_code == view, path
    assert client.get(f"{base}/work-areas/history?day={DAY}").status_code == manage
    read = client.post(f"{base}/alerts/read", json={"up_to": 1}).status_code
    assert read == (204 if manage == 200 else manage)


def test_alert_list(client, shop, make_store, make_alert):
    store, area = shop
    ended = datetime.now(UTC)
    old = make_alert(store, ended_at=ended, end_reason="filled", camera_id=area.camera_id, zone_id=area.id)
    camera = make_alert(store, kind=AlertKind.camera_offline, subject="Area Makan", source="mediamtx")
    make_alert(make_store())
    url = f"/api/stores/{store.id}/alerts"
    both = client.get(url).json()
    assert [row["id"] for row in both] == [camera.id, old.id]
    assert [row["sample"] for row in both] == [False, True]
    assert (both[1]["end_reason"], both[1]["camera_id"], both[1]["subject"]) == ("filled", area.camera_id, "Kasir")
    assert [row["id"] for row in client.get(url, params={"open": True}).json()] == [camera.id]
    assert [row["id"] for row in client.get(url, params={"before": camera.id}).json()] == [old.id]


def test_alert_list_has_pages_of_50(client, shop, make_alert):
    ids = [make_alert(shop[0]).id for _ in range(51)]
    url = f"/api/stores/{shop[0].id}/alerts"
    page = [row["id"] for row in client.get(url).json()]
    assert page == ids[:0:-1]
    assert [row["id"] for row in client.get(url, params={"before": page[-1]}).json()] == [ids[0]]


def test_read_marks_only_this_store(client, db, shop, make_store, make_alert):
    first, other, last = make_alert(shop[0]), make_alert(make_store()), make_alert(shop[0])
    url = f"/api/stores/{shop[0].id}/alerts"
    assert client.get(f"{url}/unread").json() == {"count": 2}
    # Alert yang muncul setelah halaman dibuka tidak ikut ditandai.
    assert client.post(f"{url}/read", json={"up_to": other.id}).status_code == 204
    db.expire_all()
    assert first.read_at is not None and other.read_at is None and last.read_at is None
    assert client.get(f"{url}/unread").json() == {"count": 1}
