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


@dataclass(frozen=True)
class BoxPacket:
    camera: str
    t_ms: int
    rtp: int
    boxes: tuple[Box, ...]

    def to_json(self) -> str:
        return json.dumps(asdict(self))
