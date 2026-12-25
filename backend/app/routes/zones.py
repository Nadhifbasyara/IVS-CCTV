from datetime import time
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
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


class WorkAreaSettings(BaseModel):
    alert_after_minutes: Annotated[int, Field(ge=1, le=120)] = 5
    empty_after_seconds: Annotated[int, Field(ge=5, le=60)] = 10
    starts_at: time | None = None
    ends_at: time | None = None


class QueueSettings(BaseModel):
    queue_limit: Annotated[int, Field(ge=2, le=50)] = 5


class ZoneIn(WorkAreaSettings, QueueSettings):
    name: Name
    kind: ZoneKind
    points: Points


class ZoneChanges(WorkAreaSettings, QueueSettings):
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
    model_config = ConfigDict(from_attributes=True)

    id: int
    camera_id: int
    name: str
    kind: ZoneKind
    points: Points
    alert_after_minutes: int
    empty_after_seconds: int
    starts_at: time | None
    ends_at: time | None
    queue_limit: int


def _check(kind: ZoneKind, points: Points) -> None:
    try:
        check_shape(kind, points)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None


def _change(zone: Zone, changes: dict[str, Any]) -> None:
    if zone.kind is not ZoneKind.work_area and changes.keys() & WorkAreaSettings.model_fields.keys():
        raise HTTPException(422, "Pengaturan ini hanya untuk area kerja")
    if zone.kind is not ZoneKind.queue and changes.keys() & QueueSettings.model_fields.keys():
        raise HTTPException(422, "Pengaturan ini hanya untuk antrean")
    for field, value in changes.items():
        setattr(zone, field, value)
    if (zone.starts_at is None) != (zone.ends_at is None):
        raise HTTPException(422, "Isi jam mulai dan jam selesai, atau kosongkan keduanya")


@router.get("/stores/{store_id}/zones")
def list_zones(store_id: int, user: CurrentUser, db: Db) -> list[ZoneOut]:
    store = get_store(db, user, store_id, manage=False)
    return [ZoneOut.model_validate(zone) for zone in db.scalars(select(Zone).where(Zone.store_id == store.id).order_by(Zone.name))]


@router.post("/cameras/{camera_id}/zones", status_code=201)
def create_zone(camera_id: int, body: ZoneIn, user: CurrentUser, db: Db) -> ZoneOut:
    camera = get_camera(db, user, camera_id, manage=True)
    _check(body.kind, body.points)
    zone = Zone(store_id=camera.store_id, camera_id=camera.id, kind=body.kind)
    _change(zone, body.model_dump(exclude_unset=True, exclude={"kind"}))
    db.add(zone)
    commit_unique(db, NAME_TAKEN)
    return ZoneOut.model_validate(zone)


@router.patch("/zones/{zone_id}")
def change_zone(zone_id: int, body: ZoneChanges, user: CurrentUser, db: Db) -> ZoneOut:
    zone = get_zone(db, user, zone_id, manage=True)
    changes = body.model_dump(exclude_unset=True)
    if "points" in changes:
        _check(zone.kind, changes["points"])
    _change(zone, changes)
    commit_unique(db, NAME_TAKEN)
    return ZoneOut.model_validate(zone)


@router.delete("/zones/{zone_id}", status_code=204)
def delete_zone(zone_id: int, user: CurrentUser, db: Db) -> None:
    db.delete(get_zone(db, user, zone_id, manage=True))
    db.commit()
