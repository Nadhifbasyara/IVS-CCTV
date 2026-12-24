from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.cli import create_superadmin
from app.models import LoginAttempt, LoginSession, Role, User
from app.security import hash_password
from tests.helpers import PASSWORD, login_as

HASH = hash_password(PASSWORD)


@pytest.fixture
def budi(make_user, make_store):
    return make_user(store=make_store("Toko A"), username="budi", password_hash=HASH)


def login(client, username="budi", password=PASSWORD):
    return client.post("/api/login", json={"username": username, "password": password})


def test_login_sets_httponly_cookie(client, budi):
    response = login(client, "Budi")
    assert response.status_code == 200
    assert response.json() == {
        "id": budi.id,
        "name": "budi",
        "username": "budi",
        "role": "employee",
        "store": {
            "id": budi.store_id,
            "name": "Toko A",
            "opens_at": None,
            "closes_at": None,
            "timezone": "Asia/Jakarta",
        },
    }
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/" in cookie
    assert f"max-age={30 * 24 * 3600}" in cookie and "secure" not in cookie
    assert client.get("/api/me").json()["username"] == "budi"


def test_me_without_login_is_401(client):
    response = client.get("/api/me")
    assert (response.status_code, response.json()) == (401, {"detail": "Silakan masuk dulu"})


def test_logout_ends_session(client, db, budi):
    login(client)
    token = client.cookies["ivs_session"]
    assert client.post("/api/logout").status_code == 204
    client.cookies.set("ivs_session", token)
    assert client.get("/api/me").status_code == 401


def test_expired_session_is_401(client, db, budi):
    login_as(client, db, budi)
    db.query(LoginSession).update({"expires_at": datetime.now(UTC) - timedelta(seconds=1)})
    db.commit()
    assert client.get("/api/me").status_code == 401


def test_wrong_password_and_unknown_user_look_the_same(client, budi):
    wrong, unknown = login(client, password="salah-sekali"), login(client, "tidakada")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "Username atau kata sandi salah"}


def test_sixth_attempt_blocked(client, db, budi, make_user):
    make_user(role=Role.superadmin, username="lain", password_hash=HASH)
    for _ in range(5):
        assert login(client, password="salah-sekali").status_code == 401
    blocked = login(client)
    assert blocked.status_code == 429
    assert blocked.json() == {"detail": "Terlalu banyak percobaan. Coba lagi dalam 15 menit"}
    assert login(client, "lain").status_code == 200

    db.query(LoginAttempt).update({"at": datetime.now(UTC) - timedelta(minutes=16)})
    db.commit()
    assert login(client).status_code == 200


def test_success_clears_failed_attempts(client, db, budi):
    for _ in range(4):
        login(client, password="salah-sekali")
    login(client)
    assert db.query(LoginAttempt).count() == 0


@pytest.mark.parametrize("inactive", ["user", "store"])
def test_inactive_user_or_store_cannot_login(client, db, budi, inactive):
    login(client)
    (budi if inactive == "user" else budi.store).active = False
    db.commit()
    assert client.get("/api/me").status_code == 401
    assert login(client).json() == {"detail": "Username atau kata sandi salah"}


def test_change_password_ends_other_sessions(app, client, budi):
    other = TestClient(app)
    login(client), login(other)
    wrong = client.post("/api/me/password", json={"current": "salah-sekali", "new": "sandi-baru"})
    assert (wrong.status_code, wrong.json()) == (400, {"detail": "Kata sandi sekarang salah"})
    assert client.post("/api/me/password", json={"current": PASSWORD, "new": "sandi-baru"}).status_code == 204
    assert client.get("/api/me").status_code == 200
    assert other.get("/api/me").status_code == 401
    assert login(other, password="sandi-baru").status_code == 200


def test_database_stores_no_raw_token(client, db, budi):
    login(client)
    assert db.query(LoginSession).one().token_hash != client.cookies["ivs_session"]


def test_validation_error_hides_input(client, budi):
    login(client)
    response = client.post("/api/me/password", json={"current": PASSWORD, "new": "pendek7"})
    assert response.status_code == 422
    assert response.json() == {"detail": "Kata sandi minimal 8 karakter"}
    missing = client.post("/api/login", json={"password": "rahasia-saya"})
    assert missing.status_code == 422
    assert missing.json() == {"detail": "Username wajib diisi"}


def test_create_superadmin_then_reset_password(client, db, budi):
    create_superadmin(db, "Bos", "Pak Bos", "sandi-lama")
    assert login(client, "bos", "sandi-lama").json()["role"] == "superadmin"
    create_superadmin(db, "bos", "Pak Bos", "sandi-baru")
    assert client.get("/api/me").status_code == 401
    assert login(client, "bos", "sandi-baru").status_code == 200
    assert db.query(User).filter_by(username="bos").count() == 1
    with pytest.raises(ValueError, match="bukan superadmin"):
        create_superadmin(db, "budi", "Budi", "sandi-baru")
