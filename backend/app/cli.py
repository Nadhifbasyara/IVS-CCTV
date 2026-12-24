"""Perintah di server:

python -m app.cli create-superadmin <username> <nama>
python -m app.cli seed-sample        (hanya untuk laptop)
"""

import argparse
import getpass
import os
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.access import end_sessions
from app.db import make_engine, open_session
from app.models import Camera, Role, Store, User, Zone, ZoneKind
from app.security import hash_password
from app.settings import Settings, load_settings


def create_superadmin(db: Session, username: str, name: str, password: str) -> None:
    """Jika username sudah ada, kata sandinya diganti dan akunnya diaktifkan."""
    if len(password) < 8:
        raise ValueError("Kata sandi minimal 8 karakter")
    user = db.scalar(select(User).where(User.username == username.lower()))
    if user is None:
        user = User(username=username, name=name, role=Role.superadmin)
        db.add(user)
    elif user.role is not Role.superadmin:
        raise ValueError(f"{username} sudah dipakai dan bukan superadmin")
    else:
        end_sessions(db, user_id=user.id)
    user.password_hash = hash_password(password)
    user.active = True
    db.commit()


# Letaknya mengikuti orang buatan di engine/ivs_engine/sample.py.
SAMPLE_ZONES = (
    ("Pintu depan", ZoneKind.door, [[0.17, 0.70], [0.17, 0.92]]),
    ("Meja 1", ZoneKind.table, [[0.35, 0.55], [0.60, 0.55], [0.60, 0.75], [0.35, 0.75]]),
    ("Kasir", ZoneKind.work_area, [[0.68, 0.75], [0.92, 0.75], [0.92, 0.95], [0.68, 0.95]]),
)


def seed_sample(db: Session, settings: Settings, password: str) -> None:
    """Dua toko, empat akun, tiga kamera, dan tiga zona contoh. Aman dijalankan berulang."""
    if settings.cookie_secure:
        raise ValueError("Data contoh hanya untuk laptop")
    if len(password) < 8:
        raise ValueError("SEED_PASSWORD minimal 8 karakter")

    def get_or_new(model, **key):
        found = db.scalar(select(model).filter_by(**key))
        if found is None:
            found = model(**key)
            db.add(found)
        return found

    stores = {name: get_or_new(Store, name=name) for name in ("Toko A", "Toko B")}
    db.flush()

    password_hash = hash_password(password)
    for username, name, role, store in (
        ("super", "Superadmin", Role.superadmin, None),
        ("admin-a", "Admin Toko A", Role.admin, "Toko A"),
        ("pegawai-a", "Pegawai Toko A", Role.employee, "Toko A"),
        ("admin-b", "Admin Toko B", Role.admin, "Toko B"),
    ):
        user = get_or_new(User, username=username)
        user.name, user.role, user.active = name, role, True
        user.store_id = stores[store].id if store else None
        user.password_hash = password_hash

    source = settings.media_rtsp_url.replace("://", f"://publisher:{settings.publish_password}@")
    for store, name, stream in (
        ("Toko A", "Kamera Uji", "marker"),
        ("Toko A", "Area Makan", "resto1"),
        ("Toko B", "Kasir", "resto1"),
    ):
        camera = get_or_new(Camera, store_id=stores[store].id, name=name)
        camera.rtsp_url, camera.enabled = f"{source}/test/{stream}", True
    db.flush()

    dining = db.scalars(select(Camera).filter_by(store_id=stores["Toko A"].id, name="Area Makan")).one()
    for name, kind, points in SAMPLE_ZONES:
        if db.scalar(select(Zone).filter_by(store_id=dining.store_id, name=name)) is None:
            db.add(Zone(store_id=dining.store_id, camera_id=dining.id, name=name, kind=kind, points=points))
    db.commit()


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    superadmin = commands.add_parser("create-superadmin", help="buat superadmin atau ganti sandinya")
    superadmin.add_argument("username")
    superadmin.add_argument("nama")
    commands.add_parser("seed-sample", help="isi data contoh, sandinya dari SEED_PASSWORD")
    args = parser.parse_args()
    settings = load_settings()

    with open_session(make_engine(settings.database_url)) as db:
        try:
            if args.command == "create-superadmin":
                create_superadmin(db, args.username, args.nama, getpass.getpass("Kata sandi: "))
                print("Superadmin tersimpan.")
            else:
                seed_sample(db, settings, os.environ.get("SEED_PASSWORD", ""))
                print("Data contoh tersimpan. Akun: super, admin-a, pegawai-a, admin-b.")
        except ValueError as error:
            sys.exit(str(error))


if __name__ == "__main__":
    main()
