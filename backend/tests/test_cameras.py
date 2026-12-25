import pytest

from app.models import Camera, Role
from tests.helpers import login_as

SECRET_URL = "rtsp://admin:p%40ss%231@192.168.1.10:554/Streaming/101"


@pytest.fixture
def store(make_store):
    return make_store()


@pytest.fixture
def admin(client, db, make_user, store):
    user = make_user(role=Role.admin, store=store)
    login_as(client, db, user)
    return user


def add(client, store, name="Kasir", rtsp_url=SECRET_URL):
    return client.post(f"/api/stores/{store.id}/cameras", json={"name": name, "rtsp_url": rtsp_url})


def test_password_with_encoded_characters_kept(client, media, store, admin):
    created = add(client, store)
    assert created.status_code == 201
    assert created.json() == {
        "id": 1,
        "name": "Kasir",
        "host": "192.168.1.10",
        "enabled": True,
        "status": "offline",
        "modules": ["pelanggan", "pegawai"],
    }
    assert media.paths == {"cam-1": SECRET_URL}


def test_rtsp_url_never_returned(client, store, admin):
    responses = [
        add(client, store),
        add(client, store),
        client.get(f"/api/stores/{store.id}/cameras"),
        client.patch("/api/cameras/1", json={"rtsp_url": SECRET_URL + "2"}),
        add(client, store, "Dapur", "http://admin:p%40ss%231@192.168.1.10/"),
    ]
    assert [r.status_code for r in responses] == [201, 409, 200, 200, 422]
    for response in responses:
        assert "p%40ss" not in response.text and "Streaming" not in response.text and "admin:" not in response.text


@pytest.mark.parametrize("url", ["http://10.0.0.1/1", "file:///etc/passwd", "publisher", "rtsp:///tanpa-host"])
def test_only_rtsp_addresses(client, store, admin, url):
    response = add(client, store, rtsp_url=url)
    assert response.status_code == 422
    assert response.json() == {"detail": "Alamat harus diawali rtsp:// atau rtsps:// dan memuat alamat kamera"}


@pytest.mark.parametrize("url", ["rtsp://u:p#ss@10.0.0.1/1", "rtsp://10.0.0.1/a b", "rtsp://10.0.0.1:abc/1"])
def test_unencoded_characters_explained(client, store, admin, url):
    response = add(client, store, rtsp_url=url)
    assert response.status_code == 422
    assert "%40" in response.json()["detail"]


def test_same_camera_name_in_two_stores(client, db, store, make_store, make_user):
    login_as(client, db, make_user(role=Role.superadmin))
    assert add(client, store).status_code == 201
    assert add(client, make_store()).status_code == 201


def test_status_and_edit(client, media, store, admin):
    add(client, store)
    media.ready = {"cam-1"}
    assert client.get(f"/api/stores/{store.id}/cameras").json()[0]["status"] == "online"
    assert client.patch("/api/cameras/1", json={"name": "Depan"}).json()["name"] == "Depan"
    assert media.paths == {"cam-1": SECRET_URL}
    off = client.patch("/api/cameras/1", json={"enabled": False}).json()
    assert (off["enabled"], off["status"], media.paths) == (False, "offline", {})


def test_delete_camera(client, db, media, store, admin):
    add(client, store)
    assert client.delete("/api/cameras/1").status_code == 204
    assert db.query(Camera).count() == 0 and media.paths == {}


def test_deactivating_store_removes_cameras(client, db, media, store, make_user, make_camera):
    login_as(client, db, make_user(role=Role.superadmin))
    add(client, store)
    client.patch(f"/api/stores/{store.id}", json={"active": False})
    assert media.paths == {}


def test_employee_cannot_edit_camera(client, db, store, make_user, make_camera):
    camera = make_camera(store)
    login_as(client, db, make_user(store=store))
    assert client.get(f"/api/stores/{store.id}/cameras").status_code == 200
    assert add(client, store).status_code == 403
    assert client.patch(f"/api/cameras/{camera.id}", json={"name": "X"}).status_code == 403
    assert client.delete(f"/api/cameras/{camera.id}").status_code == 403


def test_other_store_camera_is_404(client, admin, make_store, make_camera):
    camera = make_camera(make_store())
    assert client.get(f"/api/stores/{camera.store_id}/cameras").status_code == 404
    assert client.patch(f"/api/cameras/{camera.id}", json={"name": "X"}).status_code == 404
    assert client.delete(f"/api/cameras/{camera.id}").status_code == 404


def test_camera_saved_when_media_server_down(client, media, store, admin):
    media.down = True
    created = add(client, store)
    assert (created.status_code, created.json()["status"]) == (201, "unknown")


@pytest.mark.parametrize("modules, saved", [
    (["pelanggan"], ["pelanggan"]),
    ([], []),
    (["pegawai", "pelanggan", "pegawai"], ["pelanggan", "pegawai"]),
])
def test_camera_modules(client, store, admin, modules, saved):
    add(client, store)
    assert client.patch("/api/cameras/1", json={"modules": modules}).json()["modules"] == saved
    assert client.get(f"/api/stores/{store.id}/cameras").json()[0]["modules"] == saved


def test_unknown_camera_module(client, store, admin):
    add(client, store)
    response = client.patch("/api/cameras/1", json={"modules": ["pelanggan", "lain"]})
    assert (response.status_code, response.json()["detail"]) == (422, "Modul tidak dikenal")
