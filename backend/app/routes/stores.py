from datetime import time

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app.access import CurrentUser, current_superadmin, end_sessions, not_found
from app.db import Db, commit_unique
from app.fields import Name, Timezone
from app.media import reconcile
from app.models import Role, Store
from app.viewers import ViewersDep

NAME_TAKEN = "Nama toko sudah dipakai"

router = APIRouter(prefix="/api/stores")


class StoreIn(BaseModel):
    name: Name
    address: str = ""
    opens_at: time | None = None
    closes_at: time | None = None
    timezone: Timezone = "Asia/Jakarta"


class StoreChanges(BaseModel):
    """Hanya isian yang dikirim yang diubah."""

    name: Name = ""
    address: str = ""
    opens_at: time | None = None
    closes_at: time | None = None
    timezone: Timezone = ""
    active: bool = True


class StoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    address: str
    opens_at: time | None
    closes_at: time | None
    timezone: str
    active: bool


@router.get("")
def list_stores(user: CurrentUser, db: Db) -> list[StoreOut]:
    query = select(Store).order_by(Store.name)
    if user.role is not Role.superadmin:
        query = query.where(Store.id == user.store_id)
    return [StoreOut.model_validate(store) for store in db.scalars(query)]


@router.post("", status_code=201, dependencies=[Depends(current_superadmin)])
def create_store(body: StoreIn, db: Db) -> StoreOut:
    store = Store(**body.model_dump())
    db.add(store)
    commit_unique(db, NAME_TAKEN)
    return StoreOut.model_validate(store)


@router.patch("/{store_id}", dependencies=[Depends(current_superadmin)])
def change_store(store_id: int, body: StoreChanges, db: Db, request: Request, viewers: ViewersDep) -> StoreOut:
    store = db.get(Store, store_id)
    if store is None:
        raise not_found()
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(store, field, value)
    ended = [] if store.active else end_sessions(db, store_id=store.id)
    commit_unique(db, NAME_TAKEN)
    out = StoreOut.model_validate(store)
    viewers.disconnect(ended)
    if "active" in body.model_fields_set:
        reconcile(db, request.app.state.media)
    return out
