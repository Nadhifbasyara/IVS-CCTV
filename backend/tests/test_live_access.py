import json
import time
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import create_app
from app.models import Role
from app.viewers import TICKET_SECONDS, Viewers
from tests.helpers import login_as

INGEST = {"Authorization": "Bearer rahasia"}


def ask(client, action="read", path="cam-1", protocol="webrtc", user="", password="", token="", media_id="m1"):
    return client.post(
        "/internal/media/auth",
        json={
            "ip": "10.0.0.9",
            "user": user,
            "password": password,
            "token": token,
            "action": action,
            "path": path,
            "protocol": protocol,
            "id": media_id,
            "query": "",
            "userAgent": "",
        },
    )


@pytest.fixture
def store(make_store):
    return make_store()


@pytest.fixture
def camera(store, make_camera):
    return make_camera(store)


@pytest.fixture
def employee(client, db, store, make_user, camera):
    user = make_user(store=store)
    login_as(client, db, user)
    return user


def ticket(client, camera):
    return client.post(f"/api/cameras/{camera.id}/live").json()["token"]


ENGINE = {"user": "engine", "password": "media", "protocol": "rtsp"}
PUBLISHER = {"user": "publisher", "password": "kirim", "protocol": "rtsp"}


@pytest.mark.parametrize(
    "request_, allowed",
    [
        (ENGINE, True),
        (ENGINE | {"password": "salah"}, False),
        (ENGINE | {"protocol": "webrtc"}, False),
        (ENGINE | {"path": "test/marker"}, False),
        (ENGINE | {"action": "publish"}, False),
        ({"user": "backend", "password": "media", "action": "api", "path": "", "protocol": "", "media_id": None}, True),
        ({"user": "backend", "password": "", "action": "api", "path": "", "protocol": "", "media_id": None}, False),
        ({"user": "backend", "password": "media", "action": "read"}, False),
        (PUBLISHER | {"action": "publish", "path": "test/marker"}, True),
        (PUBLISHER | {"action": "read", "path": "test/marker"}, True),
        (PUBLISHER | {"action": "publish", "path": "cam-1"}, False),
        (PUBLISHER | {"action": "read", "path": "cam-1"}, False),
        ({}, False),
        ({"protocol": "rtsp"}, False),
    ],
)
def test_media_auth_table(client, request_, allowed):
    assert ask(client, **request_).status_code == (200 if allowed else 401)


def test_ticket_opens_only_its_camera(client, store, camera, employee, make_camera):
    other = make_camera(store)
    live = client.post(f"/api/cameras/{camera.id}/live").json()
    assert live["whep_url"] == f"http://localhost:8889/{camera.path}/whep"
    allowed = ask(client, path=camera.path, token=live["token"])
    assert allowed.status_code == 200
    expires = datetime.fromisoformat(allowed.json()["expireAt"])
    assert timedelta(minutes=59) < expires - datetime.now(UTC) <= timedelta(hours=1)
    assert ask(client, path=other.path, token=live["token"]).status_code == 401
    assert ask(client, path=camera.path, token=live["token"], protocol="rtsp").status_code == 401
    assert ask(client, path=camera.path, token=live["token"], action="publish").status_code == 401


def test_ticket_expires():
    now = [0.0]
    viewers = Viewers(kick=lambda _id: None, clock=lambda: now[0])
    token = viewers.issue_ticket("s", "cam-1")
    now[0] = TICKET_SECONDS - 1
    assert viewers.redeem(token, "cam-1") == "s"
    now[0] = TICKET_SECONDS + 1
    assert viewers.redeem(token, "cam-1") is None


def test_live_ticket_other_store_is_404(client, employee, make_store, make_camera):
    camera = make_camera(make_store())
    assert client.post(f"/api/cameras/{camera.id}/live").status_code == 404


def test_disabled_camera_gives_no_ticket(client, db, camera, employee):
    camera.enabled = False
    db.commit()
    response = client.post(f"/api/cameras/{camera.id}/live")
    assert (response.status_code, response.json()) == (409, {"detail": "Kamera sedang dinonaktifkan"})


def closed_code(client, url, **kwargs):
    with pytest.raises(WebSocketDisconnect) as closed:
        with client.websocket_connect(url, **kwargs) as ws:
            ws.receive_text()
    return closed.value.code


def test_boxes_socket_other_store_closed_1008(client, employee, make_store, make_camera):
    camera = make_camera(make_store())
    assert closed_code(client, f"/ws/boxes/{camera.id}") == 1008
    assert closed_code(client, "/ws/boxes/99") == 1008


def test_boxes_socket_without_login_closed_1008(client, camera):
    assert closed_code(client, f"/ws/boxes/{camera.id}") == 1008


def packet(path, t_ms=1, source="deepstream"):
    return json.dumps({"camera": path, "source": source, "t_ms": t_ms, "rtp": 9, "boxes": []})


def test_viewer_gets_boxes_of_own_camera(client, camera, employee):
    with (
        client.websocket_connect(f"/ws/boxes/{camera.id}") as viewer,
        client.websocket_connect("/internal/ingest", headers=INGEST) as engine,
    ):
        engine.send_text(packet("cam-77"))
        engine.send_text("{rusak")
        engine.send_text(packet(camera.path, 5))
        assert viewer.receive_json()["t_ms"] == 5


