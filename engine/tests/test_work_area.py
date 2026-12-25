import pytest

from ivs_engine.packet import Box
from ivs_engine.work_area import AreaTracker, WorkArea, ZoneConfig, inside

SQUARE = ((0.4, 0.4), (0.6, 0.4), (0.6, 0.6), (0.4, 0.6))
# Kakinya di (0.5, 0.5).
PERSON = Box(0.45, 0.2, 0.1, 0.3, 0.9)


def area(wait_s=10):
    return WorkArea(7, SQUARE, wait_s * 1000)


def play(area, *parts):
    """Satu frame per detik. Tiap bagian: detik awal, detik akhir (ikut), ada orang atau tidak.
    Hasilnya bentuk terakhir setiap periode, dari yang lama."""
    found = {}
    for start, end, present in parts:
        for second in range(start, end + 1):
            for period in area.update(second * 1000, [PERSON] if present else []):
                assert period.zone_id == 7
                found[period.started_ms] = period
    return [found[start] for start in sorted(found)]


def spans(periods):
    return [(p.status, p.started_ms, p.until_ms) for p in periods]


def test_short_absence_is_not_empty():
    assert spans(play(area(), (0, 20, True), (21, 29, False), (30, 40, True))) == [("occupied", 0, 40_000)]


def test_until_stays_at_last_person_while_waiting():
    (occupied,) = play(area(), (0, 20, True), (21, 29, False))
    assert (occupied.until_ms, occupied.observed_ms) == (20_000, 29_000)


def test_empty_counts_from_last_person():
    occupied, empty = play(area(), (0, 20, True), (21, 30, False))
    assert (occupied.status, empty.status) == ("occupied", "empty")
    assert empty.started_ms == occupied.until_ms == 20_000
    assert empty.until_ms == empty.observed_ms == 30_000


def test_empty_ends_where_occupied_starts():
    periods = play(area(), (0, 20, True), (21, 49, False), (50, 55, True))
    assert spans(periods) == [("occupied", 0, 20_000), ("empty", 20_000, 50_000), ("occupied", 50_000, 55_000)]


def test_gap_restarts_count():
    final = play(area(), (0, 60, False), (90, 120, False))
    assert spans(final) == [("empty", 0, 60_000), ("empty", 90_000, 120_000)]


def test_gap_of_five_seconds_continues():
    assert spans(play(area(), (0, 20, True), (25, 30, True))) == [("occupied", 0, 30_000)]


def test_longer_gap_splits_occupied():
    assert spans(play(area(), (0, 20, True), (26, 30, True))) == [("occupied", 0, 20_000), ("occupied", 26_000, 30_000)]


def test_nobody_at_start_is_unknown_until_wait_passes():
    here = area()
    assert play(here, (0, 9, False)) == []
    assert spans(play(here, (10, 10, False))) == [("empty", 0, 10_000)]


@pytest.mark.parametrize("wait_s", [5, 60])
def test_wait_is_configurable(wait_s):
    here = area(wait_s)
    assert len(play(here, (0, 20, True), (21, 20 + wait_s - 1, False))) == 1
    assert spans(play(here, (20 + wait_s, 20 + wait_s, False)))[-1] == ("empty", 20_000, (20 + wait_s) * 1000)


def test_changing_wait_keeps_period():
    here = area()
    play(here, (0, 20, True))
    here.empty_after_ms = 5_000
    assert spans(play(here, (21, 25, False))) == [("occupied", 0, 20_000), ("empty", 20_000, 25_000)]


@pytest.mark.parametrize("t_ms", [20_000, 19_000])
def test_old_or_repeated_frame_is_ignored(t_ms):
    here = area()
    play(here, (0, 20, True))
    assert here.update(t_ms, []) == []
    assert spans(play(here, (21, 21, True))) == [("occupied", 0, 21_000)]


def test_foot_point_decides():
    body_inside_feet_outside = Box(0.45, 0.4, 0.1, 0.3, 0.9)
    assert area().update(0, [body_inside_feet_outside]) == []
    assert len(area().update(0, [PERSON])) == 1


def test_concave_area():
    # Huruf U: lekukannya di tengah atas.
    u = ((0.1, 0.1), (0.3, 0.1), (0.3, 0.6), (0.7, 0.6), (0.7, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9))
    assert inside(u, 0.2, 0.3) and inside(u, 0.8, 0.3) and inside(u, 0.5, 0.8)
    assert not inside(u, 0.5, 0.3)


def config(**changes):
    return ZoneConfig(**({"id": 7, "kind": "work_area", "points": SQUARE, "empty_after_ms": 10_000} | changes))


def test_tracker_keeps_state_until_points_change():
    tracker = AreaTracker()
    assert tracker.update("cam-1", 0, [PERSON]) == []
    tracker.apply({"cam-1": [config()]})
    tracker.update("cam-1", 1_000, [PERSON])
    tracker.apply({"cam-1": [config(empty_after_ms=5_000)]})
    assert spans(tracker.update("cam-1", 2_000, [PERSON])) == [("occupied", 1_000, 2_000)]
    tracker.apply({"cam-1": [config(points=SQUARE[:3])]})
    assert spans(tracker.update("cam-1", 3_000, [PERSON])) == [("occupied", 3_000, 3_000)]
    assert tracker.update("cam-2", 3_000, [PERSON]) == []
    tracker.apply({})
    assert tracker.update("cam-1", 4_000, [PERSON]) == []


def test_person_in_one_frame_leaves_empty_not_occupied():
    """Orang yang terlihat satu frame saja: periode kosong sesudahnya mulai di waktu yang sama."""
    periods = play(area(), (0, 20, False), (21, 21, True), (22, 40, False))
    assert spans(periods) == [("empty", 0, 21_000), ("empty", 21_000, 40_000)]
