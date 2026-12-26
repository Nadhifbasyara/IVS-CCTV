from ivs_engine.packet import Box
from ivs_engine.track import PersonTracker

STEP = 200


def walker(step, conf=0.9):
    return Box(0.2 + 0.005 * step, 0.4, 0.08, 0.3, conf)


def ids(tracks):
    return [track.id for track in tracks]


def run(tracker, steps, missing=(), start=0):
    """ID di setiap langkah, kosong jika orangnya tidak terlihat."""
    return {
        step: ids(tracker.update(start + step * STEP, [] if step in missing else [walker(step)])) for step in steps
    }


def test_new_person_gets_an_id_from_one():
    seen = run(PersonTracker(5), range(5))
    assert seen[4] == [1]


def test_track_keeps_box_and_is_not_yet_a_person():
    tracker = PersonTracker(5)
    run(tracker, range(4))
    (track,) = tracker.update(4 * STEP, [walker(4)])
    assert (track.box.x, track.box.y, track.box.w, track.box.h) == (0.22, 0.4, 0.08, 0.3)
    assert track.box.track_id == track.id
    assert (track.person, track.returning) == (None, False)


def test_track_keeps_id_through_short_miss():
    seen = run(PersonTracker(5), range(12), missing=(5, 6, 7))
    assert seen[4] == [1] and seen[5] == [] and seen[11] == [1]


def test_weak_box_continues_a_track_but_never_starts_one():
    tracker = PersonTracker(5)
    run(tracker, range(5))
    assert ids(tracker.update(5 * STEP, [walker(5, 0.15)])) == [1]
    other = PersonTracker(5)
    assert all(not other.update(step * STEP, [walker(step, 0.15)]) for step in range(6))


def test_two_people_get_two_ids():
    tracker = PersonTracker(5)
    for step in range(5):
        tracks = tracker.update(step * STEP, [walker(step), Box(0.7, 0.3, 0.08, 0.3, 0.8)])
    assert sorted(ids(tracks)) == [1, 2]


def test_track_ids_not_reused_after_gap():
    tracker = PersonTracker(5)
    run(tracker, range(5))
    after = run(tracker, range(5), start=60_000)
    assert after[4] == [2]


def test_clock_going_back_starts_over():
    tracker = PersonTracker(5)
    run(tracker, range(5), start=60_000)
    assert run(tracker, range(5))[4] == [2]


def test_neighbour_does_not_take_over_a_number():
    """Orang 1 tertutup. Orang ketiga muncul di antara dia dan orang 2, menutupi sebagian tempat keduanya."""
    tracker = PersonTracker(5)
    left, right, between = (Box(x, 0.4, 0.1, 0.3, 0.9) for x in (0.4, 0.51, 0.455))
    for step in range(5):
        before = ids(tracker.update(step * STEP, [left, right]))
    assert sorted(before) == [1, 2]
    for step in range(5, 9):
        tracks = tracker.update(step * STEP, [right, between])
    assert {track.box.x: track.id for track in tracks} == {0.51: 2, 0.455: 3}


def test_brisk_walker_keeps_one_id():
    """1,6 meter per detik, melintang: tiap langkah lebih dari setengah lebar kotaknya."""
    tracker, seen = PersonTracker(5), set()
    for step in range(20):
        seen.update(ids(tracker.update(step * STEP, [Box(0.1 + 0.0235 * step, 0.4, 0.044, 0.22, 0.8)])))
    assert seen == {1}
