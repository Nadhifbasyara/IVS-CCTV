"""Mendaftarkan kamera ke MediaMTX lewat Control API."""

import logging
import threading
from typing import Protocol
from urllib.parse import quote

import httpx2
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Camera, Store

CAMERA_PREFIX = "cam-"

log = logging.getLogger("uvicorn.error")


class MediaServerError(Exception):
    """Pesannya tidak pernah memuat alamat kamera."""


class MediaServer(Protocol):
    applied: dict[str, str]
    """Alamat terakhir yang berhasil dipasang. MediaMTX menyamarkan sandi saat ditanya,
    jadi alamat dari sana tidak bisa dibandingkan."""

    def configured(self) -> set[str]: ...
    def put(self, path: str, source: str) -> None: ...
    def remove(self, path: str) -> None: ...
    def online(self) -> set[str]: ...
    def kick(self, media_id: str) -> None: ...


class MediaMtx:
    def __init__(self, url: str, token: str) -> None:
        self._http = httpx2.Client(base_url=url, auth=("backend", token), timeout=3)
        self.applied: dict[str, str] = {}

    def _call(self, method: str, url: str, *, missing_ok: bool = False, **kwargs) -> dict:
        try:
            response = self._http.request(method, url, **kwargs)
        except httpx2.HTTPError as error:
            raise MediaServerError(type(error).__name__) from None
        if missing_ok and response.status_code == 404:
            return {}
        if response.is_error:
            raise MediaServerError(f"status {response.status_code}")
        return response.json() if response.content else {}

    def _items(self, url: str) -> list[dict]:
        items: list[dict] = []
        page, pages = 0, 1
        while page < pages:
            data = self._call("GET", url, params={"page": page, "itemsPerPage": 500})
            items += data["items"]
            page, pages = page + 1, data["pageCount"]
        return items

    def configured(self) -> set[str]:
        return {item["name"] for item in self._items("/v3/config/paths/list")}

    def put(self, path: str, source: str) -> None:
        # Selain ini mengikuti pathDefaults, termasuk useAbsoluteTimestamp: false.
        config = {"source": source, "rtspTransport": "tcp", "sourceOnDemand": False}
        self._call("POST", f"/v3/config/paths/replace/{quote(path)}", json=config)

    def remove(self, path: str) -> None:
        self._call("DELETE", f"/v3/config/paths/delete/{quote(path)}")

    def online(self) -> set[str]:
        return {item["name"] for item in self._items("/v3/paths/list") if item["ready"]}

    def kick(self, media_id: str) -> None:
        # 404 berarti penontonnya sudah pergi.
        self._call("POST", f"/v3/webrtc/sessions/kick/{quote(media_id)}", missing_ok=True)


def plan_changes(
    wanted: dict[str, str], applied: dict[str, str], present: set[str]
) -> tuple[dict[str, str], set[str]]:
    """Path yang dipasang dan yang dihapus. Path selain kamera tidak disentuh."""
    put = {path: source for path, source in wanted.items() if path not in present or applied.get(path) != source}
    remove = {path for path in present if path.startswith(CAMERA_PREFIX) and path not in wanted}
    return put, remove


def active_cameras(db: Session) -> list[Camera]:
    query = select(Camera).join(Store).where(Camera.enabled, Store.active).order_by(Camera.id)
    return list(db.scalars(query))


_reconciling = threading.Lock()


def reconcile(db: Session, media: MediaServer) -> bool:
    """Menyamakan daftar kamera di MediaMTX dengan database. False jika ada yang gagal."""
    with _reconciling:
        wanted = {camera.path: camera.rtsp_url for camera in active_cameras(db)}
        db.rollback()  # koneksi database tidak ditahan selama menunggu MediaMTX
        try:
            put, remove = plan_changes(wanted, media.applied, media.configured())
        except MediaServerError as error:
            log.warning("MediaMTX tidak bisa dihubungi: %s", error)
            return False
        done = True
        for path in [*remove, *put]:
            media.applied.pop(path, None)
            try:
                if path in remove:
                    media.remove(path)
                else:
                    media.put(path, put[path])
                    media.applied[path] = put[path]
            except MediaServerError as error:
                log.warning("kamera %s gagal didaftarkan: %s", path, error)
                done = False
        return done
