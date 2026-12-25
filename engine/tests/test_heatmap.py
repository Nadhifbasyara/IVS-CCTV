import pytest

from modules.pelanggan.heatmap import COLUMNS, ROWS, SAVE_MS, Heatmap
from tests.helpers import frame, latest, person

HOUR = 3600


def play(heatmap, start, end, fps, *people):
    found = []
    for index in range(round((end - start) * fps) + 1):
        found += heatmap.update(frame(start + index / fps, *people))
    return latest(found)


def cell(row, x, y):
    return row.cells[int(y * ROWS) * COLUMNS + int(x * COLUMNS)]


def test_heatmap_same_at_5_and_15_fps():
    totals = [sum(play(Heatmap("a"), 0, 60, fps, person(0.5, 0.5))[0].cells) for fps in (5, 15)]
    assert totals[0] == pytest.approx(60, rel=0.02)
    assert totals[1] == pytest.approx(totals[0], rel=0.02)


def test_heatmap_position_and_people():
    (row,) = play(Heatmap("a"), 0, 20, 5, person(0.5, 0.5, 1), person(0.51, 0.51, 2), person(0.9, 0.95, 3))
    assert len(row.cells) == 576
    assert (cell(row, 0.5, 0.5), cell(row, 0.9, 0.95)) == pytest.approx((40, 20))
    assert sum(row.cells) == pytest.approx(60)
    assert (row.hour_ms, row.run, row.observed_seconds) == (0, "a", pytest.approx(20))


def test_feet_at_edges_stay_in_grid():
    (row,) = play(Heatmap("a"), 0, 10, 5, person(1.0, 1.0, 1), person(-0.01, 0.5, 2))
    assert row.cells[-1] == pytest.approx(10)
    assert cell(row, 0, 0.5) == pytest.approx(10)


def test_heatmap_hour_boundary():
    before, after = play(Heatmap("a"), HOUR - 10.5, HOUR + 10, 1, person(0.5, 0.5))
    assert (before.hour_ms, after.hour_ms) == (0, HOUR * 1000)
    assert (sum(before.cells), before.observed_seconds) == pytest.approx((10.5, 10.5))
    assert before.observed_ms == HOUR * 1000 and after.observed_ms > HOUR * 1000
    # Frame terakhir di detik 9,5 setelah pergantian jam, dan catatannya ditulis tiap beberapa detik.
    assert sum(after.cells) == pytest.approx(after.observed_seconds)
    assert after.observed_seconds <= 9.5


def test_empty_camera_is_still_observed():
    (row,) = play(Heatmap("a"), 0, 30, 5)
    assert (row.observed_seconds, sum(row.cells), row.observed_ms) == (pytest.approx(30), 0, 30_000)


def test_gap_is_not_observed():
    heatmap = Heatmap("a")
    play(heatmap, 0, 10, 5, person(0.5, 0.5))
    (row,) = play(heatmap, 100, 110, 5, person(0.5, 0.5))
    assert (row.observed_seconds, sum(row.cells)) == pytest.approx((20, 20))


def test_slow_frames_add_at_most_one_second_to_a_cell():
    (row,) = play(Heatmap("a"), 0, 36, 1 / 3, person(0.5, 0.5))
    assert (row.observed_seconds, sum(row.cells)) == pytest.approx((36, 12))


def test_not_written_every_frame():
    heatmap = Heatmap("a")
    written = [bool(heatmap.update(frame(i / 10))) for i in range(601)]
    assert sum(written) == 60_000 // SAVE_MS


def test_repeated_frame_is_ignored():
    heatmap = Heatmap("a")
    play(heatmap, 0, 5, 5, person(0.5, 0.5))
    assert heatmap.update(frame(5)) == heatmap.update(frame(4)) == []
