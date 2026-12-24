import asyncio
import logging
import secrets

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, status
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ValidationError

from app.db import make_engine
from app.fields import validation_error
from app.relay import Relay
from app.routes import auth, stores, users
from app.settings import Settings, load_settings

log = logging.getLogger("uvicorn.error")


class Box(BaseModel):
    x: float
    y: float
    w: float
    h: float
    conf: float
    track_id: int | None
    zone: str | None


class BoxPacket(BaseModel):
    camera: str
    t_ms: int
    rtp: int
    boxes: list[Box]


async def _wait_disconnect(ws: WebSocket) -> None:
    while (await ws.receive())["type"] != "websocket.disconnect":
        pass


async def _send_queue(ws: WebSocket, queue: asyncio.Queue[str]) -> None:
    while True:
        await ws.send_text(await queue.get())


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    token = settings.ingest_token

    app = FastAPI(title="IVS Restoran dan Kafe")
    app.state.settings = settings
    app.state.engine = make_engine(settings.database_url)
    app.add_exception_handler(RequestValidationError, validation_error)
    for module in (auth, stores, users):
        app.include_router(module.router)
    relay = Relay()

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.websocket("/ws/ingest")
    async def ingest(ws: WebSocket) -> None:
        given = ws.query_params.get("token", "")
        if not secrets.compare_digest(given.encode(), token.encode()):
            log.warning("mesin analitik ditolak: token salah")
            await ws.close(status.WS_1008_POLICY_VIOLATION)
            return
        await ws.accept()
        try:
            while True:
                text = await ws.receive_text()
                try:
                    packet = BoxPacket.model_validate_json(text)
                except ValidationError as error:
                    log.warning("paket diabaikan: %d kesalahan", error.error_count())
                    continue
                relay.publish(packet.camera, packet.model_dump_json())
        except WebSocketDisconnect:
            pass

    @app.websocket("/ws/boxes/{camera}")
    async def boxes(ws: WebSocket, camera: str) -> None:
        queue = relay.subscribe(camera)
        tasks: list[asyncio.Task[None]] = []
        try:
            await ws.accept()
            tasks = [asyncio.create_task(_wait_disconnect(ws)), asyncio.create_task(_send_queue(ws, queue))]
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            relay.unsubscribe(camera, queue)

    return app
