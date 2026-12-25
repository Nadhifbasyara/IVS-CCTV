import json
from datetime import UTC, datetime, time

import pytest

from app.models import Alert, AlertKind, DoorCrossing, Role, WorkAreaPeriod, Zone, ZoneKind, ZoneVisit
from app.zones import check_shape
from tests.conftest import SQUARE
from tests.helpers import login_as

LINE = [(0.1, 0.5), (0.9, 0.5)]
OTHER_KINDS = (ZoneKind.door, ZoneKind.table, ZoneKind.queue)


@pytest.mark.parametrize("kind, points, message", [
    ("door", LINE, None),
    ("table", SQUARE, None),
    ("table", [(0.1, 0.1), (0.5, 0.1), (0.3, 0.2), (0.5, 0.5), (0.1, 0.5)], None),  # cekung
    ("door", SQUARE, "2 titik"),
    ("door", [(0.5, 0.5), (0.51, 0.5)], "terlalu berdekatan"),
    ("table", SQUARE[:2], "3 sampai 20"),
    ("table", [(i / 21, (i / 21) ** 2) for i in range(21)], "3 sampai 20"),
    ("table", [SQUARE[0], *SQUARE], "terlalu berdekatan"),
    ("table", [*SQUARE, SQUARE[0]], "terlalu berdekatan"),
    ("table", [(0.1, 0.1), (0.4, 0.4), (0.4, 0.1), (0.1, 0.4)], "saling memotong"),
    # Sudut keempat menyentuh sisi pertama.
    ("table", [(0.1, 0.1), (0.5, 0.1), (0.5, 0.5), (0.3, 0.1), (0.1, 0.5)], "saling memotong"),
    ("table", [(0.1, 0.1), (0.3, 0.1), (0.2, 0.101)], "terlalu kecil"),
])
def test_check_shape(kind, points, message):
    if message is None:
        check_shape(ZoneKind(kind), points)
    else:
        with pytest.raises(ValueError, match=message):
            check_shape(ZoneKind(kind), points)


@pytest.fixture
def shop(client, db, make_store, make_user, make_camera):
    """Toko dengan satu kamera, dan adminnya sudah masuk."""
    store = make_store()
    login_as(client, db, make_user(Role.admin, store))
    return store, make_camera(store)


def body(**changes):
    return {"name": "Meja 1", "kind": "table", "points": SQUARE, **changes}


