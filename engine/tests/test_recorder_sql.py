"""Perintah SQL dijalankan di PostgreSQL asli, pada tabel sementara yang hilang saat sambungan ditutup."""

import os

import psycopg
import pytest

from ivs_engine.recorder import Recorder
from ivs_engine.work_area import Period

pytestmark = pytest.mark.skipif("DATABASE_URL" not in os.environ, reason="perlu PostgreSQL")


@pytest.fixture
def connection():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True, connect_timeout=5) as conn:
        # Nama tabel sementara didahulukan, jadi tabel yang sebenarnya tidak tersentuh.
        conn.execute(
            "CREATE TEMP TABLE work_area_periods (zone_id int, status areastatus, source text, started_at timestamptz,"
            " until_at timestamptz, observed_at timestamptz, UNIQUE (zone_id, started_at))"
        )
        yield conn


def rows(conn):
    query = "SELECT status::text, extract(epoch FROM until_at)::int FROM pg_temp.work_area_periods ORDER BY started_at"
    return conn.execute(query).fetchall()


def test_period_is_extended(connection):
    recorder = Recorder(lambda: connection, "sample")
    for until in (1_000, 2_000):
        recorder.put([Period(1, "occupied", 0, until, until)])
        assert recorder.flush()
    assert rows(connection) == [("occupied", 2)]


def test_empty_replaces_one_frame_occupied(connection):
    recorder = Recorder(lambda: connection, "sample")
    recorder.put([Period(1, "occupied", 0, 0, 0)])
    assert recorder.flush()
    recorder.put([Period(1, "empty", 0, 10_000, 10_000)])
    assert recorder.flush()
    assert rows(connection) == [("empty", 10)]
