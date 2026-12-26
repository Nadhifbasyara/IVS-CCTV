"""Mengenali orang yang sama setelah pelacakannya terputus, dari ciri penampilannya.

Hanya di dalam satu kamera dan satu hari. Yang disimpan hanya angka, tidak pernah gambar.
"""

import itertools
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Protocol

import cv2
import numpy as np
import onnxruntime

from ivs_engine.modules import Track
from ivs_engine.packet import Box
from ivs_engine.records import Crossing, Record
from ivs_engine.work_area import GAP_MS

WIDTH, HEIGHT = 128, 256
FEATURES = 512
# Rata-rata dan sebaran warna ImageNet, sama seperti saat model dilatih.
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
SPREAD = np.array([0.229, 0.224, 0.225], np.float32)
THREADS = 4

FRAMES = 5
UPDATE_MS = 10_000
# Ciri yang tidak cocok diperiksa lagi secepat ini, sebanyak ini, sebelum nomornya diragukan.
DOUBT_MS = 1_000
DOUBTS = 3
# Orang yang sama hampir selalu di atas ini, walaupun berganti posisi. Lihat docs/hasil/fase-5a-reid.md.
DIFFERENT = 0.55
# Yang tidak pernah masuk lewat pintu dilupakan setelah selama ini tidak terlihat. Mengingatnya tidak
# mengubah hitungan, sedangkan makin banyak yang diingat, makin mudah orang baru salah dikenali.
FORGET_MS = 600_000
TIDY_MS = 10_000
MIN_HEIGHT = 64
# Kotak sedekat ini dari tepi gambar dianggap terpotong.
EDGE = 0.005
# Bagian ciri lama yang dipertahankan saat diperbarui.
KEEP = 0.8
# Kotak yang tertutup kotak lain sebanyak ini bisa memuat orang yang sama, atau dua orang sekaligus.
MAX_COVERED = 0.7


class Embeds(Protocol):
    def embed(self, image: np.ndarray, boxes: Sequence[Box]) -> np.ndarray: ...


def _unit(vector: np.ndarray) -> np.ndarray:
    return vector / max(float(np.linalg.norm(vector)), 1e-12)


def _pair(one: int, other: int) -> tuple[int, int]:
    return min(one, other), max(one, other)


def _covered(a: Box, b: Box) -> bool:
    """Kotak yang lebih kecil hampir seluruhnya berada di dalam yang lain."""
    width = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
    height = min(a.y + a.h, b.y + b.h) - max(a.y, b.y)
    return width > 0 and height > 0 and width * height > MAX_COVERED * min(a.w * a.h, b.w * b.h)


