from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.requests import HTTPConnection
from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


def make_engine(url: str) -> Engine:
    # Isian tidak ikut tercetak di pesan error, karena bisa memuat sandi kamera.
    return create_engine(url, pool_pre_ping=True, hide_parameters=True)


def open_session(engine: Engine) -> Session:
    return Session(engine, expire_on_commit=False)


def _session(conn: HTTPConnection) -> Iterator[Session]:
    with open_session(conn.app.state.engine) as session:
        yield session


Db = Annotated[Session, Depends(_session)]


def commit_unique(db: Session, message: str) -> None:
    """Commit, atau 409 dengan `message` jika nama yang harus unik sudah ada."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, message) from None