@pytest.mark.parametrize("role, shown", [(Role.employee, None), (Role.admin, 7), (Role.superadmin, 7)])
def test_person_numbers_are_not_sent_to_employees(client, db, store, camera, make_user, role, shown):
    login_as(client, db, make_user(role=role, store=None if role is Role.superadmin else store))
    box = {"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.4, "conf": 0.9, "track_id": 3, "zone": None, "person": 7}
    with (
        client.websocket_connect(f"/ws/boxes/{camera.id}") as viewer,
        client.websocket_connect("/internal/ingest", headers=INGEST) as engine,
    ):
        engine.send_text(json.dumps(json.loads(packet(camera.path)) | {"boxes": [box]}))
        assert viewer.receive_json()["boxes"] == [box | {"person": shown}]


def watch(client, camera, media_id):
    assert ask(client, path=camera.path, token=ticket(client, camera), media_id=media_id).status_code == 200


def test_deactivated_user_is_disconnected(client, db, media, camera, employee, make_user):
    watch(client, camera, "video-1")
    leftover = ticket(client, camera)
    boss = make_user(role=Role.superadmin)
    with client.websocket_connect(f"/ws/boxes/{camera.id}") as viewer:
        login_as(client, db, boss)
        client.patch(f"/api/users/{employee.id}", json={"active": False})
        with pytest.raises(WebSocketDisconnect) as closed:
            viewer.receive_text()
    assert closed.value.code == 1008
    assert media.kicked == ["video-1"]
    assert ask(client, path=camera.path, token=leftover).status_code == 401


def test_logout_disconnects_only_that_session(client, db, media, camera, employee, make_user, store):
    watch(client, camera, "milik-pegawai")
    login_as(client, db, make_user(store=store))
    watch(client, camera, "milik-lain")
    client.post("/api/logout")
    assert media.kicked == ["milik-lain"]


@pytest.mark.parametrize("change", ["disable", "delete"])
def test_camera_gone_closes_boxes(client, db, camera, make_user, change):
    login_as(client, db, make_user(role=Role.superadmin))
    with client.websocket_connect(f"/ws/boxes/{camera.id}") as viewer:
        if change == "disable":
            client.patch(f"/api/cameras/{camera.id}", json={"enabled": False})
        else:
            client.delete(f"/api/cameras/{camera.id}")
        with pytest.raises(WebSocketDisconnect):
            viewer.receive_text()


def test_failed_kick_is_retried(db, settings, media, camera, make_user, store):
    """Loop latar belakang yang asli: pemutusan yang gagal diulang dalam batas 5 detik."""
    with TestClient(create_app(settings, media=media, background=True)) as client:
        login_as(client, db, make_user(store=store))
        watch(client, camera, "video-1")
        media.down = True
        assert client.post("/api/logout").status_code == 204
        assert media.kicked == []
        media.down = False
        deadline = time.monotonic() + 4
        while not media.kicked and time.monotonic() < deadline:
            time.sleep(0.05)
        assert media.kicked == ["video-1"]
        time.sleep(1.5)
        assert media.kicked == ["video-1"]


def test_ticket_issued_during_revocation_is_refused(client, db, camera, employee):
    """Tiket terbit tepat setelah pemutusan berjalan, jadi tidak ikut terhapus."""
    token = ticket(client, camera)
    employee.active = False
    db.commit()
    assert ask(client, path=camera.path, token=token).status_code == 401


def test_ticket_refused_after_camera_disabled(client, db, camera, employee):
    token = ticket(client, camera)
    camera.enabled = False
    db.commit()
    assert ask(client, path=camera.path, token=token).status_code == 401


def test_deactivated_store_is_disconnected(client, db, media, store, camera, employee, make_user):
    watch(client, camera, "video-1")
    with client.websocket_connect(f"/ws/boxes/{camera.id}") as viewer:
        login_as(client, db, make_user(role=Role.superadmin))
        client.patch(f"/api/stores/{store.id}", json={"active": False})
        with pytest.raises(WebSocketDisconnect) as closed:
            viewer.receive_text()
    assert closed.value.code == 1008
    assert media.kicked == ["video-1"]


def test_internal_endpoints_need_token(client, make_store, make_camera):
    camera = make_camera(make_store(timezone="Asia/Jayapura"), modules=["pegawai"])
    make_camera(make_store(), enabled=False)
    assert client.get("/internal/cameras").status_code == 401
    assert client.get("/internal/cameras", headers={"Authorization": "Bearer salah"}).status_code == 401
    assert client.get("/internal/cameras", headers=INGEST).json() == [
        {
            "path": camera.path,
            "rtsp_url": f"rtsp://mediamtx:8554/{camera.path}",
            "modules": ["pegawai"],
            "timezone": "Asia/Jayapura",
            "day_starts_at": "00:00:00",
        }
    ]
    assert closed_code(client, "/internal/ingest") == 1008
    assert closed_code(client, "/internal/ingest", headers={"Authorization": "Bearer salah"}) == 1008
