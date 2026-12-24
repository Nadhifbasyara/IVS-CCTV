import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError

from app.analytics_status import AnalyticsStatus
from app.db import make_engine, open_session
from app.fields import validation_error
from app.media import MediaMtx, MediaServer, MediaServerError, reconcile
from app.relay import Relay
from app.routes import auth, cameras, internal, live, stores, users
from app.settings import Settings, load_settings
from app.viewers import Viewers

RECONCILE_SECONDS = 10

log = logging.getLogger("uvicorn.error")


def create_app(
    settings: Settings | None = None, media: MediaServer | None = None, background: bool = True
) -> FastAPI:
    settings = settings or load_settings()
    engine = make_engine(settings.database_url)
    media = media or MediaMtx(settings.media_api_url, settings.media_token)

    def kick(media_id: str) -> None:
        try:
            media.kick(media_id)
        except MediaServerError as error:
            # Wajar jika penontonnya sudah menutup halaman lebih dulu.
            log.warning("penonton tidak bisa diputus: %s", error)

    def reconcile_once() -> None:
        with open_session(engine) as db:
            reconcile(db, media)

    async def keep_reconciled() -> None:
        # Pengaturan lewat Control API hilang ketika MediaMTX dimulai ulang.
        while True:
            try:
                await run_in_threadpool(reconcile_once)
            except Exception as error:
                log.error("daftar kamera gagal diselaraskan: %s", type(error).__name__)
            await asyncio.sleep(RECONCILE_SECONDS)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        task = asyncio.create_task(keep_reconciled()) if background else None
        yield
        if task:
            task.cancel()
        engine.dispose()

    app = FastAPI(title="IVS Restoran dan Kafe", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.engine = engine
    app.state.media = media
    app.state.relay = Relay()
    app.state.viewers = Viewers(kick)
    app.state.analytics = AnalyticsStatus()
    app.add_exception_handler(RequestValidationError, validation_error)
    for module in (auth, stores, users, cameras, live, internal):
        app.include_router(module.router)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
