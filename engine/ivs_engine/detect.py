"""Mendeteksi orang dengan YOLO11 lewat ONNX Runtime, di CPU."""

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import onnxruntime

from ivs_engine.packet import Box

SIZE = 640
GREY = 114
PERSON = 0
# Sengaja rendah: kotak yang lemah dipakai ByteTrack untuk meneruskan orang yang sudah dikenal.
MIN_CONFIDENCE = 0.1
MAX_OVERLAP = 0.7
# Sisanya untuk video dan layanan lain.
THREADS = 4


@dataclass(frozen=True)
class Letterbox:
    """Letak gambar asli di dalam kanvas persegi."""

    scale: float
    left: int
    top: int
    width: int
    height: int

    def box(self, x1: float, y1: float, x2: float, y2: float, confidence: float) -> Box:
        """Dari piksel kanvas ke koordinat 0-1 di gambar asli, dipotong di tepinya."""
        x1, x2 = (min(max((x - self.left) / self.scale / self.width, 0.0), 1.0) for x in (x1, x2))
        y1, y2 = (min(max((y - self.top) / self.scale / self.height, 0.0), 1.0) for y in (y1, y2))
        return Box(x1, y1, x2 - x1, y2 - y1, confidence)


def letterbox(image: np.ndarray) -> tuple[np.ndarray, Letterbox]:
    """Gambar diperkecil tanpa mengubah perbandingannya, sisanya abu-abu."""
    height, width = image.shape[:2]
    scale = SIZE / max(width, height)
    inner_width, inner_height = round(width * scale), round(height * scale)
    left, top = (SIZE - inner_width) // 2, (SIZE - inner_height) // 2
    canvas = np.full((SIZE, SIZE, 3), GREY, np.uint8)
    canvas[top : top + inner_height, left : left + inner_width] = cv2.resize(
        image, (inner_width, inner_height), interpolation=cv2.INTER_LINEAR
    )
    return canvas, Letterbox(scale, left, top, width, height)


def people(output: np.ndarray, fit: Letterbox) -> list[Box]:
    """Dari keluaran mentah [1, 84, 8400]: 4 angka kotak, lalu keyakinan untuk 80 kelas."""
    rows = output[0].T
    confidence = rows[:, 4 + PERSON]
    keep = confidence >= MIN_CONFIDENCE
    centre, size, confidence = rows[keep, :2], rows[keep, 2:4], confidence[keep]
    corners = np.hstack([centre - size / 2, centre + size / 2])
    return [
        fit.box(*(float(value) for value in corners[index]), float(confidence[index]))
        for index in _without_duplicates(corners, confidence)
    ]


def _without_duplicates(corners: np.ndarray, confidence: np.ndarray) -> list[int]:
    """Non-maximum suppression. Kotak dengan keyakinan tertinggi yang dipertahankan."""
    areas = np.prod(corners[:, 2:] - corners[:, :2], axis=1)
    order = np.argsort(-confidence, kind="stable")
    kept = []
    while order.size:
        best, rest = order[0], order[1:]
        kept.append(int(best))
        start = np.maximum(corners[best, :2], corners[rest, :2])
        end = np.minimum(corners[best, 2:], corners[rest, 2:])
        shared = np.prod(np.clip(end - start, 0, None), axis=1)
        order = rest[shared / (areas[best] + areas[rest] - shared) <= MAX_OVERLAP]
    return kept


class Detector:
    def __init__(self, model_path: Path) -> None:
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = THREADS
        # Tanpa ini, thread yang menganggur tetap memutar CPU di antara dua frame.
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self._session = onnxruntime.InferenceSession(str(model_path), options, providers=["CPUExecutionProvider"])
        self._input = self._session.get_inputs()[0].name

    def detect(self, image: np.ndarray) -> list[Box]:
        """`image` berupa RGB, 8 bit."""
        canvas, fit = letterbox(image)
        pixels = canvas.transpose(2, 0, 1)[None].astype(np.float32) / 255
        return people(self._session.run(None, {self._input: pixels})[0], fit)
