from typing import Annotated, Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select

from app.access import CurrentUser, get_camera, get_store, get_zone
from app.db import Db, commit_unique
from app.fields import Name
from app.models import Zone, ZoneKind
from app.zones import check_shape

NAME_TAKEN = "Nama zona sudah dipakai di toko ini"

router = APIRouter(prefix="/api")

Coordinate = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Points = list[tuple[Coordinate, Coordinate]]


class ZoneIn(BaseModel):
    name: Name
    kind: ZoneKind
    points: Points


class ZoneChanges(BaseModel):
    """Hanya isian yang dikirim yang diubah."""

    name: Name = ""
    points: Points = []

    @model_validator(mode="before")
    @classmethod
    def _kind_is_fixed(cls, data: Any) -> Any:
        if isinstance(data, dict) and "kind" in data:
            raise ValueError("Jenis zona tidak bisa diganti")
        return data


class ZoneOut(BaseModel):
    id: int
    camera_id: int
    name: str
    kind: ZoneKind
    points: Points


def _out(zone: Zone) -> ZoneOut:
    return ZoneOut(id=zone.id, camera_id=zone.camera_id, name=zone.name, kind=zone.kind, points=zone.points)


def _check(kind: ZoneKind, points: Points) -> None:
    try:
        check_shape(kind, points)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None


@router.get("/stores/{store_id}/zones")
def list_zones(store_id: int, user: CurrentUser, db: Db) -> list[ZoneOut]:
    store = get_store(db, user, store_id, manage=False)
    return [_out(zone) for zone in db.scalars(select(Zone).where(Zone.store_id == store.id).order_by(Zone.name))]


@router.post("/cameras/{camera_id}/zones", status_code=201)
def create_zone(camera_id: int, body: ZoneIn, user: CurrentUser, db: Db) -> ZoneOut:
    camera = get_camera(db, user, camera_id, manage=True)
    _check(body.kind, body.points)
    zone = Zone(store_id=camera.store_id, camera_id=camera.id, name=body.name, kind=body.kind, points=body.points)
    db.add(zone)
    commit_unique(db, NAME_TAKEN)
    return _out(zone)


@router.patch("/zones/{zone_id}")
def change_zone(zone_id: int, body: ZoneChanges, user: CurrentUser, db: Db) -> ZoneOut:
    zone = get_zone(db, user, zone_id, manage=True)
    changes = body.model_dump(exclude_unset=True)
    if "points" in changes:
        _check(zone.kind, changes["points"])
    for field, value in changes.items():
        setattr(zone, field, value)
    commit_unique(db, NAME_TAKEN)
    return _out(zone)


@router.delete("/zones/{zone_id}", status_code=204)
def delete_zone(zone_id: int, user: CurrentUser, db: Db) -> None:
    db.delete(get_zone(db, user, zone_id, manage=True))
    db.commit()
