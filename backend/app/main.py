import asyncio
import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError

from app.alerts import CHECK_SECONDS, CameraWatch, check_areas, check_queues
from app.analytics_status import AnalyticsStatus
from app.customers import purge_states
from app.db import make_engine, open_session
from app.fields import validation_error
from app.media import MediaMtx, MediaServer, MediaServerError, reconcile
from app.relay import Relay
from app.routes import (
    alerts,
    auth,
    cameras,
    customers,
    internal,
    live,
    stores,
    summary,
    telegram,
    users,
    work_areas,
    zones,
)
from app.settings import Settings, load_settings
from app.telegram import SEND_SECONDS, Bot, TelegramBot, receive_forever, send_pending
from app.viewers import Viewers

RECONCILE_SECONDS = 10
KICK_RETRY_SECONDS = 1
PURGE_SECONDS = 600

log = logging.getLogger("uvicorn.error")


def create_app(
    settings: Settings | None = None,
    media: MediaServer | None = None,
    bot: Bot | None = None,
    background: bool = True,
) -> FastAPI:
    settings = settings or load_settings()
    engine = make_engine(settings.database_url)
    media = media or MediaMtx(settings.media_api_url, settings.media_token)
    if bot is None and settings.telegram_token:
        bot = TelegramBot(settings.telegram_token)
    notify = bot is not None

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

    camera_watch = CameraWatch(notify=notify)

    def check_areas_once() -> None:
        with open_session(engine) as db:
            check_areas(db, datetime.now(UTC), notify=notify)

    def check_queues_once() -> None:
        with open_session(engine) as db:
            check_queues(db, datetime.now(UTC), notify=notify)

    def check_cameras_once() -> None:
        try:
            online = media.online()
        except MediaServerError:
            online = None
        with open_session(engine) as db:
            camera_watch.check(db, online, datetime.now(UTC))

    async def keep_checking() -> None:
        while True:
            for check in (check_areas_once, check_queues_once, check_cameras_once):
                try:
                    await run_in_threadpool(check)
                except Exception as error:
                    log.error("alert gagal diperiksa: %s", type(error).__name__)
            await asyncio.sleep(CHECK_SECONDS)

    def purge_once() -> None:
        with open_session(engine) as db:
            purge_states(db, datetime.now(UTC))

    async def keep_purging() -> None:
        # Bukan oleh mesin analitik, karena mesin itu bisa sedang mati saat hari berganti.
        while True:
            try:
                await run_in_threadpool(purge_once)
            except Exception as error:
                log.error("ciri orang kemarin gagal dihapus: %s", type(error).__name__)
            await asyncio.sleep(PURGE_SECONDS)

    def send_once() -> None:
        with open_session(engine) as db:
            send_pending(db, bot, datetime.now(UTC))

    async def keep_sending() -> None:
        while True:
            try:
                await run_in_threadpool(send_once)
            except Exception as error:
                log.error("antrean Telegram gagal diproses: %s", type(error).__name__)
            await asyncio.sleep(SEND_SECONDS)

    async def keep_kicking() -> None:
        while True:
            await asyncio.sleep(KICK_RETRY_SECONDS)
            await run_in_threadpool(viewers.kick_pending)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        jobs = [keep_reconciled, keep_kicking, keep_checking, keep_purging] if background else []
        stop = threading.Event()
        if background and bot is not None:
            jobs.append(keep_sending)
            # Thread daemon, supaya mematikan backend tidak menunggu jawaban Telegram.
            args = (bot, engine, stop, lambda: datetime.now(UTC))
            threading.Thread(target=receive_forever, args=args, daemon=True).start()
        tasks = [asyncio.create_task(job()) for job in jobs]
        yield
        stop.set()
        for task in tasks:
            task.cancel()
        engine.dispose()

    app = FastAPI(title="IVS Restoran dan Kafe", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.engine = engine
    app.state.media = media
    app.state.bot = bot
    app.state.relay = Relay()
    app.state.viewers = viewers
    app.state.analytics = AnalyticsStatus()
    app.add_exception_handler(RequestValidationError, validation_error)
    for module in (auth, stores, users, cameras, zones, work_areas, summary, customers, alerts, telegram, live, internal):
        app.include_router(module.router)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
