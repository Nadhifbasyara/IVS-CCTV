import httpx2
import pytest

from app.media import MediaMtx, MediaServerError, plan_changes, reconcile


def test_plan_changes_touches_only_cam_paths():
    wanted = {"cam-1": "rtsp://a", "cam-2": "rtsp://baru", "cam-3": "rtsp://tetap"}
    applied = {"cam-1": "rtsp://a", "cam-2": "rtsp://lama", "cam-3": "rtsp://tetap"}
    present = {"cam-2", "cam-3", "cam-9", "test/marker"}
    assert plan_changes(wanted, applied, present) == ({"cam-1": "rtsp://a", "cam-2": "rtsp://baru"}, {"cam-9"})


def test_unchanged_camera_registered_once(db, media, make_store, make_camera):
    camera = make_camera(make_store(), rtsp_url="rtsp://admin:lama@10.0.0.1/1")
    assert reconcile(db, media) and reconcile(db, media)
    assert media.puts == [camera.path]

    camera.rtsp_url = "rtsp://admin:baru@10.0.0.1/1"
    db.commit()
    assert reconcile(db, media)
    assert media.paths == {camera.path: "rtsp://admin:baru@10.0.0.1/1"}

    media.paths.clear()  # MediaMTX dimulai ulang
    assert reconcile(db, media)
    assert media.puts == [camera.path] * 3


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
            raise MediaServerError("400")
        original(path, source)

    media.put = put
    assert not reconcile(db, media)
    assert list(media.paths) == [good.path]
    assert "rahasia" not in caplog.text


def test_kick_of_gone_viewer_is_done():
    status = [404]
    media = MediaMtx("http://media", "t")
    media._http = httpx2.Client(
        base_url="http://media", transport=httpx2.MockTransport(lambda _request: httpx2.Response(status[0]))
    )
    media.kick("sudah-pergi")
    status[0] = 500
    with pytest.raises(MediaServerError):
        media.kick("masih-ada")
