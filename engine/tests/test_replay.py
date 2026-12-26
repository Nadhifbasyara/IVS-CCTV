import json
import time

import cv2
import numpy as np

from ivs_engine.packet import Box
from ivs_engine.replay import main, parse_zones, read_video, replay
from ivs_engine.records import CameraHourRow

TABLE = [{"id": 7, "kind": "table", "points": [[0, 0], [1, 0], [1, 1], [0, 1]], "empty_after_seconds": 60}]


class SeatedPerson:
    """Terlihat sampai detik ke-60. `delay` meniru komputer yang lambat."""

    def __init__(self, delay=0.0):
        self.calls, self._delay = 0, delay

    def detect(self, image):
        self.calls += 1
        time.sleep(self._delay)
        return [Box(0.4, 0.3, 0.1, 0.4, 0.9)] if image <= 60_000 else []


def video(seconds=120, fps=15):
    for n in range(seconds * fps):
        t_ms = round(n * 1000 / fps)
        yield t_ms, t_ms


def visits(records):
    """Heatmap punya nomor acak setiap kali dijalankan."""
    return [record for record in records if not isinstance(record, CameraHourRow)]


def test_replay_uses_video_time():
    fast, slow = SeatedPerson(), SeatedPerson(delay=0.002)
    quick = visits(replay(video(), fast, parse_zones(TABLE)))
    assert quick == visits(replay(video(), slow, parse_zones(TABLE)))
    (visit,) = quick
    assert visit.zone_id == 7 and visit.state == "done"
    assert visit.started_ms <= 400
    assert 59_000 <= visit.until_ms <= 60_200


def test_replay_checks_five_frames_per_second():
    detector = SeatedPerson()
    replay(video(seconds=10), detector, [])
    assert detector.calls == 50


def test_output_is_one_json_per_line(tmp_path, monkeypatch):
    zones, out = tmp_path / "zones.json", tmp_path / "hasil.jsonl"
    zones.write_text(json.dumps(TABLE))
    monkeypatch.setattr("ivs_engine.replay.read_video", lambda _path: video())
    monkeypatch.setattr("ivs_engine.replay.Detector", lambda _path: SeatedPerson())
    monkeypatch.setattr("ivs_engine.replay.Embedder", lambda _path: None)
    monkeypatch.setattr("ivs_engine.replay.Identifier", lambda _embedder, _gallery: None)
    main(["video.mp4", "--zones", str(zones), "--out", str(out)])
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    assert [row["zone_id"] for row in rows if row["type"] == "Visit"] == [7]


def test_frame_time_belongs_to_the_frame(tmp_path):
    file = tmp_path / "video.mp4"
    writer = cv2.VideoWriter(str(file), cv2.VideoWriter_fourcc(*"mp4v"), 10, (64, 64))
    for _ in range(4):
        writer.write(np.zeros((64, 64, 3), np.uint8))
    writer.release()
    assert [t_ms for t_ms, _image in read_video(file)] == [0, 100, 200, 300]
