import os
from datetime import UTC, date, datetime, time

import psycopg
import pytest

from ivs_engine.states import REID, Memory, StateStore, day_of


def ms(*parts):
    return int(datetime(*parts, tzinfo=UTC).timestamp() * 1000)


class FakeStore:
    def __init__(self, saved=None):
        self.saved, self.broken = saved or {}, False

    def load(self, camera, module, day):
        if self.broken:
            raise psycopg.OperationalError("mati")
        return self.saved.get((camera, module, day))

    def save(self, camera, module, day, state):
        if self.broken:
            raise psycopg.OperationalError("mati")
        self.saved[camera, module, day] = state


class Part:
    """Pengganti Identifier."""

    def __init__(self):
        self.value = None

    def state(self):
        return self.value

    def restore(self, state):
        self.value = state

    def new_day(self):
        self.value = {"baru": True}


class Modules:
    def __init__(self, **states):
        self.values, self.restored = states, None

    def names(self):
        return tuple(self.values)

    def state(self):
        return self.values

    def restore(self, states):
        self.restored = states


EVENING = ms(2026, 12, 26, 16, 59, 50)  # 23.59.50 di Jakarta
MIDNIGHT = ms(2026, 12, 26, 17, 0, 0)
JAKARTA = ("Asia/Jakarta", time(0))
TODAY, TOMORROW = date(2026, 12, 26), date(2026, 12, 27)


def test_day_follows_the_store():
    assert day_of(EVENING, *JAKARTA) == TODAY
    assert day_of(MIDNIGHT, *JAKARTA) == TOMORROW
    assert day_of(EVENING, "Asia/Jayapura", time(0)) == TOMORROW


def test_store_open_past_midnight_keeps_its_day():
    """Buka sampai 02.00: pengunjung pukul 00.30 masih bagian dari hari sebelumnya."""
    closes = time(2)
    assert day_of(MIDNIGHT + 30 * 60_000, "Asia/Jakarta", closes) == TODAY
    assert day_of(MIDNIGHT + 119 * 60_000, "Asia/Jakarta", closes) == TODAY
    assert day_of(MIDNIGHT + 120 * 60_000, "Asia/Jakarta", closes) == TOMORROW


def test_new_day_starts_empty():
    """Tanpa membaca database, jadi tetap berjalan saat database mati."""
    store, reid, modules = FakeStore({(5, REID, TODAY): {"next": 9}}), Part(), Modules()
    memory = Memory(store, 5, *JAKARTA, reid)
    assert memory.ready(EVENING, modules) and reid.value == {"next": 9}
    reid.value = {"next": 10}
    assert memory.ready(EVENING + 5000, modules) and reid.value == {"next": 10}
    store.broken = True
    assert memory.ready(MIDNIGHT, modules) and reid.value == {"baru": True}


def test_saved_every_thirty_seconds_and_on_stop():
    store, reid, modules = FakeStore(), Part(), Modules(pelanggan={"a": 1}, pegawai={})
    memory = Memory(store, 5, *JAKARTA, reid)
    start = ms(2026, 12, 26, 3)
    memory.ready(start, modules)
    reid.value = {"next": 1}
    memory.keep(start + 29_000, modules)
    memory.flush()
    assert store.saved == {}
    memory.keep(start + 30_000, modules)
    memory.flush()
    # Ingatan kosong tidak perlu disimpan.
    assert store.saved == {(5, REID, TODAY): {"next": 1}, (5, "pelanggan", TODAY): {"a": 1}}
    reid.value = {"next": 2}
    memory.keep(start + 31_000, modules, now=True)
    memory.flush()
    assert store.saved[5, REID, TODAY] == {"next": 2}


def test_modules_get_their_state_back():
    store = FakeStore({(5, "pelanggan", TODAY): {"a": 1}})
    modules = Modules(pelanggan={}, pegawai={})
    Memory(store, 5, *JAKARTA, Part()).ready(EVENING, modules)
    assert modules.restored == {"pelanggan": {"a": 1}}


def test_not_ready_until_the_state_is_read():
    """Kalau tidak, nomor yang sudah dipakai hari itu diberikan lagi ke orang lain."""
    now = [0.0]
    store, reid = FakeStore({(5, REID, TODAY): {"next": 9}}), Part()
    memory = Memory(store, 5, *JAKARTA, reid, clock=lambda: now[0])
    store.broken = True
    assert not memory.ready(EVENING, Modules())
    memory.keep(EVENING + 60_000, Modules(), now=True)
    store.broken = False
    memory.flush()
    assert store.saved == {(5, REID, TODAY): {"next": 9}}
    # Tidak mencoba di setiap frame.
    assert not memory.ready(EVENING, Modules())
    now[0] = 10.0
    assert memory.ready(EVENING, Modules()) and reid.value == {"next": 9}


def test_failed_save_is_tried_again():
    store, reid = FakeStore(), Part()
    memory = Memory(store, 5, *JAKARTA, reid)
    memory.ready(EVENING, Modules())
    reid.value = {"next": 3}
    memory.keep(EVENING, Modules(), now=True)
    store.broken = True
    memory.flush()
    store.broken = False
    memory.flush()
    assert store.saved == {(5, REID, TODAY): {"next": 3}}


@pytest.fixture
def connection():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True, connect_timeout=5) as conn:
        conn.execute(
            "CREATE TEMP TABLE module_states (camera_id int, module text, day date, state jsonb,"
            " PRIMARY KEY (camera_id, module))"
        )
        yield conn


@pytest.mark.skipif("DATABASE_URL" not in os.environ, reason="perlu PostgreSQL")
def test_state_store_keeps_one_day(connection):
    class Shared:
        """Sambungan yang sama, supaya tabel sementaranya terlihat."""

        def __enter__(self):
            return connection

        def __exit__(self, *_error):
            return False

    store = StateStore(Shared)
    assert store.load(5, REID, TODAY) is None
    store.save(5, REID, TODAY, {"next": 1})
    store.save(5, REID, TODAY, {"next": 2})
    assert store.load(5, REID, TODAY) == {"next": 2}
    assert store.load(5, REID, TOMORROW) is None
    store.save(5, REID, TOMORROW, {"next": 3})
    assert store.load(5, REID, TODAY) is None
