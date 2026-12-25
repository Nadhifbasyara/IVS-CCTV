import pytest

from ivs_engine.records import Crossing
from ivs_engine.work_area import ZoneConfig
from modules.pelanggan.door import Door
from tests.helpers import frame, person


def door(*points):
    return Door(ZoneConfig(3, "door", points or ((0.5, 0.2), (0.5, 0.8)), 10_000))


def walk(door, path, step=0.2, start=0):
    found = []
    for index, point in enumerate(path):
        found += door.update(frame(start + index * step, person(*point)))
    return found


@pytest.mark.parametrize("path, expected", [
    ([(0.3, 0.5), (0.7, 0.5)], ["out"]),  # garis dari atas ke bawah: sisi kanan arahnya adalah kiri layar
    ([(0.7, 0.5), (0.3, 0.5)], ["in"]),
    ([(0.3, 0.95), (0.7, 0.95)], []),  # melewati perpanjangan garis, bukan garisnya
    ([(0.3, 0.5), (0.495, 0.5), (0.505, 0.5), (0.495, 0.5), (0.3, 0.5)], []),  # bergoyang di garis lalu mundur
    ([(0.3, 0.5), (0.505, 0.5), (0.495, 0.5), (0.505, 0.5), (0.7, 0.5)], ["out"]),
    ([(0.3, 0.5), (0.7, 0.5), (0.3, 0.5)], ["out", "in"]),
    # Memutari ujung garis, lalu kembali lewat pintunya.
    ([(0.3, 0.5), (0.3, 0.95), (0.7, 0.95), (0.7, 0.5), (0.3, 0.5)], ["in"]),
])
def test_door_from_top_to_bottom(path, expected):
    assert [crossing.direction for crossing in walk(door(), path)] == expected


def test_door_to_the_right():
    """Garis dari kiri ke kanan: sisi kanan arahnya adalah bawah layar."""
    here = door((0.2, 0.5), (0.8, 0.5))
    assert [c.direction for c in walk(here, [(0.5, 0.4), (0.5, 0.6)])] == ["in"]


def test_crossing_contents():
    here = door()
    here.update(frame(1, person(0.7, 0.5, id=8, person=4, returning=True)))
    found = here.update(frame(2, person(0.3, 0.5, id=8, person=4, returning=True)))
    assert found == [Crossing(3, 8, 2_000, "in", 4, True)]


def test_standing_on_line_for_a_minute_is_no_crossing():
    path = [(0.3, 0.5)] + [(0.5 + (0.009 if i % 2 else -0.009), 0.5) for i in range(300)]
    assert walk(door(), path) == []


def test_two_people_do_not_mix():
    here = door()
    here.update(frame(0, person(0.3, 0.5, 1), person(0.7, 0.5, 2)))
    assert here.update(frame(1, person(0.35, 0.5, 1), person(0.65, 0.5, 2))) == []


def test_side_forgotten_after_gap():
    here = door()
    walk(here, [(0.3, 0.5)])
    assert walk(here, [(0.7, 0.5)], start=5.1) == []
    assert [c.direction for c in walk(here, [(0.3, 0.5)], start=6)] == ["in"]


def test_side_forgotten_when_person_was_gone_long():
    here = door()
    walk(here, [(0.3, 0.5)])
    for second in range(1, 7):
        here.update(frame(second))
    assert walk(here, [(0.7, 0.5)], start=7) == []


def test_repeated_frame_is_ignored():
    here = door()
    walk(here, [(0.3, 0.5)])
    assert here.update(frame(0, person(0.7, 0.5))) == []
