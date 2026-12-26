"""Bentuk paket kotak yang dikirim ke backend. Koordinat bernilai 0-1."""

import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    w: float
    h: float
    conf: float
    track_id: int | None = None
    zone: str | None = None
    # Nomor orang dari Re-ID. Backend tidak meneruskannya ke pegawai.
    person: int | None = None


@dataclass(frozen=True)
class BoxPacket:
    camera: str
    t_ms: int
    rtp: int
    boxes: tuple[Box, ...]
    # "sample", "marker", "python", atau "deepstream". Dua yang pertama ditandai Data contoh di website.
    source: str

    def to_json(self) -> str:
        return json.dumps(asdict(self))
