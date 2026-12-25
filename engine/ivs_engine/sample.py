"""Orang buatan untuk mode data contoh. Hasilnya hanya bergantung pada masukan."""

import math
import zlib

from ivs_engine.modules import Track
from ivs_engine.packet import Box

WIDTH, HEIGHT = 0.1, 0.35
SWING_X, SWING_Y = 0.08, 0.04
# track_id, posisi tengah ayunan (kiri atas kotak), lama satu ayunan dalam detik
PEOPLE = ((1, 0.12, 0.45, 14.0), (2, 0.42, 0.3, 19.0), (3, 0.75, 0.5, 11.0))
LEAVING_ID, AWAY_SECONDS, CYCLE_SECONDS = 3, 90, 240

# Pengunjung: datang dari kiri bawah, berdiri di kanan, lalu kembali.
VISITOR_ID, VISIT_SECONDS = 4, 120
ARRIVED, LEAVES, GONE = 20, 60, 80
START_X, STAND_X, FOOT_Y = 0.05, 0.9, 0.95


def sample_tracks(path: str, t_ms: int) -> tuple[Track, ...]:
    shift = zlib.crc32(path.encode()) % 1000
    seconds = t_ms / 1000 + shift
    tracks = []
    for track_id, x, y, period in PEOPLE:
        if track_id == LEAVING_ID and seconds % CYCLE_SECONDS < AWAY_SECONDS:
            continue
        angle = 2 * math.pi * seconds / period
        box = Box(x + SWING_X * math.sin(angle), y + SWING_Y * math.cos(angle), WIDTH, HEIGHT, 0.9, track_id)
        # Selalu ada di ruangan, jadi bukan pengunjung baru saat mengayun melewati pintu.
        tracks.append(Track(track_id, box, track_id, True))
    if visitor := _visitor(seconds):
        tracks.append(visitor)
    return tuple(tracks)


def _visitor(seconds: float) -> Track | None:
    """Setiap orang datang dua kali. Kunjungan keduanya ditandai kembali."""
    visit, phase = divmod(seconds, VISIT_SECONDS)
    if phase >= GONE:
        return None
    walked = min(phase / ARRIVED, 1) if phase < LEAVES else (GONE - phase) / (GONE - LEAVES)
    x = START_X + (STAND_X - START_X) * walked
    person, second_visit = divmod(int(visit), 2)
    box = Box(x - WIDTH / 2, FOOT_Y - HEIGHT, WIDTH, HEIGHT, 0.9, VISITOR_ID)
    return Track(VISITOR_ID, box, 10 + person % 1000, second_visit == 1)
