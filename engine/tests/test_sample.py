from ivs_engine.sample import sample_tracks


def tracks(path, t_ms):
    return {track.id: track.box for track in sample_tracks(path, t_ms)}


def test_sample_tracks_stay_inside_frame():
    for path in ("cam-1", "cam-2"):
        for t_ms in range(0, 120_000, 67):
            for box in tracks(path, t_ms).values():
                assert 0 <= box.x and box.x + box.w <= 1
                assert 0 <= box.y and box.y + box.h <= 1


def test_sample_people_move_smoothly():
    for t_ms in range(0, 120_000, 67):
        now, later = tracks("cam-1", t_ms), tracks("cam-1", t_ms + 67)
        for track_id in now.keys() & later.keys():
            assert abs(now[track_id].x - later[track_id].x) <= 0.02
            assert abs(now[track_id].y - later[track_id].y) <= 0.02
    assert tracks("cam-1", 0)[1].x != tracks("cam-1", 3_000)[1].x


def test_sample_person_leaves():
    seconds = [3 in tracks("cam-1", t * 1000) for t in range(240)]
    assert seconds.count(False) == 90
    assert all({1, 2} <= tracks("cam-1", t * 1000).keys() for t in range(240))


def test_same_input_same_result_but_cameras_differ():
    assert sample_tracks("cam-1", 5_000) == sample_tracks("cam-1", 5_000)
    assert sample_tracks("cam-1", 5_000) != sample_tracks("cam-2", 5_000)


def fourth(t_ms):
    return next((track for track in sample_tracks("cam-1", t_ms) if track.id == 4), None)


def test_visitor_schedule():
    """Siklus 120 detik: datang 20 detik, berdiri 40 detik, pergi 20 detik, lalu tidak ada."""
    seconds = [fourth(t * 1000) for t in range(240)]
    assert seconds.count(None) == 80
    seen = [track.foot for track in seconds if track]
    assert {round(y, 6) for _x, y in seen} == {0.95}
    assert min(x for x, _y in seen) >= 0.05 - 1e-9 and max(x for x, _y in seen) <= 0.9 + 1e-9
    assert sum(abs(x - 0.9) < 1e-9 for x, _y in seen) in (80, 81, 82)


def test_every_second_visit_is_returning():
    visits = []
    for second in range(0, 1200):
        track = fourth(second * 1000)
        if track and (track.person, track.returning) not in visits:
            visits.append((track.person, track.returning))
    whole = visits[1:-1]
    for (person, returning), (next_person, next_returning) in zip(whole, whole[1:]):
        assert returning != next_returning
        assert (person == next_person) == next_returning


def test_regulars_are_known_and_not_new_visitors():
    others = [track for track in sample_tracks("cam-1", 0) if track.id != 4]
    assert all(track.person == track.id and track.returning for track in others)
