"""Endpoint untuk MediaMTX dan mesin analitik. Tidak diteruskan ke browser."""

import logging
import secrets
from datetime import UTC, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect, status
from fastapi.requests import HTTPConnection
from pydantic import BaseModel, ValidationError
from sqlalchemy import select

from app.access import may_watch
from app.analytics_status import Source
from app.customers import day_start
from app.db import Db
from app.media import CAMERA_PREFIX, active_cameras
from app.models import Zone, ZoneKind
from app.viewers import MEDIA_SECONDS, ViewersDep

TEST_PREFIX = "test/"

log = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/internal")


class Box(BaseModel):
    x: float
    y: float
    w: float
    h: float
    conf: float
    track_id: int | None
    zone: str | None
    person: int | None = None


class BoxPacket(BaseModel):
    camera: str
    t_ms: int
    rtp: int
    boxes: list[Box]
    source: Source


class CameraConfig(BaseModel):
    path: str
    rtsp_url: str
    modules: list[str]
    timezone: str
    day_starts_at: time


class ZoneConfig(BaseModel):
    id: int
    path: str
    kind: ZoneKind
    points: list[tuple[float, float]]
    empty_after_seconds: int


class MediaRequest(BaseModel):
    user: str = ""
    password: str = ""
    token: str = ""
    action: str
    path: str = ""
    protocol: str = ""
    id: str | None = None


def _same(given: str, expected: str) -> bool:
    return bool(expected) and secrets.compare_digest(given.encode(), expected.encode())


def _is_engine(conn: HTTPConnection) -> bool:
    return _same(conn.headers.get("authorization", ""), f"Bearer {conn.app.state.settings.ingest_token}")


def _engine_only(request: Request) -> None:
    if not _is_engine(request):
        raise HTTPException(401, "Token tidak sah")


def _service_allowed(body: MediaRequest, settings) -> bool:
    if body.user == "engine" and _same(body.password, settings.media_token):
        return (body.action, body.protocol) == ("read", "rtsp") and body.path.startswith(CAMERA_PREFIX)
    if body.user == "backend" and _same(body.password, settings.media_token):
        return body.action == "api"
    if body.user == "publisher" and _same(body.password, settings.publish_password):
        return body.action in ("publish", "read") and body.path.startswith(TEST_PREFIX)
    return False


@router.post("/media/auth")
def media_auth(body: MediaRequest, request: Request, viewers: ViewersDep, db: Db) -> dict[str, str]:
    """Ditanyakan MediaMTX untuk setiap sambungan. Isi jawaban sesuai dokumentasinya."""
    if _service_allowed(body, request.app.state.settings):
        return {}
    if (body.action, body.protocol) == ("read", "webrtc") and body.token and body.id:
        session_hash = viewers.redeem(body.token, body.path)
        if session_hash is not None:
            # Dicatat sebelum haknya diperiksa, supaya pencabutan di antaranya tidak terlewat.
            viewers.add_media(session_hash, body.id)
            if not may_watch(db, session_hash, int(body.path.removeprefix(CAMERA_PREFIX))):
                viewers.remove_media(body.id)
                raise HTTPException(401, "Tidak diizinkan")
            return {"expireAt": (datetime.now(UTC) + timedelta(seconds=MEDIA_SECONDS)).isoformat()}
    raise HTTPException(401, "Tidak diizinkan")


@router.get("/cameras", dependencies=[Depends(_engine_only)])
def cameras(db: Db, request: Request) -> list[CameraConfig]:
    base = request.app.state.settings.media_rtsp_url
    return [
        CameraConfig(
            path=camera.path,
            rtsp_url=f"{base}/{camera.path}",
            modules=camera.modules,
            timezone=camera.store.timezone,
            day_starts_at=day_start(camera.store),
        )
        for camera in active_cameras(db)
    ]


@router.get("/zones", dependencies=[Depends(_engine_only)])
def zones(db: Db) -> list[ZoneConfig]:
    paths = {camera.id: camera.path for camera in active_cameras(db)}
    query = select(Zone).where(Zone.camera_id.in_(paths)).order_by(Zone.id)
    return [
        ZoneConfig(
            id=zone.id,
            path=paths[zone.camera_id],
            kind=zone.kind,
            points=zone.points,
            empty_after_seconds=zone.empty_after_seconds,
        )
        for zone in db.scalars(query)
    ]


@router.websocket("/ingest")
async def ingest(ws: WebSocket) -> None:
    if not _is_engine(ws):
        log.warning("mesin analitik ditolak: token salah")
        await ws.close(status.WS_1008_POLICY_VIOLATION)
        return
    await ws.accept()
    relay = ws.app.state.relay
    try:
        while True:
            text = await ws.receive_text()
            try:
                packet = BoxPacket.model_validate_json(text)
            except ValidationError as error:
                log.warning("paket diabaikan: %d kesalahan", error.error_count())
                continue
            ws.app.state.analytics.observe(packet.source)
            relay.publish(packet.camera, packet.model_dump_json())
    except WebSocketDisconnect:
        pass
