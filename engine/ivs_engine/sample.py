"""Kotak orang buatan untuk mode data contoh. Hasilnya hanya bergantung pada masukan."""

import math
import zlib

from ivs_engine.packet import Box

WIDTH, HEIGHT = 0.1, 0.35
SWING_X, SWING_Y = 0.08, 0.04
# track_id, posisi tengah ayunan (kiri atas kotak), lama satu ayunan dalam detik
PEOPLE = ((1, 0.12, 0.45, 14.0), (2, 0.42, 0.3, 19.0), (3, 0.75, 0.5, 11.0))
LEAVING_ID, AWAY_SECONDS, CYCLE_SECONDS = 3, 90, 240


def sample_boxes(path: str, t_ms: int) -> tuple[Box, ...]:
    shift = zlib.crc32(path.encode()) % 1000
    seconds = t_ms / 1000 + shift
    boxes = []
    for track_id, x, y, period in PEOPLE:
        if track_id == LEAVING_ID and seconds % CYCLE_SECONDS < AWAY_SECONDS:
            continue
        angle = 2 * math.pi * seconds / period
        boxes.append(
            Box(x + SWING_X * math.sin(angle), y + SWING_Y * math.cos(angle), WIDTH, HEIGHT, 0.9, track_id)
        )
    return tuple(boxes)
