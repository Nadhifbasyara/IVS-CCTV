import itertools
import os
from concurrent.futures import CancelledError
from datetime import UTC, datetime, timedelta

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from sqlalchemy import make_url, text
from sqlalchemy.orm import Session
from starlette.testclient import WebSocketTestSession

from app import security
from app.db import make_engine
from app.main import create_app
from app.media import MediaServerError
from app.models import (
    AreaStatus,
    Base,
    Camera,
    CameraHour,
    Direction,
    DoorCrossing,
    Role,
    Store,
    User,
    VisitState,
    WorkAreaPeriod,
    Zone,
    ZoneKind,
    ZoneVisit,
)
from app.settings import Settings

# Bisa diganti supaya beberapa bagian tes berjalan bersamaan tanpa berbagi database.
TEST_DB = os.environ.get("TEST_DB", "ivs_test")
SQUARE = [(0.1, 0.1), (0.4, 0.1), (0.4, 0.4), (0.1, 0.4)]

# Hash murah supaya tes cepat. Hash di aplikasi tetap memakai pengaturan bawaan.
security._hasher = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)


@pytest.fixture(scope="session")
def database_url():
    """Database terpisah di server yang sama, dibuat ulang dengan migrasi."""
    main = make_url(os.environ["DATABASE_URL"])
    dsn = main.set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {TEST_DB}")
    url = main.set(database=TEST_DB).render_as_string(hide_password=False)
    config = Config("alembic.ini")
    config.attributes["url"] = url
    command.upgrade(config, "head")
    return url


@pytest.fixture(scope="session")
def engine(database_url):
    engine = make_engine(database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine):
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    with Session(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def settings(database_url):
    return Settings(
        database_url=database_url, ingest_token="rahasia", media_token="media", publish_password="kirim", cookie_secure=False
    )


class FakeMedia:
    """Pengganti MediaMTX di memori."""

    def __init__(self):
        self.paths: dict[str, str] = {}
        self.applied: dict[str, str] = {}
        self.puts: list[str] = []
        self.ready: set[str] = set()
        self.kicked: list[str] = []
        self.down = False

    def _check(self):
        if self.down:
            raise MediaServerError("mati")

    def configured(self):
        self._check()
        return set(self.paths)

    def put(self, path, source):
        self._check()
        self.paths[path] = source
        self.puts.append(path)

    def remove(self, path):
        self._check()
        del self.paths[path]

    def online(self):
        self._check()
        return set(self.ready)

    def kick(self, media_id):
        self._check()
        self.kicked.append(media_id)


@pytest.fixture
def media():
    return FakeMedia()


class FakeBot:
    """Pengganti Telegram di memori."""

    def __init__(self):
        self.sent: list[tuple[int, str]] = []
        self.calls = 0
        self.error = None
        self.errors_by_chat = {}

    def username(self):
        if self.error:
            raise self.error
        return "ivs_uji_bot"

    def updates(self, offset):
        return []

    def send(self, chat_id, text):
        self.calls += 1
        if error := self.errors_by_chat.get(chat_id, self.error):
            raise error
        self.sent.append((chat_id, text))


@pytest.fixture
def bot():
    return FakeBot()


@pytest.fixture
def app(db, settings, media, bot):
    return create_app(settings, media=media, bot=bot, background=False)


@pytest.fixture(autouse=True)
def websocket_exit(monkeypatch):
    """Klien tes Starlette membatalkan endpoint setelah menutup soket. Jika endpoint sedang
    membereskan task-nya, pembatalan itu bocor sebagai CancelledError. Server asli tidak begitu."""
    original = WebSocketTestSession.__exit__

    def leave(self, *args):
        try:
            return original(self, *args)
        except CancelledError:
            return False

    monkeypatch.setattr(WebSocketTestSession, "__exit__", leave)


@pytest.fixture
def client(app):
    with TestClient(app) as client:
        yield client


@pytest.fixture
def make_store(db):
    number = itertools.count(1)

    def make(name=None, **fields):
        store = Store(name=name or f"Toko {next(number)}", **fields)
        db.add(store)
        db.commit()
        return store

    return make


@pytest.fixture
def make_user(db):
    number = itertools.count(1)

    def make(role=Role.employee, store=None, username=None, **fields):
        username = username or f"user{next(number)}"
        fields.setdefault("password_hash", "-")
        user = User(name=username, username=username, role=role, store_id=store.id if store else None, **fields)
        db.add(user)
        db.commit()
        return user

    return make


@pytest.fixture
def make_camera(db):
    number = itertools.count(1)

    def make(store, name=None, rtsp_url="rtsp://10.0.0.1/1", **fields):
        camera = Camera(store_id=store.id, name=name or f"Kamera {next(number)}", rtsp_url=rtsp_url, **fields)
        db.add(camera)
        db.commit()
        return camera

    return make


@pytest.fixture
def make_zone(db):
    number = itertools.count(1)

    def make(camera, name=None, kind=ZoneKind.table, points=SQUARE, **fields):
        name = name or f"Zona {next(number)}"
        # Zona sudah ada jauh sebelum data tesnya, kecuali disebutkan lain.
        fields.setdefault("created_at", datetime(2026, 1, 1, tzinfo=UTC))
        zone = Zone(store_id=camera.store_id, camera_id=camera.id, name=name, kind=kind, points=points, **fields)
        db.add(zone)
        db.commit()
        return zone

    return make


@pytest.fixture
def make_period(db):
    def make(zone, status, started_at, until_at, observed_at=None, source="sample"):
        period = WorkAreaPeriod(
            zone_id=zone.id,
            status=AreaStatus(status),
            source=source,
            started_at=started_at,
            until_at=until_at,
            observed_at=observed_at or until_at,
        )
        db.add(period)
        db.commit()
        return period

    return make


@pytest.fixture
def make_visit(db):
    def make(zone, started_at, until_at, state="done", person=0, observed_at=None, source="sample"):
        visit = ZoneVisit(
            zone_id=zone.id,
            source=source,
            person=person,
            started_at=started_at,
            until_at=until_at,
            observed_at=observed_at or until_at,
            state=VisitState(state),
        )
        db.add(visit)
        db.commit()
        return visit

    return make


@pytest.fixture
def make_crossing(db):
    number = itertools.count(1)

    def make(zone, at, direction="in", returning=False, source="sample"):
        crossing = DoorCrossing(
            zone_id=zone.id,
            source=source,
            track_id=next(number),
            at=at,
            direction=Direction(direction),
            returning=returning,
        )
        db.add(crossing)
        db.commit()
        return crossing

    return make


@pytest.fixture
def make_hour(db):
    number = itertools.count(1)

    def make(camera, hour, observed_seconds=3600, cells=None, source="sample", observed_at=None):
        row = CameraHour(
            camera_id=camera.id,
            source=source,
            hour=hour,
            run=f"uji-{next(number)}",
            observed_seconds=observed_seconds,
            observed_at=observed_at or hour + timedelta(seconds=observed_seconds),
            cells=cells or [0.0] * 576,
        )
        db.add(row)
        db.commit()
        return row

    return make
