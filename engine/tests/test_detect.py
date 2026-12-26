from pathlib import Path

import numpy as np
import pytest

from ivs_engine.detect import Detector, letterbox, people

MODEL = Path("/models/yolo11n.onnx")
VIDEO = Path("/media/resto1.mp4")


def raw(*found, size=8400):
    """Keluaran YOLO11 mentah. Tiap isi: (kelas, keyakinan, x tengah, y tengah, lebar, tinggi) dalam piksel."""
    output = np.zeros((1, 84, size), np.float32)
    for column, (kind, confidence, *box) in enumerate(found):
        output[0, :4, column] = box
        output[0, 4 + kind, column] = confidence
    return output


@pytest.mark.parametrize(("width", "height"), [(1280, 720), (640, 480), (480, 640)])
def test_letterbox_round_trip(width, height):
    image = np.zeros((height, width, 3), np.uint8)
    left, top, w, h = width // 4, height // 5, width // 8, height // 3
    image[top : top + h, left : left + w] = 255
    canvas, fit = letterbox(image)
    assert canvas.shape == (640, 640, 3)
    ys, xs = np.nonzero(canvas[:, :, 0] == 255)
    x1, x2, y1, y2 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    (box,) = people(raw((0, 0.9, (x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1)), fit)
    # Satu piksel di kanvas bisa berarti beberapa piksel di gambar asli.
    pixel = max(1, max(width, height) / 640)
    assert box.x * width == pytest.approx(left, abs=pixel)
    assert box.y * height == pytest.approx(top, abs=pixel)
    assert box.w * width == pytest.approx(w, abs=2 * pixel)
    assert box.h * height == pytest.approx(h, abs=2 * pixel)


SQUARE = letterbox(np.zeros((640, 640, 3), np.uint8))[1]


def test_nms_keeps_neighbours():
    # Kotak 100 x 100. Digeser 33 piksel berarti IoU 0,5, digeser 5 piksel berarti IoU 0,9.
    neighbours = people(raw((0, 0.9, 200, 200, 100, 100), (0, 0.8, 233, 200, 100, 100)), SQUARE)
    assert len(neighbours) == 2
    (one,) = people(raw((0, 0.8, 205, 200, 100, 100), (0, 0.9, 200, 200, 100, 100)), SQUARE)
    assert one.conf == pytest.approx(0.9)


def test_only_people():
    found = people(raw((56, 0.95, 100, 100, 50, 50), (0, 0.3, 400, 400, 50, 90)), SQUARE)
    assert [round(box.conf, 2) for box in found] == [0.3]


def test_low_confidence_is_kept_for_tracking():
    found = people(raw((0, 0.12, 100, 100, 50, 50), (0, 0.05, 400, 400, 50, 90)), SQUARE)
    assert [round(box.conf, 2) for box in found] == [0.12]


def test_box_is_cut_at_the_edge():
    (box,) = people(raw((0, 0.9, 10, 630, 100, 100)), SQUARE)
    assert (box.x, box.y) == pytest.approx((0, 580 / 640))
    assert (box.x + box.w, box.y + box.h) == pytest.approx((60 / 640, 1))


@pytest.mark.skipif(not MODEL.exists(), reason="models/yolo11n.onnx belum ada, lihat tools/models/README.md")
@pytest.mark.skipif(not VIDEO.exists(), reason="media/resto1.mp4 belum ada, lihat README.md")
def test_detects_people_in_resto1():
    from ivs_engine.replay import read_video

    image = next(image for t_ms, image in read_video(VIDEO) if t_ms >= 5000)
    found = Detector(MODEL).detect(image)
    assert sum(box.conf >= 0.4 for box in found) >= 4
