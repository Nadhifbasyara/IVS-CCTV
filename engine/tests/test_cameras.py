from datetime import time

from ivs_engine import cameras
from ivs_engine.cameras import CameraConfig, changes, fetch_cameras, fetch_zones
from ivs_engine.work_area import ZoneConfig


def test_changes_starts_and_stops():
    assert changes({"cam-1", "cam-2"}, {"cam-2", "cam-3"}) == ({"cam-3"}, {"cam-1"})
    assert changes(set(), set()) == (set(), set())


def test_cameras_and_zones_from_backend(monkeypatch):
    answers = {
        "cameras": [{"path": "cam-3", "rtsp_url": "rtsp://x/cam-3", "modules": ["pegawai"], "timezone": "Asia/Jayapura", "day_starts_at": "02:00:00"}],
        "zones": [{"id": 7, "path": "cam-3", "kind": "door", "points": [[0, 0.5], [1, 0.5]], "empty_after_seconds": 10}],
    }
    monkeypatch.setattr(cameras, "_get", lambda _url, _token, name: answers[name])
    (camera,) = fetch_cameras("", "").values()
    assert camera == CameraConfig("cam-3", "rtsp://x/cam-3", ("pegawai",), "Asia/Jayapura", time(2))
    assert camera.id == 3
    assert fetch_zones("", "") == {"cam-3": [ZoneConfig(7, "door", ((0, 0.5), (1, 0.5)), 10_000)]}
