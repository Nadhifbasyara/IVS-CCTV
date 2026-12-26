import random

import pytest

from ivs_engine.records import Crossing
from ivs_engine.work_area import ZoneConfig
from modules.pelanggan.door import Door
from tests.helpers import frame, person


def door(*points):
    return Door(ZoneConfig(3, "door", points or ((0.5, 0.2), (0.5, 0.8)), 10_000))


def walk(door, path, start=0):
    """Berdiri 1,2 detik di setiap titik, dengan 5 frame per detik."""
    found = []
    for index, point in enumerate([point for point in path for _ in range(6)]):
        found += door.update(frame(start + index * 0.2, person(*point)))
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
    found = []
    for second in (2, 2.5, 3, 3.5):
        found += here.update(frame(second, person(0.3, 0.5, id=8, person=4, returning=True)))
    # Waktunya saat garis dilewati, bukan saat dipastikan.
    assert found == [Crossing(3, 8, 2_000, "in", 4, True)]


def test_person_leaving_the_picture_right_after_the_door_is_counted():
    here = door()
    walk(here, [(0.3, 0.5)])
    here.update(frame(1.2, person(0.6, 0.5)))
    found = [crossing for second in (1.4, 1.8, 2.2, 2.6) for crossing in here.update(frame(second))]
    assert [(c.direction, c.at_ms) for c in found] == [("out", 1_200)]


@pytest.mark.parametrize("jitter", [0.003, 0.005, 0.007, 0.01])
def test_noisy_standing_on_line_for_five_minutes(jitter):
    noise = random.Random(1)
    here = door()
    walk(here, [(0.3, 0.5)])
    path = [(noise.gauss(0.5, jitter), 0.5) for _ in range(1500)]
    found = [c for i, point in enumerate(path) for c in here.update(frame(1.2 + i * 0.2, person(*point)))]
    assert len(found) <= 1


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
    assert walk(here, [(0.7, 0.5)], start=6.1) == []
    assert [c.direction for c in walk(here, [(0.3, 0.5)], start=7.5)] == ["in"]


def test_side_forgotten_when_person_was_gone_long():
    here = door()
    walk(here, [(0.3, 0.5)])
    for second in range(2, 8):
        here.update(frame(second))
    assert walk(here, [(0.7, 0.5)], start=8) == []


def test_repeated_frame_is_ignored():
    here = door()
    walk(here, [(0.3, 0.5)])
    assert here.update(frame(0, person(0.7, 0.5))) == []



def test_crossing_completed_later():
    here = door()
    (first,) = walk(here, [(0.7, 0.5), (0.3, 0.5)])
    assert (first.person, first.returning) == (None, False)
    (completed,) = here.update(frame(2.6, person(0.3, 0.5, person=7, returning=True)))
    assert completed.key == first.key
    assert (completed.person, completed.returning) == (7, True)
    # Sesudah itu orangnya memang sudah pernah masuk, tetapi catatan ini tidak berubah lagi.
    assert here.update(frame(2.8, person(0.3, 0.5, person=7, returning=True))) == []


def test_only_the_first_entry_is_new_when_completed_later():
    here = door()
    assert [c.direction for c in walk(here, [(0.7, 0.5), (0.3, 0.5), (0.7, 0.5), (0.3, 0.5)])] == ["in", "out", "in"]
    completed = here.update(frame(5, person(0.3, 0.5, person=7)))
    assert [(c.direction, c.person, c.returning) for c in completed] == [
        ("in", 7, False), ("out", 7, True), ("in", 7, True),
    ]
