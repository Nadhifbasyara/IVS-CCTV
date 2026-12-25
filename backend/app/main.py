import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError

from app.alerts import CHECK_SECONDS, CameraWatch, check_areas
from app.analytics_status import AnalyticsStatus
from app.db import make_engine, open_session
from app.fields import validation_error
from app.media import MediaMtx, MediaServer, MediaServerError, reconcile
from app.relay import Relay
from app.routes import alerts, auth, cameras, internal, live, stores, users, work_areas, zones
from app.settings import Settings, load_settings
from app.viewers import Viewers

RECONCILE_SECONDS = 10
KICK_RETRY_SECONDS = 1

log = logging.getLogger("uvicorn.error")


def create_app(
    settings: Settings | None = None, media: MediaServer | None = None, background: bool = True
) -> FastAPI:
    settings = settings or load_settings()
    engine = make_engine(settings.database_url)
    media = media or MediaMtx(settings.media_api_url, settings.media_token)

    viewers = Viewers(media.kick)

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

    camera_watch = CameraWatch()

    def check_areas_once() -> None:
        with open_session(engine) as db:
            check_areas(db, datetime.now(UTC))

    def check_cameras_once() -> None:
        try:
            online = media.online()
        except MediaServerError:
            online = None
        with open_session(engine) as db:
            camera_watch.check(db, online, datetime.now(UTC))

    async def keep_checking() -> None:
        while True:
            for check in (check_areas_once, check_cameras_once):
                try:
                    await run_in_threadpool(check)
                except Exception as error:
                    log.error("alert gagal diperiksa: %s", type(error).__name__)
            await asyncio.sleep(CHECK_SECONDS)

    async def keep_kicking() -> None:
        while True:
            await asyncio.sleep(KICK_RETRY_SECONDS)
            await run_in_threadpool(viewers.kick_pending)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        tasks = [asyncio.create_task(job()) for job in (keep_reconciled, keep_kicking, keep_checking)] if background else []
        yield
        for task in tasks:
            task.cancel()
        engine.dispose()

    app = FastAPI(title="IVS Restoran dan Kafe", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.engine = engine
    app.state.media = media
    app.state.relay = Relay()
    app.state.viewers = viewers
    app.state.analytics = AnalyticsStatus()
    app.add_exception_handler(RequestValidationError, validation_error)
    for module in (auth, stores, users, cameras, zones, work_areas, alerts, live, internal):
        app.include_router(module.router)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
