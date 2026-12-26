import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from app.access import SESSION_COOKIE, CurrentSession, current_user, get_camera, may_watch, sees_person_numbers
from app.analytics_status import Status
from app.db import Db, open_session
from app.models import Camera
from app.security import hash_token
from app.viewers import ViewersDep

router = APIRouter()


class Live(BaseModel):
    whep_url: str
    token: str


class AnalyticsOut(BaseModel):
    analytics: Status


@router.get("/api/status", dependencies=[Depends(current_user)])
def analytics_status(request: Request) -> AnalyticsOut:
    return AnalyticsOut(analytics=request.app.state.analytics.current())


@router.post("/api/cameras/{camera_id}/live")
def open_live(camera_id: int, session: CurrentSession, db: Db, request: Request, viewers: ViewersDep) -> Live:
    camera = get_camera(db, session.user, camera_id, manage=False)
    if not camera.enabled:
        raise HTTPException(409, "Kamera sedang dinonaktifkan")
    return Live(
        whep_url=f"{request.app.state.settings.whep_base_url}/{camera.path}/whep",
        token=viewers.issue_ticket(session.token_hash, camera.path),
    )


async def _wait_disconnect(ws: WebSocket) -> None:
    while (await ws.receive())["type"] != "websocket.disconnect":
        pass


def _without_persons(message: str) -> str:
    packet = json.loads(message)
    for box in packet["boxes"]:
        box["person"] = None
    return json.dumps(packet)


async def _send_queue(ws: WebSocket, queue: asyncio.Queue[str], persons: bool) -> None:
    while True:
        message = await queue.get()
        await ws.send_text(message if persons else _without_persons(message))


@router.websocket("/ws/boxes/{camera_id}")
async def boxes(ws: WebSocket, camera_id: int) -> None:
    state = ws.app.state
    session_hash = hash_token(ws.cookies.get(SESSION_COOKIE, ""))

    def rights() -> tuple[bool, bool]:
        with open_session(state.engine) as db:
            return may_watch(db, session_hash, camera_id), sees_person_numbers(db, session_hash)

    path = Camera(id=camera_id).path
    loop = asyncio.get_running_loop()
    revoked = asyncio.Event()
    # Didaftarkan sebelum haknya diperiksa, supaya pencabutan di antaranya tidak terlewat.
    socket_id = state.viewers.add_socket(session_hash, path, lambda: loop.call_soon_threadsafe(revoked.set))
    queue = state.relay.subscribe(path)
    tasks: list[asyncio.Task] = []
    try:
        # Cukup sekali, karena peran akun tidak bisa diubah.
        allowed, persons = await run_in_threadpool(rights)
        if not allowed:
            await ws.close(status.WS_1008_POLICY_VIOLATION)
            return
        await ws.accept()
        jobs = (_wait_disconnect(ws), _send_queue(ws, queue, persons), revoked.wait())
        tasks = [asyncio.create_task(job) for job in jobs]
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        if revoked.is_set():
            await ws.close(status.WS_1008_POLICY_VIOLATION)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        state.relay.unsubscribe(path, queue)
        state.viewers.remove_socket(socket_id)
