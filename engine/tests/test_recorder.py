from datetime import UTC, datetime

import psycopg
from psycopg.errors import ForeignKeyViolation, NumericValueOutOfRange

from ivs_engine.recorder import Recorder
from ivs_engine.records import CameraHourRow, Crossing
from ivs_engine.work_area import Period


class FakeDb:
    """Menyimpan baris yang ditulis. `errors` dilempar berurutan sebelum menulis lagi."""

    def __init__(self):
        self.rows = []
        self.errors = []
        self.deleted_zones = set()
        self.closed = False
        self.during = None

    def connect(self):
        self.closed = False
        return self

    def execute(self, _sql, row):
        if self.errors:
            raise self.errors.pop(0)
        if row["zone_id"] in self.deleted_zones:
            raise ForeignKeyViolation
        if self.during:
            self.during()
        self.rows.append(row)

    def close(self):
        self.closed = True


def period(zone_id=1, started_ms=0, until_ms=1_000):
    return Period(zone_id, "occupied", started_ms, until_ms, until_ms)


def written(db):
    return [(row["zone_id"], row["started_at"], row["until_at"]) for row in db.rows]


def at(ms):
    return datetime.fromtimestamp(ms / 1000, UTC)


def test_flush_failure_keeps_periods():
    db = FakeDb()
    recorder = Recorder(db.connect, "sample")
    recorder.put([period(started_ms=0), period(started_ms=5_000, until_ms=6_000)])
    db.errors = [psycopg.OperationalError(), psycopg.OperationalError()]
    assert not recorder.flush()
    assert db.closed
    assert not recorder.flush()
    assert recorder.flush()
    assert written(db) == [(1, at(0), at(1_000)), (1, at(5_000), at(6_000))]
    assert db.rows[0]["source"] == "sample"
    assert recorder.flush() and len(db.rows) == 2


def test_connect_failure_keeps_periods():
    db = FakeDb()
    down = [psycopg.OperationalError()]

    def connect():
        if down:
            raise down.pop()
        return db

    recorder = Recorder(connect, "sample")
    recorder.put([period()])
    assert not recorder.flush()
    assert recorder.flush() and len(db.rows) == 1


def test_same_period_written_once_with_latest_values():
    db = FakeDb()
    recorder = Recorder(db.connect, "sample")
    recorder.put([period(until_ms=1_000)])
    recorder.put([period(until_ms=2_000)])
    assert recorder.flush()
    assert written(db) == [(1, at(0), at(2_000))]


def test_period_updated_while_writing_is_written_again():
    db = FakeDb()
    recorder = Recorder(db.connect, "sample")
    recorder.put([period(until_ms=1_000)])
    db.during = lambda: recorder.put([period(until_ms=2_000)])
    recorder.flush()
    db.during = None
    recorder.flush()
    assert written(db) == [(1, at(0), at(1_000)), (1, at(0), at(2_000))]


def test_deleted_zone_dropped_without_losing_others():
    db = FakeDb()
    db.deleted_zones = {1}
    recorder = Recorder(db.connect, "sample")
    recorder.put([period(1), period(1, 5_000, 6_000), period(2)])
    assert recorder.flush()
    assert [row["zone_id"] for row in db.rows] == [2]
    db.deleted_zones = set()
    assert recorder.flush() and len(db.rows) == 1


def test_record_refused_by_database_does_not_block_others():
    """Satu nilai yang salah dari sebuah modul tidak boleh menahan catatan lain selamanya."""
    db = FakeDb()
    db.errors = [NumericValueOutOfRange()]
    recorder = Recorder(db.connect, "sample")
    recorder.put([period(1), period(2)])
    assert recorder.flush()
    assert [row["zone_id"] for row in db.rows] == [2]
    assert recorder.flush() and len(db.rows) == 1


def test_record_with_wrong_type_does_not_stop_recording():
    db = FakeDb()
    recorder = Recorder(db.connect, "sample")
    recorder.put([Crossing(1, 1, None, "in"), period(2)])
    assert recorder.flush()
    assert [row["zone_id"] for row in db.rows] == [2]


def test_deleted_camera_does_not_drop_zone_with_same_number():
    class Db(FakeDb):
        def execute(self, sql, row):
            if "camera_id" in row:
                raise ForeignKeyViolation
            super().execute(sql, row)

    db = Db()
    recorder = Recorder(db.connect, "sample")
    recorder.put([CameraHourRow(0, "a", 1.0, (), 0, camera_id=1), period(1)])
    assert recorder.flush()
    assert [row["zone_id"] for row in db.rows] == [1]


def test_stale_visits_closed_before_new_ones_even_after_failure():
    calls = []

    class Db(FakeDb):
        def execute(self, sql, row):
            if self.errors:
                raise self.errors.pop(0)
            calls.append(sql.split()[0])

    db = Db()
    db.errors = [psycopg.OperationalError()]
    recorder = Recorder(db.connect, "sample")
    recorder.close_stale("sample")
    recorder.put([period()])
    assert not recorder.flush() and calls == []
    assert recorder.flush() and calls == ["UPDATE", "INSERT"]
    recorder.put([period(until_ms=3_000)])
    assert recorder.flush() and calls == ["UPDATE", "INSERT", "INSERT"]
