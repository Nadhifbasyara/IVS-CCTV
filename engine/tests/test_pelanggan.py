"""Modul pelanggan secara utuh, lewat pemuat modul yang sebenarnya."""

from pathlib import Path

from ivs_engine.modules import ModuleRunner, load_modules
from ivs_engine.records import CameraHourRow, Crossing, Visit
from ivs_engine.sample import sample_tracks
from ivs_engine.work_area import ZoneConfig
from tests.helpers import Frame, latest

ROOT = Path(__file__).parent.parent / "modules"
# Orang keempat berjalan di y = 0,95, ke kanan lalu kembali.
DOOR = ZoneConfig(1, "door", ((0.3, 1.0), (0.3, 0.9)), 10_000)
TABLE = ZoneConfig(2, "table", ((0.85, 0.9), (0.99, 0.9), (0.99, 0.99), (0.85, 0.99)), 10_000)
QUEUE = ZoneConfig(3, "queue", TABLE.points, 10_000)


def cycle_start(path):
    """Detik pertama saat orang keempat baru muncul di siklus genap (kunjungan pertama)."""
    for second in range(1, 1000):
        fourth = [t for t in sample_tracks(path, second * 1000) if t.id == 4]
        before = [t for t in sample_tracks(path, second * 1000 - 1000) if t.id == 4]
        if fourth and not before and not fourth[0].returning:
            return second


def test_sample_schedule_becomes_records(caplog):
    runner = ModuleRunner(load_modules(ROOT), ("pelanggan",), [DOOR, TABLE, QUEUE], camera_id=5)
    start = cycle_start("cam-5")
    records = []
    for step in range(240 * 5):
        t_ms = start * 1000 + step * 200
        records += runner.update(Frame(t_ms, sample_tracks("cam-5", t_ms)))
    assert not caplog.records
    records = latest(records)
    crossings = [r for r in records if isinstance(r, Crossing)]
    assert [(c.direction, c.returning) for c in crossings] == [("in", False), ("out", False), ("in", True), ("out", True)]
    assert len({c.person for c in crossings}) == 1
    for zone in (TABLE, QUEUE):
        visits = [r for r in records if isinstance(r, Visit) and r.zone_id == zone.id]
        assert [v.state for v in visits] == ["done", "done"]
        for visit in visits:
            # Masuk area di 0,85 kira-kira detik 18,8, keluar kira-kira detik 61,2.
            assert abs((visit.until_ms - visit.started_ms) / 1000 - 42.4) < 1
    assert {r.camera_id for r in records if isinstance(r, CameraHourRow)} == {5}


def test_changing_one_zone_keeps_others_running():
    runner = ModuleRunner(load_modules(ROOT), ("pelanggan",), [TABLE, QUEUE])
    start = cycle_start("cam-5") * 1000
    records = []
    for step in range(60 * 5):
        if step == 40 * 5:
            moved = ZoneConfig(3, "queue", ((0.8, 0.9), *QUEUE.points[1:]), 10_000)
            runner.configure(("pelanggan",), [TABLE, moved])
        records += runner.update(Frame(start + step * 200, sample_tracks("cam-5", start + step * 200)))
    started = {(v.zone_id, (v.started_ms - start) // 1000) for v in latest(records) if isinstance(v, Visit)}
    assert started == {(2, 18), (3, 18), (3, 40)} or started == {(2, 19), (3, 19), (3, 40)}
