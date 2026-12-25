from ivs_engine.sample import sample_boxes


def tracks(path, t_ms):
    return {box.track_id: box for box in sample_boxes(path, t_ms)}


def test_sample_boxes_stay_inside_frame():
    for path in ("cam-1", "cam-2"):
        for t_ms in range(0, 60_000, 67):
            for box in sample_boxes(path, t_ms):
                assert 0 <= box.x and box.x + box.w <= 1
                assert 0 <= box.y and box.y + box.h <= 1


def test_sample_people_move_smoothly():
    for t_ms in range(0, 60_000, 67):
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
    assert sample_boxes("cam-1", 5_000) == sample_boxes("cam-1", 5_000)
    assert sample_boxes("cam-1", 5_000) != sample_boxes("cam-2", 5_000)
