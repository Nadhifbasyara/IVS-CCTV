"""Memberi nomor yang tetap pada orang yang sama dari frame ke frame, dengan ByteTrack."""

from dataclasses import replace

import numpy as np
import supervision as sv
from trackers import ByteTrackTracker

from ivs_engine.modules import Track
from ivs_engine.packet import Box
from ivs_engine.work_area import GAP_MS

# Perkiraan gerak di pustakanya dibuat untuk satuan piksel, bukan 0-1.
WIDTH, HEIGHT = 1280, 720
PIXELS = np.array([WIDTH, HEIGHT, WIDTH, HEIGHT])
# Di bawah ini kotak hanya meneruskan orang yang sudah dikenal.
STRONG = 0.4
KEEP_SECONDS = 2


class PersonTracker:
    """Untuk satu kamera. Nomornya mulai dari 1 dan tidak pernah dipakai ulang."""

    def __init__(self, fps: float) -> None:
        self._fps = fps
        self._last_ms: int | None = None
        self._used = 0
        self._start()

    def _start(self) -> None:
        self._first = self._used + 1
        self._tracker = ByteTrackTracker(
            # Pustakanya menghitung lama ini pada 30 FPS.
            lost_track_buffer=KEEP_SECONDS * 30,
            frame_rate=self._fps,
            track_activation_threshold=STRONG,
            high_conf_det_threshold=STRONG,
        )

    def update(self, t_ms: int, boxes: list[Box]) -> list[Track]:
        """Hanya orang yang terlihat di frame ini dan sudah punya nomor."""
        if self._last_ms is not None and not 0 <= t_ms - self._last_ms <= GAP_MS:
            self._start()
        self._last_ms = t_ms
        corners = np.array([(b.x, b.y, b.x + b.w, b.y + b.h) for b in boxes], np.float64).reshape(-1, 4)
        found = self._tracker.update(
            sv.Detections(
                xyxy=corners * PIXELS,
                confidence=np.array([b.conf for b in boxes], np.float64),
                data={"index": np.arange(len(boxes))},
            ),
            timestamp=t_ms / 1000,
        )
        tracks = []
        if found.tracker_id is None:
            return tracks
        for index, number in zip(found.data.get("index", ()), found.tracker_id):
            if number >= 0:
                track_id = self._first + int(number)
                self._used = max(self._used, track_id)
                tracks.append(Track(track_id, replace(boxes[int(index)], track_id=track_id), None, False))
        return tracks
