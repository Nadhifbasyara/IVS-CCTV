import pytest

from app.models import LoginSession, Role, User
from app.security import verify_password
from tests.helpers import login_as


def body(**fields):
    return {"name": "Sari", "username": "sari", "password": "sandi-sari", "role": "employee"} | fields


@pytest.fixture
def store(make_store):
    return make_store()


@pytest.fixture
def admin(client, db, make_user, store):
    user = make_user(role=Role.admin, store=store)
    login_as(client, db, user)
    return user


@pytest.mark.parametrize("role, status", [("employee", 201), ("admin", 403), ("superadmin", 422)])
def test_admin_creates_employee_only(client, store, admin, role, status):
    assert client.post(f"/api/stores/{store.id}/users", json=body(role=role)).status_code == status


def test_created_user_belongs_to_store_and_hides_hash(client, db, store, admin):
    created = client.post(f"/api/stores/{store.id}/users", json=body(username="Sari")).json()
    assert created == {"id": created["id"], "name": "Sari", "username": "sari", "role": "employee", "active": True}
    user = db.get(User, created["id"])
    assert user.store_id == store.id and verify_password(user.password_hash, "sandi-sari")
    assert [u["username"] for u in client.get(f"/api/stores/{store.id}/users").json()] == [admin.username, "sari"]


def test_superadmin_creates_admin(client, db, store, make_user):
    login_as(client, db, make_user(role=Role.superadmin))
    assert client.post(f"/api/stores/{store.id}/users", json=body(role="admin")).json()["role"] == "admin"
    assert client.post("/api/stores/99/users", json=body(username="lain")).status_code == 404


def test_admin_cannot_touch_admin_or_other_store(client, store, admin, make_store, make_user):
    colleague = make_user(role=Role.admin, store=store)
    stranger = make_user(store=make_store())
    boss = make_user(role=Role.superadmin)
    for user, status in [(colleague, 403), (stranger, 404), (boss, 404)]:
        assert client.patch(f"/api/users/{user.id}", json={"name": "X"}).status_code == status
        assert client.post(f"/api/users/{user.id}/password", json={"new": "sandi-baru"}).status_code == status
    assert client.get(f"/api/stores/{stranger.store_id}/users").status_code == 404


def test_employee_cannot_see_or_edit_users(client, db, store, make_user):
    user = make_user(store=store)
    login_as(client, db, user)
    assert client.get(f"/api/stores/{store.id}/users").status_code == 403
    assert client.post(f"/api/stores/{store.id}/users", json=body()).status_code == 403
    assert client.patch(f"/api/users/{user.id}", json={"name": "X"}).status_code == 403


def test_nobody_deactivates_self(client, db, make_user):
    boss = make_user(role=Role.superadmin)
    login_as(client, db, boss)
    response = client.patch(f"/api/users/{boss.id}", json={"active": False})
    assert (response.status_code, response.json()) == (409, {"detail": "Akun sendiri tidak bisa dinonaktifkan"})


def sessions_of(db, user):
    return db.query(LoginSession).filter_by(user_id=user.id).count()


def test_deactivating_user_ends_sessions(client, db, store, make_user, admin):
    employee = make_user(store=store)
    login_as(client, db, employee)
    login_as(client, db, admin)
    assert client.patch(f"/api/users/{employee.id}", json={"name": "Baru"}).json()["name"] == "Baru"
    assert sessions_of(db, employee) == 1
    assert client.patch(f"/api/users/{employee.id}", json={"active": False}).json()["active"] is False
    assert sessions_of(db, employee) == 0 and sessions_of(db, admin) > 0


def test_password_reset_ends_all_sessions_of_that_user(client, db, store, make_user, admin):
    employee = make_user(store=store)
    login_as(client, db, employee)
    login_as(client, db, admin)
    assert client.post(f"/api/users/{employee.id}/password", json={"new": "sandi-baru"}).status_code == 204
    assert sessions_of(db, employee) == 0
    db.refresh(employee)
    assert verify_password(employee.password_hash, "sandi-baru")


def test_duplicate_username_message(client, store, admin, make_user, make_store):
    make_user(store=make_store(), username="sari")
    response = client.post(f"/api/stores/{store.id}/users", json=body(username="SARI"))
    assert (response.status_code, response.json()) == (409, {"detail": "Username sudah dipakai"})


@pytest.mark.parametrize("username", ["ab", "dua kata", "a@b.com"])
def test_username_format(client, store, admin, username):
    response = client.post(f"/api/stores/{store.id}/users", json=body(username=username))
    assert response.status_code == 422
    assert response.json()["detail"].startswith("Username 3-50 karakter")


def test_telegram_on_for_admin_only(make_store, make_user):
    store = make_store()
    assert make_user(Role.admin, store).telegram_enabled
    assert not make_user(Role.employee, store).telegram_enabled
    assert not make_user(Role.superadmin).telegram_enabled
