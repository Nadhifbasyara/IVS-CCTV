"""Perintah di server: python -m app.cli create-superadmin <username> <nama>"""

import argparse
import getpass
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.access import end_sessions
from app.db import make_engine, open_session
from app.models import Role, User
from app.security import hash_password
from app.settings import load_settings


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


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    superadmin = commands.add_parser("create-superadmin", help="buat superadmin atau ganti sandinya")
    superadmin.add_argument("username")
    superadmin.add_argument("nama")
    args = parser.parse_args()

    with open_session(make_engine(load_settings().database_url)) as db:
        try:
            create_superadmin(db, args.username, args.nama, getpass.getpass("Kata sandi: "))
            print("Superadmin tersimpan.")
        except ValueError as error:
            sys.exit(str(error))


if __name__ == "__main__":
    main()
