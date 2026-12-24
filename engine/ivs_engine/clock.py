"""Mencari waktu dan nomor RTP asli dari sebuah frame berdasarkan PTS-nya."""

import threading
from collections import deque
from dataclasses import dataclass, replace

NTP_TO_UNIX_SECONDS = 2_208_988_800
MAX_FRAMES = 300
TOLERANCE_NS = 5_000_000
RESET_NS = 1_000_000_000


def ntp_ns_to_unix_ms(ntp_ns: int) -> int:
    return ntp_ns // 1_000_000 - NTP_TO_UNIX_SECONDS * 1000


def rtp_timestamp(packet: bytes) -> int:
    """Byte ke-4 sampai ke-7 pada kepala paket RTP."""
    return int.from_bytes(packet[4:8], "big")


@dataclass(frozen=True)
class FrameTime:
    t_ms: int
    # MediaMTX memberi nomor yang sama ke semua pembaca, jadi browser mengenali
    # frame yang sama lewat nomor ini.
    rtp: int

    def not_after(self, now_ms: float) -> "FrameTime":
        """Pada awal sambungan, waktu RTCP bisa meleset ke masa depan."""
        return replace(self, t_ms=min(self.t_ms, int(now_ms)))


class PtsClock:
    """Diisi dari thread penerima dan dibaca dari thread decoder."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._frames: deque[tuple[int, FrameTime]] = deque(maxlen=MAX_FRAMES)

    def record(self, pts_ns: int, ntp_ns: int | None, rtp: int) -> None:
        """Dipanggil untuk tiap paket RTP. `ntp_ns` None selama laporan RTCP belum datang."""
        with self._lock:
            if self._frames:
                last_pts = self._frames[-1][0]
                if pts_ns == last_pts:
                    return
                if pts_ns < last_pts - RESET_NS:
                    self._frames.clear()
            if ntp_ns is not None:
                self._frames.append((pts_ns, FrameTime(ntp_ns_to_unix_ms(ntp_ns), rtp)))

    def lookup(self, pts_ns: int) -> FrameTime | None:
        with self._lock:
            if not self._frames:
                return None
            pts, frame = min(self._frames, key=lambda item: abs(item[0] - pts_ns))
        return frame if abs(pts - pts_ns) <= TOLERANCE_NS else None