@pytest.mark.parametrize("bad", [-0.01, 1.01, float("nan")])
def test_points_outside_image_rejected(client, shop, bad):
    _, camera = shop
    content = json.dumps(body(points=[(bad, 0.1), *SQUARE[1:]]))
    response = client.post(
        f"/api/cameras/{camera.id}/zones", content=content, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422
    assert response.json()["detail"] == "Titik zona tidak valid"


def test_bad_shape_message_reaches_user(client, shop):
    _, camera = shop
    response = client.post(f"/api/cameras/{camera.id}/zones", json=body(kind="door"))
    assert (response.status_code, response.json()["detail"]) == (422, "Pintu harus berupa garis dengan 2 titik")


@pytest.mark.parametrize("role, own, read, write", [
    (Role.superadmin, False, 200, None),
    (Role.admin, True, 200, None),
    (Role.employee, True, 200, 403),
    (Role.admin, False, 404, 404),
    (Role.employee, False, 404, 404),
])
def test_zone_roles(client, db, make_store, make_user, make_camera, make_zone, role, own, read, write):
    store, other = make_store(), make_store()
    camera = make_camera(store)
    zone = make_zone(camera)
    home = None if role is Role.superadmin else store if own else other
    login_as(client, db, make_user(role, home))
    assert client.get(f"/api/stores/{store.id}/zones").status_code == read
    assert client.post(f"/api/cameras/{camera.id}/zones", json=body(name="Baru")).status_code == (write or 201)
    assert client.patch(f"/api/zones/{zone.id}", json={"name": "Lain"}).status_code == (write or 200)
    assert client.delete(f"/api/zones/{zone.id}").status_code == (write or 204)


def test_zone_list_covers_only_that_store(client, shop, make_store, make_camera, make_zone):
    store, camera = shop
    zone = make_zone(camera, name="Meja 1")
    make_zone(make_camera(make_store()))
    assert client.get(f"/api/stores/{store.id}/zones").json() == [
        {
            "id": zone.id,
            "camera_id": camera.id,
            "name": "Meja 1",
            "kind": "table",
            "points": [list(p) for p in SQUARE],
            "alert_after_minutes": 5,
            "empty_after_seconds": 10,
            "queue_limit": 5,
            "starts_at": None,
            "ends_at": None,
        }
    ]


def test_zone_name_unique_per_store(client, shop, make_store, make_camera, make_zone):
    store, camera = shop
    make_zone(make_camera(make_store()), name="Meja 1")
    assert client.post(f"/api/cameras/{camera.id}/zones", json=body()).status_code == 201
    response = client.post(f"/api/cameras/{make_camera(store).id}/zones", json=body())
    assert (response.status_code, response.json()["detail"]) == (409, "Nama zona sudah dipakai di toko ini")


def test_patch_checks_shape_against_stored_kind(client, db, shop, make_zone):
    zone = make_zone(shop[1], kind=ZoneKind.door, points=LINE)
    assert client.patch(f"/api/zones/{zone.id}", json={"points": SQUARE}).status_code == 422
    db.refresh(zone)
    assert zone.points == [list(p) for p in LINE]
    moved = [[0.2, 0.5], [0.8, 0.5]]
    assert client.patch(f"/api/zones/{zone.id}", json={"points": moved}).json()["points"] == moved


def test_kind_cannot_change(client, shop, make_zone):
    response = client.patch(f"/api/zones/{make_zone(shop[1]).id}", json={"kind": "queue"})
    assert (response.status_code, response.json()["detail"]) == (422, "Jenis zona tidak bisa diganti")


def test_deleting_camera_deletes_zones(client, db, shop, make_zone):
    make_zone(shop[1])
    assert client.delete(f"/api/cameras/{shop[1].id}").status_code == 204
    assert db.query(Zone).count() == 0


@pytest.fixture
def area(shop, make_zone):
    return make_zone(shop[1], name="Kasir", kind=ZoneKind.work_area)


@pytest.mark.parametrize("changes, status", [
    ({"alert_after_minutes": 0}, 422),
    ({"alert_after_minutes": 1}, 200),
    ({"alert_after_minutes": 120}, 200),
    ({"alert_after_minutes": 121}, 422),
    ({"empty_after_seconds": 4}, 422),
    ({"empty_after_seconds": 5}, 200),
    ({"empty_after_seconds": 60}, 200),
    ({"empty_after_seconds": 61}, 422),
])
def test_zone_settings_limits(client, area, changes, status):
    response = client.patch(f"/api/zones/{area.id}", json=changes)
    assert response.status_code == status
    if status == 200:
        assert changes.items() <= response.json().items()


def test_zone_hours_come_in_pairs(client, db, area):
    url = f"/api/zones/{area.id}"
    message = "Isi jam mulai dan jam selesai, atau kosongkan keduanya"
    half = client.patch(url, json={"starts_at": "08:00"})
    assert (half.status_code, half.json()["detail"]) == (422, message)
    assert client.patch(url, json={"starts_at": "08:00", "ends_at": "17:00"}).status_code == 200
    # Yang sudah tersimpan ikut dihitung.
    assert client.patch(url, json={"ends_at": None}).status_code == 422
    assert client.patch(url, json={"ends_at": "18:00"}).status_code == 200
    db.refresh(area)
    assert (area.starts_at, area.ends_at) == (time(8), time(18))
    assert client.patch(url, json={"starts_at": None, "ends_at": None}).status_code == 200


def test_settings_only_for_work_area(client, shop, make_zone):
    response = client.patch(f"/api/zones/{make_zone(shop[1]).id}", json={"alert_after_minutes": 5})
    assert (response.status_code, response.json()["detail"]) == (422, "Pengaturan ini hanya untuk area kerja")


def test_internal_zones(client, shop, make_store, make_camera, make_zone):
    store, camera = shop
    area = make_zone(camera, kind=ZoneKind.work_area, empty_after_seconds=20)
    others = [make_zone(camera, kind=kind, points=LINE if kind is ZoneKind.door else SQUARE) for kind in OTHER_KINDS]
    make_zone(make_camera(store, enabled=False), kind=ZoneKind.work_area)
    make_zone(make_camera(make_store(active=False)), kind=ZoneKind.work_area)
    assert client.get("/internal/zones").status_code == 401
    assert client.get("/internal/zones", headers={"Authorization": "Bearer rahasia"}).json() == [
        {
            "id": zone.id,
            "path": camera.path,
            "kind": zone.kind,
            "points": [list(p) for p in zone.points],
            "empty_after_seconds": zone.empty_after_seconds,
        }
        for zone in (area, *others)
    ]
    assert area.empty_after_seconds == 20


def test_deleting_zone_keeps_alert(client, db, shop, area, make_period):
    now = datetime(2026, 12, 24, 3, tzinfo=UTC)
    period = make_period(area, "empty", now, now)
    alert = Alert(
        store_id=shop[0].id,
        kind=AlertKind.area_empty,
        camera_id=shop[1].id,
        zone_id=area.id,
        period_id=period.id,
        subject="Kasir",
        source="sample",
        started_at=now,
        opened_at=now,
    )
    db.add(alert)
    db.commit()
    assert client.delete(f"/api/zones/{area.id}").status_code == 204
    assert db.query(WorkAreaPeriod).count() == 0
    db.refresh(alert)
    assert (alert.subject, alert.zone_id, alert.period_id) == ("Kasir", None, None)


def test_create_work_area_with_settings(client, shop):
    url = f"/api/cameras/{shop[1].id}/zones"
    hours = {"starts_at": "08:00:00", "ends_at": "17:00:00"}
    settings = {"alert_after_minutes": 3, "empty_after_seconds": 20, **hours}
    created = client.post(url, json=body(kind="work_area", **settings))
    assert created.status_code == 201 and settings.items() <= created.json().items()
    assert client.post(url, json=body(name="B", kind="work_area", starts_at="08:00")).status_code == 422
    assert client.post(url, json=body(name="C", alert_after_minutes=3)).status_code == 422


@pytest.mark.parametrize("limit, status", [(1, 422), (2, 200), (50, 200), (51, 422)])
def test_queue_limit(client, shop, make_zone, limit, status):
    queue = make_zone(shop[1], kind=ZoneKind.queue)
    response = client.patch(f"/api/zones/{queue.id}", json={"queue_limit": limit})
    assert response.status_code == status
    if status == 200:
        assert response.json()["queue_limit"] == limit


@pytest.mark.parametrize("kind", [ZoneKind.table, ZoneKind.work_area])
def test_queue_limit_only_for_queue(client, shop, make_zone, kind):
    response = client.patch(f"/api/zones/{make_zone(shop[1], kind=kind).id}", json={"queue_limit": 5})
    assert (response.status_code, response.json()["detail"]) == (422, "Pengaturan ini hanya untuk antrean")


def test_create_queue_with_limit(client, shop):
    response = client.post(f"/api/cameras/{shop[1].id}/zones", json=body(kind="queue", queue_limit=8))
    assert (response.status_code, response.json()["queue_limit"]) == (201, 8)


def test_deleting_zone_deletes_visits(client, db, shop, make_zone, make_visit, make_crossing):
    now = datetime(2026, 12, 25, 3, tzinfo=UTC)
    table, door = make_zone(shop[1]), make_zone(shop[1], kind=ZoneKind.door, points=LINE)
    make_visit(table, now, now)
    make_crossing(door, now)
    for zone in (table, door):
        assert client.delete(f"/api/zones/{zone.id}").status_code == 204
    assert db.query(ZoneVisit).count() == db.query(DoorCrossing).count() == 0
