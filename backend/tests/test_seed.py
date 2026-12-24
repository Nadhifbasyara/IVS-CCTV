from dataclasses import replace

import pytest

from app.cli import seed_sample
from app.models import Camera, Store, User, Zone


def test_seed_twice_makes_no_duplicates(client, db, settings):
    seed_sample(db, settings, "sandi-contoh")
    seed_sample(db, settings, "sandi-contoh")
    assert db.query(Store).count() == 2
    assert {(u.username, u.role.value, u.store and u.store.name) for u in db.query(User)} == {
        ("super", "superadmin", None),
        ("admin-a", "admin", "Toko A"),
        ("pegawai-a", "employee", "Toko A"),
        ("admin-b", "admin", "Toko B"),
    }
    assert {(c.store.name, c.name, c.rtsp_url) for c in db.query(Camera)} == {
        ("Toko A", "Kamera Uji", "rtsp://publisher:kirim@mediamtx:8554/test/marker"),
        ("Toko A", "Area Makan", "rtsp://publisher:kirim@mediamtx:8554/test/resto1"),
        ("Toko B", "Kasir", "rtsp://publisher:kirim@mediamtx:8554/test/resto1"),
    }
    login = client.post("/api/login", json={"username": "admin-b", "password": "sandi-contoh"})
    assert login.json()["store"]["name"] == "Toko B"


def test_seed_refused_on_real_server(db, settings):
    with pytest.raises(ValueError, match="hanya untuk laptop"):
        seed_sample(db, replace(settings, cookie_secure=True), "sandi-contoh")


def test_seed_keeps_edited_zones(db, settings):
    seed_sample(db, settings, "sandi-contoh")
    assert {(z.name, z.kind.value, z.camera.name) for z in db.query(Zone)} == {
        ("Pintu depan", "door", "Area Makan"),
        ("Meja 1", "table", "Area Makan"),
        ("Kasir", "work_area", "Area Makan"),
    }
    table = db.query(Zone).filter_by(name="Meja 1").one()
    moved = [[0.1, 0.1], [0.2, 0.1], [0.2, 0.2]]
    table.points = moved
    db.commit()
    seed_sample(db, settings, "sandi-contoh")
    db.refresh(table)
    assert table.points == moved
    assert db.query(Zone).count() == 3
