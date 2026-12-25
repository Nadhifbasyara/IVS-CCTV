from ivs_engine.records import CameraHourRow, Crossing, Visit
from ivs_engine.work_area import Period


def test_keys_do_not_collide():
    """Periode dan kunjungan di zona dan waktu yang sama adalah dua baris berbeda."""
    records = [
        Period(1, "occupied", 0, 0, 0),
        Visit(1, 0, 0, 0, 0, "open"),
        Visit(1, 5, 0, 0, 0, "open"),
        Crossing(1, 0, 0, "in"),
        CameraHourRow(0, "a", 1.0, (), 0, camera_id=1),
        CameraHourRow(0, "b", 1.0, (), 0, camera_id=1),
    ]
    assert len({record.key for record in records}) == len(records)
    assert sorted(record.key for record in records)


def test_key_ignores_changing_values():
    assert Visit(1, 0, 0, 5, 5, "open").key == Visit(1, 0, 0, 9, 9, "done").key
    assert Crossing(1, 2, 0, "in").key == Crossing(1, 2, 0, "in", 7, True).key
