from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.access import CurrentUser, check_store, end_sessions, forbidden, get_store, not_found
from app.db import Db, commit_unique
from app.fields import Name, NewPassword, Username
from app.models import Role, User
from app.security import hash_password
from app.viewers import ViewersDep

router = APIRouter(prefix="/api")


class UserIn(BaseModel):
    name: Name
    username: Username
    password: NewPassword
    role: Literal["admin", "employee"]


class UserChanges(BaseModel):
    """Hanya isian yang dikirim yang diubah."""

    name: Name = ""
    active: bool = True


class PasswordReset(BaseModel):
    new: NewPassword


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    username: str
    role: Role
    active: bool


def _managed_user(db: Session, manager: User, user_id: int) -> User:
    """Admin hanya mengelola akun pegawai di tokonya sendiri."""
    target = db.get(User, user_id)
    if target is None:
        raise not_found()
    if manager.role is not Role.superadmin:
        if target.store_id is None:
            raise not_found()
        check_store(manager, target.store_id, manage=True)
        if target.role is not Role.employee:
            raise forbidden()
    return target


@router.get("/stores/{store_id}/users")
def list_users(store_id: int, manager: CurrentUser, db: Db) -> list[UserOut]:
    store = get_store(db, manager, store_id, manage=True)
    users = db.scalars(select(User).where(User.store_id == store.id).order_by(User.role, User.name))
    return [UserOut.model_validate(user) for user in users]


@router.post("/stores/{store_id}/users", status_code=201)
def create_user(store_id: int, body: UserIn, manager: CurrentUser, db: Db) -> UserOut:
    store = get_store(db, manager, store_id, manage=True)
    if body.role == "admin" and manager.role is not Role.superadmin:
        raise forbidden()
    user = User(
        name=body.name,
        username=body.username,
        password_hash=hash_password(body.password),
        role=Role(body.role),
        store_id=store.id,
    )
    db.add(user)
    commit_unique(db, "Username sudah dipakai")
    return UserOut.model_validate(user)


@router.patch("/users/{user_id}")
def change_user(user_id: int, body: UserChanges, manager: CurrentUser, db: Db, viewers: ViewersDep) -> UserOut:
    user = _managed_user(db, manager, user_id)
    changes = body.model_dump(exclude_unset=True)
    if user.id == manager.id and changes.get("active") is False:
        raise HTTPException(409, "Akun sendiri tidak bisa dinonaktifkan")
    for field, value in changes.items():
        setattr(user, field, value)
    ended = [] if user.active else end_sessions(db, user_id=user.id)
    db.commit()
    viewers.disconnect(ended)
    return UserOut.model_validate(user)


@router.post("/users/{user_id}/password", status_code=204)
def reset_password(user_id: int, body: PasswordReset, manager: CurrentUser, db: Db, viewers: ViewersDep) -> None:
    user = _managed_user(db, manager, user_id)
    user.password_hash = hash_password(body.new)
    ended = end_sessions(db, user_id=user.id)
    db.commit()
    viewers.disconnect(ended)
