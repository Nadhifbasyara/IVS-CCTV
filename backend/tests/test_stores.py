import pytest

from app.models import LoginSession, Role
from tests.helpers import login_as

NEW = {"name": "Toko Baru", "address": "Jl. Mawar 1", "opens_at": "08:00", "closes_at": "22:00"}


@pytest.fixture
def superadmin(client, db, make_user):
    user = make_user(role=Role.superadmin)
    login_as(client, db, user)
    return user


def test_superadmin_creates_and_edits_store(client, superadmin):
    created = client.post("/api/stores", json=NEW)
    assert created.status_code == 201
    store = created.json()
    assert store == {
        "id": store["id"],
        "name": "Toko Baru",
        "address": "Jl. Mawar 1",
        "opens_at": "08:00:00",
        "closes_at": "22:00:00",
        "timezone": "Asia/Jakarta",
        "active": True,
    }
    changed = client.patch(f"/api/stores/{store['id']}", json={"name": "Toko Lama", "opens_at": None}).json()
    assert (changed["name"], changed["opens_at"], changed["address"]) == ("Toko Lama", None, "Jl. Mawar 1")


@pytest.mark.parametrize("role", [Role.admin, Role.employee])
def test_only_superadmin_creates_or_edits_store(client, db, make_store, make_user, role):
    store = make_store()
    login_as(client, db, make_user(role=role, store=store))
    assert client.post("/api/stores", json=NEW).status_code == 403
    assert client.patch(f"/api/stores/{store.id}", json={"name": "X"}).status_code == 403


def test_store_list_is_scoped(client, db, make_store, make_user):
    a, _ = make_store("A"), make_store("B")
    for user, expected in [
        (make_user(role=Role.superadmin), ["A", "B"]),
        (make_user(role=Role.admin, store=a), ["A"]),
        (make_user(store=a), ["A"]),
    ]:
        login_as(client, db, user)
        assert [store["name"] for store in client.get("/api/stores").json()] == expected


def test_deactivating_store_ends_its_users_sessions(client, db, make_store, make_user, superadmin):
    a, b = make_store(), make_store()
    for store in (a, b):
        login_as(client, db, make_user(store=store))
    login_as(client, db, superadmin)
    assert client.patch(f"/api/stores/{a.id}", json={"active": False}).json()["active"] is False
    left = {session.user.store_id for session in db.query(LoginSession)}
    assert left == {None, b.id}


@pytest.mark.parametrize(
    "body, detail",
    [
        ({"timezone": "Mars/Olympus"}, "Zona waktu tidak dikenal"),
        ({"name": "  "}, "Nama wajib diisi"),
        ({"name": None}, "Nama tidak valid"),
    ],
)
def test_bad_store_fields_rejected(client, make_store, superadmin, body, detail):
    response = client.patch(f"/api/stores/{make_store().id}", json=body)
    assert (response.status_code, response.json()) == (422, {"detail": detail})


def test_duplicate_store_name(client, make_store, superadmin):
    make_store("Toko Baru")
    response = client.post("/api/stores", json=NEW)
    assert (response.status_code, response.json()) == (409, {"detail": "Nama toko sudah dipakai"})
