import itertools
import os

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import make_url, text
from sqlalchemy.orm import Session

from app.db import make_engine
from app.main import create_app
from app.models import Base, Camera, Role, Store, User
from app.settings import Settings

TEST_DB = "ivs_test"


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
    return Settings(database_url=database_url, ingest_token="rahasia", media_token="media", cookie_secure=False)


@pytest.fixture
def app(db, settings):
    return create_app(settings)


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
