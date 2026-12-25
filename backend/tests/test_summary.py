"""Keadaan sekarang di halaman Ringkasan, dan hak akses ketiga endpoint-nya."""

from datetime import UTC, datetime, timedelta

import pytest

from app.customers import summary
from app.models import Role, ZoneKind
from tests.helpers import login_as

NOW = datetime(2026, 12, 24, 5, tzinfo=UTC)


def ago(seconds=0, **parts):
    return NOW - timedelta(seconds=seconds, **parts)


@pytest.fixture
def store(make_store):
    return make_store()


@pytest.fixture
def camera(store, make_camera):
    return make_camera(store)


@pytest.fixture
def watched(camera, make_hour):
    return make_hour(camera, ago(), observed_seconds=5, observed_at=ago(5))


def counts(answer):
    return answer.tables.occupied, answer.tables.total, answer.tables.unknown


def test_tables_now(db, store, camera, watched, make_zone, make_visit):
    first, second, _third = (make_zone(camera) for _ in range(3))
    make_visit(first, ago(600), ago(3), state="open", observed_at=ago(1))
    make_visit(second, ago(600), ago(60))
    assert counts(summary(db, store, NOW)) == (1, 3, 0)


def test_stale_open_visit_is_unknown(db, store, camera, make_zone, make_visit):
    make_visit(make_zone(camera), ago(600), ago(11), state="open")
    assert counts(summary(db, store, NOW)) == (0, 1, 1)


def test_unwatched_table_is_unknown_not_free(db, store, camera, make_zone, make_visit, make_hour):
    make_visit(make_zone(camera), ago(600), ago(300))
    make_hour(camera, ago(hours=1), observed_at=ago(26))
    assert counts(summary(db, store, NOW)) == (0, 1, 1)


def test_abandoned_visit_does_not_block_table(db, store, camera, watched, make_zone, make_visit):
    """Zona yang digambar ulang meninggalkan kunjungan terbuka yang tidak pernah diperbarui lagi."""
    make_visit(make_zone(camera), ago(600), ago(26), state="open")
    assert counts(summary(db, store, NOW)) == (0, 1, 0)


def test_disabled_camera_is_unknown(db, store, camera, watched, make_zone):
    make_zone(camera)
    camera.enabled = False
    db.commit()
    assert counts(summary(db, store, NOW)) == (0, 1, 1)


def test_queue_now(db, store, camera, make_zone, make_visit, make_hour):
    assert (summary(db, store, NOW).queue.people, summary(db, store, NOW).queue.zones) == (None, 0)
    queue = make_zone(camera, kind=ZoneKind.queue)
    assert summary(db, store, NOW).queue.people is None
    make_hour(camera, ago(), observed_at=ago(5))
    assert (summary(db, store, NOW).queue.people, summary(db, store, NOW).queue.zones) == (0, 1)
    make_visit(queue, ago(60), ago(1), state="open", person=1)
    make_visit(queue, ago(50), ago(1), state="open", person=2)
    make_visit(queue, ago(90), ago(20), person=3)
    assert summary(db, store, NOW).queue.people == 2


def test_areas_now(db, store, camera, make_zone, make_period):
    empty, occupied, _never = (make_zone(camera, kind=ZoneKind.work_area) for _ in range(3))
    make_period(empty, "empty", ago(600), ago(1))
    make_period(occupied, "occupied", ago(600), ago(1))
    answer = summary(db, store, NOW)
    assert (answer.areas.empty, answer.areas.total, answer.areas.unknown) == (1, 3, 1)
    assert answer.sample is True


@pytest.mark.parametrize("role, own, everyone, managers", [
    (Role.superadmin, False, 200, 200),
    (Role.admin, True, 200, 200),
    (Role.employee, True, 200, 403),
    (Role.admin, False, 404, 404),
    (Role.employee, False, 404, 404),
])
def test_roles(client, db, store, camera, make_store, make_user, role, own, everyone, managers):
    home = None if role is Role.superadmin else store if own else make_store()
    login_as(client, db, make_user(role, home))
    day = {"day": "2026-12-24"}
    assert client.get(f"/api/stores/{store.id}/summary").status_code == everyone
    assert client.get(f"/api/stores/{store.id}/customers", params=day).status_code == managers
    assert client.get(f"/api/cameras/{camera.id}/heatmap", params=day).status_code == managers


@pytest.mark.parametrize("day", ["", "besok", "1999-12-31", "9999-12-31"])
def test_bad_day(client, db, store, camera, make_user, day):
    login_as(client, db, make_user(Role.admin, store))
    for url in (f"/api/stores/{store.id}/customers", f"/api/cameras/{camera.id}/heatmap"):
        assert client.get(url, params={"day": day}).status_code == 422


def queue_now(db, store):
    queue = summary(db, store, NOW).queue
    return queue.people, queue.zones, queue.unknown


def test_queue_on_dead_camera_is_unknown(db, store, camera, watched, make_camera, make_zone, make_visit):
    first = make_zone(camera, kind=ZoneKind.queue)
    make_zone(make_camera(store), kind=ZoneKind.queue)
    assert queue_now(db, store) == (0, 2, 1)
    make_visit(first, ago(60), ago(1), state="open", person=1)
    assert queue_now(db, store) == (1, 2, 1)


def test_queue_just_after_camera_dropped_is_not_zero(db, store, camera, make_zone, make_visit, make_hour):
    """Lama pengamatan masih terlihat baru, tetapi orang di antreannya sudah tidak diperbarui."""
    make_hour(camera, ago(), observed_at=ago(15))
    make_visit(make_zone(camera, kind=ZoneKind.queue), ago(60), ago(15), state="open", person=1)
    assert queue_now(db, store) == (None, 1, 1)
