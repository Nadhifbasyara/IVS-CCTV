"""Satu-satunya tempat aturan peran.

Data toko lain dijawab 404 supaya keberadaannya tidak terlihat. Data toko sendiri
yang tidak boleh diubah dijawab 403.
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.requests import HTTPConnection
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import Db
from app.models import Camera, LoginSession, Role, Store, User, Zone
from app.security import hash_token

SESSION_COOKIE = "ivs_session"


def not_found() -> HTTPException:
    return HTTPException(404, "Tidak ditemukan")


def forbidden() -> HTTPException:
    return HTTPException(403, "Akun Anda tidak boleh melakukan ini")


def find_session(db: Session, token: str | None) -> LoginSession | None:
    return find_session_by_hash(db, hash_token(token)) if token else None


def find_session_by_hash(db: Session, token_hash: str) -> LoginSession | None:
    session = db.get(LoginSession, token_hash)
    if session is None or session.expires_at <= datetime.now(UTC):
        return None
    user = session.user
    if not user.active or (user.store is not None and not user.store.active):
        return None
    return session


def current_session(conn: HTTPConnection, db: Db) -> LoginSession:
    session = find_session(db, conn.cookies.get(SESSION_COOKIE))
    if session is None:
        raise HTTPException(401, "Silakan masuk dulu")
    return session


CurrentSession = Annotated[LoginSession, Depends(current_session)]


def current_user(session: CurrentSession) -> User:
    return session.user


CurrentUser = Annotated[User, Depends(current_user)]


def current_superadmin(user: CurrentUser) -> User:
    if user.role is not Role.superadmin:
        raise forbidden()
    return user


def check_store(user: User, store_id: int, *, manage: bool) -> None:
    if user.role is Role.superadmin:
        return
    if user.store_id != store_id:
        raise not_found()
    if manage and user.role is not Role.admin:
        raise forbidden()


def get_store(db: Session, user: User, store_id: int, *, manage: bool) -> Store:
    check_store(user, store_id, manage=manage)
    store = db.get(Store, store_id)
    if store is None:
        raise not_found()
    return store


def get_camera(db: Session, user: User, camera_id: int, *, manage: bool) -> Camera:
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise not_found()
    check_store(user, camera.store_id, manage=manage)
    return camera


def get_zone(db: Session, user: User, zone_id: int, *, manage: bool) -> Zone:
    zone = db.get(Zone, zone_id)
    if zone is None:
        raise not_found()
    check_store(user, zone.store_id, manage=manage)
    return zone


def may_watch(db: Session, token_hash: str, camera_id: int) -> bool:
    session = find_session_by_hash(db, token_hash)
    if session is None:
        return False
    try:
        return get_camera(db, session.user, camera_id, manage=False).enabled
    except HTTPException:
        return False


def sees_person_numbers(db: Session, token_hash: str) -> bool:
    """Nomor orang dari Re-ID hanya untuk admin dan superadmin."""
    session = find_session_by_hash(db, token_hash)
    return session is not None and session.user.role is not Role.employee


def end_sessions(
    db: Session, *, user_id: int | None = None, store_id: int | None = None, except_hash: str | None = None
) -> list[str]:
    """Mengakhiri login satu pengguna atau satu toko. Pemanggil yang melakukan commit."""
    users = select(User.id)
    if user_id is not None:
        users = users.where(User.id == user_id)
    elif store_id is not None:
        users = users.where(User.store_id == store_id)
    else:
        raise ValueError("user_id atau store_id harus diisi")
    query = delete(LoginSession).where(LoginSession.user_id.in_(users))
    if except_hash is not None:
        query = query.where(LoginSession.token_hash != except_hash)
    return list(db.scalars(query.returning(LoginSession.token_hash), execution_options={"synchronize_session": False}))