class Embedder:
    def __init__(self, model_path: Path) -> None:
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = THREADS
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self._session = onnxruntime.InferenceSession(str(model_path), options, providers=["CPUExecutionProvider"])
        self._input = self._session.get_inputs()[0].name

    def embed(self, image: np.ndarray, boxes: Sequence[Box]) -> np.ndarray:
        """Satu baris per orang, panjang vektornya 1. `image` berupa RGB, 8 bit."""
        if not boxes:
            return np.zeros((0, FEATURES), np.float32)
        people = np.stack([self._crop(image, box) for box in boxes]).transpose(0, 3, 1, 2)
        features = self._session.run(None, {self._input: people})[0]
        return features / np.maximum(np.linalg.norm(features, axis=1, keepdims=True), 1e-12)

    @staticmethod
    def _crop(image: np.ndarray, box: Box) -> np.ndarray:
        height, width = image.shape[:2]
        left, top = int(box.x * width), int(box.y * height)
        right, bottom = max(round((box.x + box.w) * width), left + 1), max(round((box.y + box.h) * height), top + 1)
        person = cv2.resize(image[top:bottom, left:right], (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR)
        return (person.astype(np.float32) / 255 - MEAN) / SPREAD


# Ambang 0,75 diukur pada resto1.mp4, lihat docs/hasil/fase-5a-reid.md. Masih sementara.
class Gallery:
    """Orang yang sudah dikenal hari ini. Nomornya mulai dari 1."""

    def __init__(self, threshold: float = 0.75, margin: float = 0.05) -> None:
        self._threshold, self._margin = threshold, margin
        self.restore({})

    def match(self, vector: np.ndarray, visible: set[int]) -> tuple[int, bool]:
        """Nomor orang, dan apakah ia sudah pernah masuk hari ini.

        `visible` berisi nomor yang pasti orang lain, karena terlihat bersamaan."""
        vector = _unit(vector)
        ranked = sorted(
            ((float(known @ vector), person) for person, known in self._people.items() if person not in visible),
            reverse=True,
        )
        if ranked and ranked[0][0] >= self._threshold:
            best, person = ranked[0]
            close = [other for likeness, other in ranked[1:] if best - likeness < self._margin]
            if all(self._maybe_same(person, other) for other in close):
                for other in close:
                    self._merge(person, other)
                return person, self.has_entered(person)
        person = self._next
        self._next += 1
        self._people[person] = vector
        return person, False

    def _maybe_same(self, one: int, other: int) -> bool:
        """Satu orang bisa terlanjur punya dua nomor. Tanpa ini, ia terus mendapat nomor baru, karena
        kedua nomornya selalu sama miripnya."""
        alike = float(self._people[one] @ self._people[other]) >= self._threshold
        return alike and _pair(one, other) not in self._apart

    def _merge(self, person: int, other: int) -> None:
        if other in self._entered:
            self._entered.add(person)
        self._became[other] = person
        self._apart |= {
            _pair(person, one if two == other else two) for one, two in self._apart if other in (one, two)
        }
        self._drop({other})

    def _drop(self, people: set[int]) -> None:
        self._entered -= people
        self._apart = {pair for pair in self._apart if people.isdisjoint(pair)}
        for person in people:
            del self._people[person]

    def current(self, person: int) -> int:
        """Nomor yang berlaku sekarang, setelah nomor ganda digabung."""
        while person in self._became:
            person = self._became[person]
        return person

    def separate(self, one: int, other: int) -> None:
        """Keduanya terlihat bersamaan, jadi pasti dua orang."""
        self._apart.add(_pair(one, other))

    def forget(self, old: Iterable[int]) -> None:
        """Yang pernah masuk tetap diingat sampai harinya berakhir."""
        self._drop({person for person in old if person in self._people} - self._entered)

    def people(self) -> set[int]:
        return set(self._people)

    def keep_only(self, people: set[int]) -> None:
        """Hari baru. Yang masih terlihat tetap memakai nomornya, tetapi belum masuk hari ini."""
        self._entered = set()
        self._drop(self.people() - people)
        self._became = {}
        self._next = max(self._people, default=0) + 1

    def update(self, person: int, vector: np.ndarray) -> bool:
        """False jika cirinya terlalu berbeda, dan ciri lama dipertahankan."""
        known = self._people[person]
        if float(known @ _unit(vector)) < self._threshold:
            return False
        self._people[person] = _unit(KEEP * known + (1 - KEEP) * _unit(vector))
        return True

    def is_someone_else(self, person: int, vector: np.ndarray, visible: set[int]) -> bool:
        """Jelas bukan orang ini, atau lebih cocok dengan orang lain yang sedang tidak terlihat."""
        vector = _unit(vector)
        likeness = float(self._people[person] @ vector)
        return likeness < DIFFERENT or any(
            float(known @ vector) >= self._threshold
            for other, known in self._people.items()
            if other != person and other not in visible and not self._maybe_same(person, other)
        )

    def entered(self, person: int) -> None:
        if person in self._people:
            self._entered.add(person)

    def has_entered(self, person: int) -> bool:
        return person in self._entered

    def state(self) -> dict:
        return {
            "next": self._next,
            "entered": sorted(self._entered),
            "apart": [list(pair) for pair in sorted(self._apart)],
            "people": {
                str(person): np.round(vector.astype(np.float64), 4).tolist()
                for person, vector in self._people.items()
            },
        }

    def restore(self, state: dict) -> None:
        """Isi kosong berarti mulai dari awal."""
        self._next: int = state.get("next", 1)
        self._became: dict[int, int] = {}
        self._entered = set(state.get("entered", ()))
        self._apart = {_pair(*pair) for pair in state.get("apart", ())}
        self._people = {
            int(person): _unit(np.array(vector, np.float32)) for person, vector in state.get("people", {}).items()
        }


@dataclass
class _Known:
    """Yang diketahui tentang satu pelacakan."""

    seen_ms: int = 0
    box: Box | None = None
    person: int | None = None
    features: list[np.ndarray] = field(default_factory=list)
    updated_ms: int = 0
    # Ciri yang berturut-turut tidak cocok dengan nomornya.
    doubts: list[np.ndarray] = field(default_factory=list)
    # Orang yang pernah terlihat bersamanya, jadi pasti bukan dia.
    met: set[int] = field(default_factory=set)


class Identifier:
    """Memberi nomor orang pada hasil pelacakan satu kamera."""

    def __init__(self, embedder: Embeds, gallery: Gallery) -> None:
        self._embedder, self._gallery = embedder, gallery
        self._tracks: dict[int, _Known] = {}
        self._seen_ms: dict[int, int] = {}
        self._last_ms = self._tidied_ms = 0

    def assign(self, t_ms: int, image: np.ndarray, tracks: Sequence[Track]) -> list[Track]:
        self._tracks = {id: known for id, known in self._tracks.items() if 0 <= t_ms - known.seen_ms <= GAP_MS}
        here = [self._tracks.setdefault(track.id, _Known()) for track in tracks]
        for known, track in zip(here, tracks):
            known.seen_ms, known.box = t_ms, track.box
        for known in self._tracks.values():
            self._refresh(known)
        self._remember_company(here)
        self._last_ms = t_ms
        self._seen_ms |= {known.person: t_ms for known in here if known.person is not None}
        self._tidy(t_ms)
        wanted = [
            (known, track.box)
            for known, track in zip(here, tracks)
            if (known.person is None or t_ms - known.updated_ms >= UPDATE_MS)
            and usable(track.box, image)
            and not any(_covered(track.box, other.box) for other in tracks if other.id != track.id)
        ]
        if wanted:
            for (known, _box), vector in zip(wanted, self._embedder.embed(image, [box for _known, box in wanted])):
                self._look(known, vector, t_ms, here)
        return [
            track
            if known.person is None
            else replace(track, person=known.person, returning=self._gallery.has_entered(known.person))
            for known, track in zip(here, tracks)
        ]

    def learn(self, records: Iterable[Record]) -> None:
        """Yang baru masuk akan dianggap kembali pada lintasan berikutnya."""
        for record in records:
            if isinstance(record, Crossing) and record.direction == "in" and record.person is not None:
                self._gallery.entered(self._gallery.current(record.person))

    def state(self) -> dict:
        return self._gallery.state()

    def restore(self, state: dict) -> None:
        self._gallery.restore(state)
        self._tracks, self._seen_ms = {}, {}

    def new_day(self) -> None:
        """Semua dilupakan kecuali yang sedang terlihat, supaya orang yang sedang mengantre tidak
        terhitung dua kali."""
        self._tracks = {id: known for id, known in self._tracks.items() if known.seen_ms == self._last_ms}
        self._gallery.keep_only({known.person for known in self._tracks.values() if known.person is not None})
        for known in self._tracks.values():
            known.met &= self._gallery.people()

    def _tidy(self, t_ms: int) -> None:
        if 0 <= t_ms - self._tidied_ms < TIDY_MS:
            return
        self._tidied_ms = t_ms
        people = self._gallery.people()
        # Setelah mesin dimulai ulang, waktunya dihitung dari awal.
        self._seen_ms = {person: self._seen_ms.get(person, t_ms) for person in people}
        self._gallery.forget(person for person, seen in self._seen_ms.items() if t_ms - seen > FORGET_MS)

    def _refresh(self, known: _Known) -> None:
        """Nomor ganda bisa sudah digabung, dan nomor lama bisa sudah dilupakan."""
        if known.person is not None:
            known.person = self._gallery.current(known.person)
        known.met = {self._gallery.current(person) for person in known.met}

    def _look(self, known: _Known, vector: np.ndarray, t_ms: int, here: list[_Known]) -> None:
        if known.person is not None:
            self._check(known, vector, t_ms, here)
            return
        known.features.append(vector)
        if len(known.features) < FRAMES:
            return
        person, _returning = self._gallery.match(np.mean(known.features, axis=0), known.met | _people(here))
        self._seen_ms[person] = t_ms
        for other in self._tracks.values():
            self._refresh(other)
            # Pelacakan lama orang ini. Kalau muncul lagi, ia dikenali dari awal.
            if other.person == person:
                other.person = None
        known.person, known.updated_ms, known.features = person, t_ms, []
        self._remember_company(here)

    def _check(self, known: _Known, vector: np.ndarray, t_ms: int, here: list[_Known]) -> None:
        """Pelacakan bisa pindah ke orang lain, jadi nomornya diperiksa terus."""
        known.updated_ms = t_ms
        if self._gallery.update(known.person, vector):
            known.doubts = []
            return
        known.doubts.append(vector)
        if len(known.doubts) < DOUBTS:
            known.updated_ms = t_ms - UPDATE_MS + DOUBT_MS
            return
        doubted, known.doubts = np.mean(known.doubts, axis=0), []
        if self._gallery.is_someone_else(known.person, doubted, known.met | _people(here)):
            known.person, known.features, known.met = None, [], set()

    def _remember_company(self, here: list[_Known]) -> None:
        for one, other in itertools.combinations(here, 2):
            # Selama nomornya diragukan, kebersamaannya bukan bukti apa pun.
            if one.doubts or other.doubts or _covered(one.box, other.box):
                continue
            if other.person is not None:
                one.met.add(other.person)
            if one.person is not None:
                other.met.add(one.person)
                if other.person is not None:
                    self._gallery.separate(one.person, other.person)


def _people(tracks: Iterable[_Known]) -> set[int]:
    return {known.person for known in tracks if known.person is not None}


def usable(box: Box, image: np.ndarray) -> bool:
    """Cukup besar dan tidak terpotong tepi gambar."""
    inside = box.x > EDGE and box.y > EDGE and box.x + box.w < 1 - EDGE and box.y + box.h < 1 - EDGE
    return inside and box.h * image.shape[0] >= MIN_HEIGHT
