from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Request
from pydantic import AfterValidator, BaseModel
from sqlalchemy import select

from app.access import CurrentUser, get_camera, get_store
from app.db import Db, commit_unique
from app.fields import Name
from app.media import MediaServerError, reconcile
from app.models import MODULES, Camera
from app.viewers import ViewersDep

NAME_TAKEN = "Nama kamera sudah dipakai di toko ini"

router = APIRouter(prefix="/api")


def _rtsp_url(value: str) -> str:
    value = value.strip()
    if not value.lower().startswith(("rtsp://", "rtsps://")) or value.split("://", 1)[1][:1] in ("", "/"):
        raise ValueError("Alamat harus diawali rtsp:// atau rtsps:// dan memuat alamat kamera")
    try:
        parts = urlsplit(value)
        valid = bool(parts.hostname) and (parts.port is None or parts.port > 0)
    except ValueError:
        valid = False
    if not valid or "#" in value or not value.isprintable() or " " in value:
        raise ValueError("Alamat tidak valid. Karakter khusus di kata sandi harus ditulis dengan kode: @ = %40, # = %23")
    return value


def _modules(value: list[str]) -> list[str]:
    if not set(value) <= set(MODULES):
        raise ValueError("Modul tidak dikenal")
    return [module for module in MODULES if module in value]


RtspUrl = Annotated[str, AfterValidator(_rtsp_url)]
Modules = Annotated[list[str], AfterValidator(_modules)]


class CameraIn(BaseModel):
    name: Name
    rtsp_url: RtspUrl


class CameraChanges(BaseModel):
    """Hanya isian yang dikirim yang diubah."""

    name: Name = ""
    rtsp_url: RtspUrl = ""
    enabled: bool = True
    modules: Modules = []


class CameraOut(BaseModel):
    """Alamat lengkap tidak pernah dikirim karena memuat sandi kamera."""

    id: int
    name: str
    host: str
    enabled: bool
    status: Literal["online", "offline", "unknown"]
    modules: list[str]


def _online(request: Request) -> set[str] | None:
    try:
        return request.app.state.media.online()
    except MediaServerError:
        return None


def _out(camera: Camera, online: set[str] | None) -> CameraOut:
    status = "unknown" if online is None else "online" if camera.enabled and camera.path in online else "offline"
    host = urlsplit(camera.rtsp_url).hostname or ""
    return CameraOut(
        id=camera.id, name=camera.name, host=host, enabled=camera.enabled, status=status, modules=camera.modules
    )


@router.get("/stores/{store_id}/cameras")
def list_cameras(store_id: int, user: CurrentUser, db: Db, request: Request) -> list[CameraOut]:
    store = get_store(db, user, store_id, manage=False)
    cameras = db.scalars(select(Camera).where(Camera.store_id == store.id).order_by(Camera.name)).all()
    online = _online(request)
    return [_out(camera, online) for camera in cameras]


@router.post("/stores/{store_id}/cameras", status_code=201)
def create_camera(store_id: int, body: CameraIn, user: CurrentUser, db: Db, request: Request) -> CameraOut:
    store = get_store(db, user, store_id, manage=True)
    camera = Camera(store_id=store.id, name=body.name, rtsp_url=body.rtsp_url)
    db.add(camera)
    commit_unique(db, NAME_TAKEN)
    reconcile(db, request.app.state.media)
    db.refresh(camera)
    return _out(camera, _online(request))


@router.patch("/cameras/{camera_id}")
def change_camera(
    camera_id: int, body: CameraChanges, user: CurrentUser, db: Db, request: Request, viewers: ViewersDep
) -> CameraOut:
    camera = get_camera(db, user, camera_id, manage=True)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(camera, field, value)
    commit_unique(db, NAME_TAKEN)
    if not camera.enabled:
        viewers.disconnect_path(camera.path)
    reconcile(db, request.app.state.media)
    db.refresh(camera)
    return _out(camera, _online(request))


@router.delete("/cameras/{camera_id}", status_code=204)
def delete_camera(camera_id: int, user: CurrentUser, db: Db, request: Request, viewers: ViewersDep) -> None:
    camera = get_camera(db, user, camera_id, manage=True)
    path = camera.path
    db.delete(camera)
    db.commit()
    viewers.disconnect_path(path)
    reconcile(db, request.app.state.media)
