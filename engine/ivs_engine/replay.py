"""Memproses file video tanpa layanan lain, untuk mengukur ketepatan.

python3 -m ivs_engine.replay VIDEO --zones zones.json [--out hasil.jsonl]

`zones.json` berisi daftar {id, kind, points, empty_after_seconds}. Waktu dihitung dari posisi di
video, mulai dari nol, jadi hasilnya sama di komputer yang cepat maupun lambat.
"""

import argparse
import json
import sys
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any, Protocol

import cv2
import numpy as np

from ivs_engine.cameras import parse_zone
from ivs_engine.detect import Detector
from ivs_engine.modules import Frame, ModuleRunner, load_modules
from ivs_engine.packet import Box
from ivs_engine.records import Record
from ivs_engine.reid import Embedder, Gallery, Identifier
from ivs_engine.track import PersonTracker
from ivs_engine.work_area import ZoneConfig
from ivs_engine.worker import Throttle

FPS = 5
MODULES_FOLDER = Path(__file__).parent.parent / "modules"
MODEL = Path("/models/yolo11n.onnx")
REID_MODEL = Path("/models/osnet_x0_25.onnx")


class Detects(Protocol):
    def detect(self, image: Any) -> list[Box]: ...


def read_video(path: Path | str) -> Iterator[tuple[int, np.ndarray]]:
    """Waktu dalam milidetik dan gambar RGB."""
    video = cv2.VideoCapture(str(path))
    if not video.isOpened():
        raise SystemExit(f"video tidak bisa dibuka: {path}")
    try:
        while True:
            found, image = video.read()
            if not found:
                return
            # Dibaca sesudah read(): sebelumnya nilainya masih milik frame yang lalu.
            yield round(video.get(cv2.CAP_PROP_POS_MSEC)), cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    finally:
        video.release()


def parse_zones(data: Iterable[dict]) -> list[ZoneConfig]:
    return [parse_zone(zone) for zone in data]


def replay(
    frames: Iterable[tuple[int, Any]],
    detector: Detects,
    zones: Sequence[ZoneConfig],
    identifier: Identifier | None = None,
) -> list[Record]:
    """Bentuk terakhir setiap catatan, seperti yang akan tersimpan di database."""
    specs = load_modules(MODULES_FOLDER)
    runner = ModuleRunner(specs, specs, zones)
    tracker, throttle = PersonTracker(FPS), Throttle(FPS)
    records: dict[tuple, Record] = {}
    for t_ms, image in frames:
        if throttle.due(t_ms):
            tracks = tracker.update(t_ms, detector.detect(image))
            if identifier is not None:
                tracks = identifier.assign(t_ms, image, tracks)
            found = runner.update(Frame(t_ms, tuple(tracks)))
            if identifier is not None:
                identifier.learn(found)
            records |= {record.key: record for record in found}
    return list(records.values())


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python3 -m ivs_engine.replay")
    parser.add_argument("video", type=Path)
    parser.add_argument("--zones", type=Path, required=True)
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument("--reid", type=Path, default=REID_MODEL)
    parser.add_argument("--out", type=Path)
    options = parser.parse_args(arguments)
    zones = parse_zones(json.loads(options.zones.read_text(encoding="utf-8")))
    records = replay(read_video(options.video), Detector(options.model), zones, Identifier(Embedder(options.reid), Gallery()))
    lines = "".join(json.dumps({"type": type(record).__name__} | asdict(record)) + "\n" for record in records)
    if options.out:
        options.out.write_text(lines, encoding="utf-8")
    else:
        sys.stdout.write(lines)


if __name__ == "__main__":
    main()
