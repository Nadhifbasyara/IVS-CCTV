"""Mengukur kemiripan ciri orang yang sama dan orang berbeda, untuk menentukan ambang Re-ID.

python3 -m ivs_engine.similarity VIDEO

Orang yang sama: satu pelacakan, dengan jarak waktu minimal 10 detik. Orang berbeda: dua pelacakan
yang terlihat bersamaan. Ini memakai hasil pelacakan, bukan catatan manual, jadi nomor yang tertukar
ikut terhitung. Karena itu yang dilaporkan sebarannya, bukan nilai terendah atau tertingginya.
"""

import argparse
import itertools
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from ivs_engine.detect import Detector
from ivs_engine.packet import Box
from ivs_engine.reid import FRAMES, Embedder, usable
from ivs_engine.replay import FPS, MODEL, REID_MODEL, read_video
from ivs_engine.track import PersonTracker
from ivs_engine.worker import Throttle

APART_MS = 10_000
# Dua kotak yang setumpuk ini bisa berisi orang yang sama.
MAX_OVERLAP = 0.3
THRESHOLDS = (0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85)


def overlap(a: Box, b: Box) -> float:
    width = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
    height = min(a.y + a.h, b.y + b.h) - max(a.y, b.y)
    if width <= 0 or height <= 0:
        return 0.0
    return width * height / (a.w * a.h + b.w * b.h - width * height)


def compare(
    looks: dict[int, list[tuple[int, np.ndarray]]], together: set[frozenset[int]]
) -> tuple[list[float], list[float]]:
    """Kemiripan orang yang sama, dan kemiripan orang berbeda."""
    same = [
        float(a @ b)
        for seen in looks.values()
        for (start, a), (end, b) in itertools.combinations(seen, 2)
        if end - start >= APART_MS
    ]
    different = [
        float(a @ b)
        for one, other in itertools.combinations(looks, 2)
        if frozenset((one, other)) in together
        for _t, a in looks[one]
        for _t, b in looks[other]
    ]
    return same, different


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python3 -m ivs_engine.similarity")
    parser.add_argument("video", type=Path)
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument("--reid", type=Path, default=REID_MODEL)
    options = parser.parse_args(arguments)

    detector, embedder = Detector(options.model), Embedder(options.reid)
    tracker, throttle = PersonTracker(FPS), Throttle(FPS)
    waiting: dict[int, list[np.ndarray]] = defaultdict(list)
    looks: dict[int, list[tuple[int, np.ndarray]]] = defaultdict(list)
    together: set[frozenset[int]] = set()
    stacked: set[frozenset[int]] = set()
    for t_ms, image in read_video(options.video):
        if not throttle.due(t_ms):
            continue
        tracks = tracker.update(t_ms, detector.detect(image))
        for a, b in itertools.combinations(tracks, 2):
            pair = frozenset((a.id, b.id))
            (stacked if overlap(a.box, b.box) > MAX_OVERLAP else together).add(pair)
        # Sama seperti saat mengenali: rata-rata 5 ciri. Diulang paling cepat tiap 2 detik.
        chosen = [
            track
            for track in tracks
            if usable(track.box, image) and (not looks[track.id] or t_ms - looks[track.id][-1][0] >= 2000)
        ]
        for track, vector in zip(chosen, embedder.embed(image, [track.box for track in chosen])):
            waiting[track.id].append(vector)
            if len(waiting[track.id]) == FRAMES:
                mean = np.mean(waiting.pop(track.id), axis=0)
                looks[track.id].append((t_ms, mean / np.linalg.norm(mean)))
    same, different = compare({id: seen for id, seen in looks.items() if seen}, together - stacked)
    for name, values in (("orang sama", same), ("orang berbeda", different)):
        if not values:
            print(f"{name}: tidak ada pasangan")
            continue
        spread = " ".join(f"p{p}={np.percentile(values, p):.2f}" for p in (1, 5, 25, 50, 75, 95, 99))
        print(f"{name}: {len(values)} pasangan, {spread}")
    for threshold in THRESHOLDS:
        kept = np.mean(np.array(same) >= threshold) if same else 0
        wrong = np.mean(np.array(different) >= threshold) if different else 0
        print(f"ambang {threshold:.2f}: orang sama yang lolos {kept:.1%}, orang berbeda yang lolos {wrong:.1%}")


if __name__ == "__main__":
    main()
