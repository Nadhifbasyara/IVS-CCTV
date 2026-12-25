"""Perintah SQL dijalankan di PostgreSQL asli, pada tabel sementara yang hilang saat sambungan ditutup."""

import os

import psycopg
import pytest

from ivs_engine.recorder import Recorder
from ivs_engine.records import CameraHourRow, Crossing, Visit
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
        conn.execute(
            "CREATE TEMP TABLE zone_visits (zone_id int, person int, source text, started_at timestamptz,"
            " until_at timestamptz, observed_at timestamptz, state visitstate, UNIQUE (zone_id, started_at, person))"
        )
        conn.execute(
            "CREATE TEMP TABLE door_crossings (zone_id int, track_id int, source text, at timestamptz,"
            " direction direction, person int, \"returning\" bool, UNIQUE (zone_id, at, track_id))"
        )
        conn.execute(
            "CREATE TEMP TABLE camera_hours (camera_id int, source text, hour timestamptz, run text,"
            " observed_seconds float, observed_at timestamptz, cells jsonb, UNIQUE (camera_id, hour, run))"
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


def save(connection, *records, source="sample"):
    recorder = Recorder(lambda: connection, source)
    recorder.put(records)
    assert recorder.flush()


@pytest.mark.parametrize("table, record", [
    ("work_area_periods", Period(1, "empty", 0, 1_000, 1_000)),
    ("zone_visits", Visit(1, -4, 0, 1_000, 1_000, "open")),
    ("door_crossings", Crossing(1, 2, 0, "in")),
    ("camera_hours", CameraHourRow(0, "a", 1.5, (0.5, 1.0), 1_000, camera_id=1)),
])
def test_same_record_twice_is_one_row(connection, table, record):
    save(connection, record)
    save(connection, record)
    assert connection.execute(f"SELECT count(*) FROM pg_temp.{table}").fetchone() == (1,)


def test_later_values_win(connection):
    save(connection, Visit(1, 0, 0, 1_000, 1_000, "open"), Crossing(1, 2, 0, "in"))
    save(connection, CameraHourRow(0, "a", 1.5, (0.5, 1.0), 1_000, camera_id=1))
    save(connection, Visit(1, 0, 0, 2_000, 3_000, "done"), Crossing(1, 2, 0, "in", 7, True))
    save(connection, CameraHourRow(0, "a", 2.5, (1.5, 1.0), 2_000, camera_id=1))
    query = "SELECT state::text, extract(epoch FROM until_at)::int, extract(epoch FROM observed_at)::int FROM pg_temp.zone_visits"
    assert connection.execute(query).fetchall() == [("done", 2, 3)]
    query = "SELECT direction::text, person, \"returning\" FROM pg_temp.door_crossings"
    assert connection.execute(query).fetchall() == [("in", 7, True)]
    query = "SELECT observed_seconds, cells, extract(epoch FROM observed_at)::int FROM pg_temp.camera_hours"
    assert connection.execute(query).fetchall() == [(2.5, [1.5, 1.0], 2)]


def test_close_stale_only_own_source(connection):
    save(connection, Visit(1, 0, 0, 1_000, 1_000, "open"), Visit(1, 0, 5_000, 6_000, 6_000, "done"))
    save(connection, Visit(2, 0, 0, 1_000, 1_000, "open"), source="python")
    recorder = Recorder(lambda: connection, "sample")
    recorder.close_stale("sample")
    assert recorder.flush()
    query = "SELECT zone_id, state::text FROM pg_temp.zone_visits ORDER BY zone_id, started_at"
    assert connection.execute(query).fetchall() == [(1, "incomplete"), (1, "done"), (2, "open")]
