from app.media import plan_changes, reconcile


def test_plan_changes_touches_only_cam_paths():
    wanted = {"cam-1": "rtsp://a", "cam-2": "rtsp://baru", "cam-3": "rtsp://tetap"}
    actual = {"cam-2": "rtsp://lama", "cam-3": "rtsp://tetap", "cam-9": "rtsp://c", "test/marker": "publisher"}
    assert plan_changes(wanted, actual) == ({"cam-1": "rtsp://a", "cam-2": "rtsp://baru"}, {"cam-9"})


def test_disabled_camera_or_store_not_wanted(db, media, make_store, make_camera):
    store, closed = make_store(), make_store(active=False)
    on = make_camera(store, rtsp_url="rtsp://10.0.0.1/a")
    off = make_camera(store, enabled=False)
    media.paths = {off.path: "rtsp://10.0.0.1/1", make_camera(closed).path: "rtsp://10.0.0.1/1"}
    assert reconcile(db, media)
    assert media.paths == {on.path: "rtsp://10.0.0.1/a"}


def test_one_bad_camera_does_not_block_others(db, media, make_store, make_camera, caplog):
    store = make_store()
    bad = make_camera(store, rtsp_url="rtsp://admin:rahasia@10.0.0.1/1")
    good = make_camera(store)
    original = media.put

    def put(path, source):
        if path == bad.path:
            from app.media import MediaServerError

            raise MediaServerError("400")
        original(path, source)

    media.put = put
    assert not reconcile(db, media)
    assert list(media.paths) == [good.path]
    assert "rahasia" not in caplog.text
