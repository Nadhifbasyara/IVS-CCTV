"""Mengubah waktu frame di pipeline (PTS) menjadi waktu Unix dari jam MediaMTX."""

import threading
from collections import deque

NTP_TO_UNIX_SECONDS = 2_208_988_800
MAX_FRAMES = 300
TOLERANCE_NS = 5_000_000
RESET_NS = 1_000_000_000
FUTURE_TOLERANCE_MS = 100


def ntp_ns_to_unix_ms(ntp_ns: int) -> int:
    return ntp_ns // 1_000_000 - NTP_TO_UNIX_SECONDS * 1000


def is_plausible(t_ms: int, now_ms: float) -> bool:
    """Frame tidak mungkin berasal dari masa depan. MediaMTX dan mesin ini memakai jam yang sama.

    Pada awal sambungan, waktu dari RTCP bisa meleset sampai laporan berikutnya datang.
    """
    return t_ms <= now_ms + FUTURE_TOLERANCE_MS


class PtsClock:
    """Diisi dari thread penerima dan dibaca dari thread decoder."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._frames: deque[tuple[int, int]] = deque(maxlen=MAX_FRAMES)

    def record(self, pts_ns: int, ntp_ns: int | None) -> None:
        """`ntp_ns` bernilai None selama laporan waktu RTCP belum datang."""
        with self._lock:
            if self._frames and pts_ns < self._frames[-1][0] - RESET_NS:
                self._frames.clear()
            if ntp_ns is not None:
                self._frames.append((pts_ns, ntp_ns))

    def lookup(self, pts_ns: int) -> int | None:
        with self._lock:
            if not self._frames:
                return None
            pts, ntp = min(self._frames, key=lambda frame: abs(frame[0] - pts_ns))
        return ntp_ns_to_unix_ms(ntp) if abs(pts - pts_ns) <= TOLERANCE_NS else None
