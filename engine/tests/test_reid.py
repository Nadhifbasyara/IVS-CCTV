import json
import time
from pathlib import Path

import numpy as np
import pytest

from ivs_engine.modules import Track
from ivs_engine.packet import Box
from ivs_engine.records import Crossing
from ivs_engine.reid import Embedder, Gallery, Identifier

MODEL = Path("/models/osnet_x0_25.onnx")
IMAGE = np.zeros((720, 1280, 3), np.uint8)
STEP = 200


def vector(degrees, axis=1):
    """Vektor di bidang (0, axis). Kemiripan dua vektor sama dengan kosinus selisih sudutnya."""
    result = np.zeros(8, np.float32)
    result[0], result[axis] = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    return result


def test_same_vector_returns_same_person():
    gallery = Gallery()
    assert gallery.match(vector(0), set()) == (1, False)
    assert gallery.match(vector(10), set()) == (1, False)


def test_below_threshold_is_new():
    gallery = Gallery(threshold=0.7)
    gallery.match(vector(0), set())
    assert gallery.match(vector(50), set())[0] == 2


def test_two_similar_candidates_is_new():
    gallery = Gallery(threshold=0.7, margin=0.05)
    gallery.match(vector(0), set())
    gallery.match(vector(60), set())
    # Sama-sama 0,87 dari kedua orang.
    assert gallery.match(vector(30), set())[0] == 3


def test_two_numbers_of_one_person_are_not_rivals():
    """Orang yang terlanjur punya dua nomor tidak mendapat nomor ketiga."""
    gallery = Gallery(threshold=0.7, margin=0.05)
    gallery.match(vector(0), set())
    gallery.match(vector(10), {1})
    gallery.entered(1)
    # Tepat di tengah, dan nomor 1 atau 2 sama-sama sudah pernah masuk.
    number, returning = gallery.match(vector(5), set())
    assert number in (1, 2) and returning


def test_two_people_in_same_clothes_stay_rivals():
    gallery = Gallery(threshold=0.7, margin=0.05)
    gallery.match(vector(0), set())
    gallery.match(vector(10), {1})
    gallery.separate(1, 2)
    after = Gallery(threshold=0.7, margin=0.05)
    after.restore(json.loads(json.dumps(gallery.state())))
    for each in (gallery, after):
        assert each.match(vector(5), set())[0] == 3


def test_visible_person_is_not_matched():
    gallery = Gallery()
    gallery.match(vector(0), set())
    assert gallery.match(vector(0), {1})[0] == 2


def test_returning_only_after_entering():
    gallery = Gallery()
    gallery.match(vector(0), set())
    assert gallery.match(vector(0), set()) == (1, False)
    gallery.entered(1)
    assert gallery.match(vector(0), set()) == (1, True)


def test_state_round_trip():
    before = Gallery()
    before.match(vector(0), set())
    before.match(vector(80), set())
    before.entered(2)
    after = Gallery()
    after.restore(json.loads(json.dumps(before.state())))
    assert after.match(vector(80), set()) == (2, True)
    assert after.match(vector(0), set()) == (1, False)
    assert after.match(vector(-80), set())[0] == 3


def test_empty_state_starts_from_one():
    gallery = Gallery()
    gallery.match(vector(0), set())
    gallery.restore({})
    assert gallery.match(vector(0), set()) == (1, False)


def test_state_never_contains_image():
    gallery = Gallery()
    gallery.match(vector(0), set())
    gallery.entered(1)

    def numbers_only(value):
        if isinstance(value, dict):
            return all(key.isidentifier() or key.isdigit() for key in value) and all(map(numbers_only, value.values()))
        if isinstance(value, list):
            return all(map(numbers_only, value))
        return type(value) in (int, float)

    state = gallery.state()
    assert numbers_only(state)
    assert len(state["people"]["1"]) == 8


class FakeEmbedder:
    """Cirinya ditentukan letak kotak, dan setiap pemakaian dihitung."""

    def __init__(self, looks):
        self.looks, self.calls = looks, 0

    def embed(self, image, boxes):
        self.calls += len(boxes)
        return np.array([vector(self.looks[round(box.x, 1)]) for box in boxes])


def seen(id, x=0.1, h=0.3, y=0.4):
    return Track(id, Box(x, y, 0.1, h, 0.9, id), None, False)


def play(identifier, first, steps, *tracks):
    for step in range(first, first + steps):
        result = identifier.assign(step * STEP, IMAGE, tracks)
    return [track.person for track in result]


def test_number_comes_after_five_frames():
    identifier = Identifier(FakeEmbedder({0.1: 0}), Gallery())
    assert play(identifier, 0, 4, seen(1)) == [None]
    assert play(identifier, 4, 1, seen(1)) == [1]


def test_new_track_gets_the_old_number():
    identifier = Identifier(FakeEmbedder({0.1: 0, 0.7: 5}), Gallery())
    play(identifier, 0, 5, seen(1))
    assert play(identifier, 5, 5, seen(2, x=0.7)) == [1]


def test_two_visible_people_in_same_clothes():
    identifier = Identifier(FakeEmbedder({0.1: 0, 0.7: 0}), Gallery())
    assert play(identifier, 0, 5, seen(1), seen(2, x=0.7)) == [1, 2]


def test_person_hidden_for_a_moment_keeps_the_number():
    """Orang 1 tidak terdeteksi tepat saat orang 2 dicocokkan."""
    identifier = Identifier(FakeEmbedder({0.1: 0, 0.7: 0}), Gallery())
    play(identifier, 0, 5, seen(1))
    play(identifier, 5, 4, seen(1), seen(2, x=0.7))
    assert play(identifier, 9, 1, seen(2, x=0.7)) == [2]
    assert play(identifier, 10, 1, seen(1), seen(2, x=0.7)) == [1, 2]


def test_one_number_is_never_on_two_tracks():
    identifier = Identifier(FakeEmbedder({0.1: 0, 0.7: 0}), Gallery())
    play(identifier, 0, 5, seen(1))
    assert play(identifier, 5, 5, seen(2, x=0.7)) == [1]
    # Pelacakan lama muncul lagi. Nomornya sudah dipakai, jadi orangnya dikenali dari awal.
    assert play(identifier, 10, 1, seen(1), seen(2, x=0.7)) == [None, 1]
    assert play(identifier, 11, 5, seen(1), seen(2, x=0.7)) == [2, 1]


def test_second_box_on_one_person_gets_no_number():
    embedder = FakeEmbedder({0.1: 0})
    identifier = Identifier(embedder, Gallery())
    assert play(identifier, 0, 5, seen(1)) == [1]
    # Kotak kedua hanya memuat badan bagian atas orang yang sama.
    assert play(identifier, 5, 10, seen(1), seen(2, h=0.2)) == [1, None]
    # Kotak yang utuh hilang, dan yang tersisa tetap orang yang sama.
    assert play(identifier, 15, 5, seen(2)) == [1]


@pytest.mark.parametrize("track", [seen(1, h=0.08), seen(1, x=0.0), seen(1, x=0.9), seen(1, y=0.7)])
def test_small_or_cut_box_is_not_used(track):
    embedder = FakeEmbedder({0.0: 0, 0.1: 0, 0.9: 0})
    assert play(Identifier(embedder, Gallery()), 0, 10, track) == [None]
    assert embedder.calls == 0


def test_known_person_is_looked_at_every_ten_seconds():
    embedder = FakeEmbedder({0.1: 0})
    identifier = Identifier(embedder, Gallery())
    play(identifier, 0, 5, seen(1))
    play(identifier, 5, 150, seen(1))
    assert embedder.calls == 5 + 3


def test_entering_makes_the_person_returning():
    identifier = Identifier(FakeEmbedder({0.1: 0}), Gallery())
    play(identifier, 0, 5, seen(1))
    identifier.learn([Crossing(1, 1, 0, "out", 1), Crossing(1, 1, 0, "in", None)])
    assert not identifier.assign(1000, IMAGE, [seen(1)])[0].returning
    identifier.learn([Crossing(1, 1, 0, "in", 1)])
    assert identifier.assign(1200, IMAGE, [seen(1)])[0].returning


def test_restore_forgets_visible_tracks():
    """Pada hari baru, nomor kemarin tidak menempel pada orang yang masih terlihat."""
    identifier = Identifier(FakeEmbedder({0.1: 0, 0.7: 80}), Gallery())
    play(identifier, 0, 5, seen(1), seen(2, x=0.7))
    identifier.restore({})
    assert play(identifier, 5, 1, seen(2, x=0.7)) == [None]
    assert play(identifier, 6, 4, seen(2, x=0.7)) == [1]


needs_model = pytest.mark.skipif(not MODEL.exists(), reason="models/osnet_x0_25.onnx belum ada, lihat tools/models/README.md")


@needs_model
def test_embedder_gives_unit_vectors():
    noise = np.random.default_rng(0).integers(0, 255, (720, 1280, 3), np.uint8)
    boxes = [Box(0.1, 0.1, 0.1, 0.5, 0.9), Box(0.5, 0.2, 0.05, 0.3, 0.9)]
    features = Embedder(MODEL).embed(noise, boxes)
    assert features.shape == (2, 512)
    assert np.linalg.norm(features, axis=1) == pytest.approx([1, 1], abs=1e-5)


@needs_model
def test_embedder_without_boxes():
    assert Embedder(MODEL).embed(IMAGE, []).shape == (0, 512)


def test_numbers_of_one_person_are_merged():
    gallery = Gallery(threshold=0.7, margin=0.05)
    gallery.match(vector(0), set())
    gallery.match(vector(10), {1})
    gallery.match(vector(80), set())
    gallery.separate(2, 3)
    number, _ = gallery.match(vector(5), set())
    assert len(gallery.state()["people"]) == 2
    assert gallery.current(1) == gallery.current(2) == number
    # Yang diketahui tentang nomor lama ikut pindah.
    assert gallery.state()["apart"] == [sorted((number, 3))]


def test_only_people_who_entered_are_remembered_all_day():
    embedder = FakeEmbedder({0.1: 0, 0.4: 60, 0.7: 120})
    identifier = Identifier(embedder, Gallery())
    play(identifier, 0, 5, seen(1), seen(2, x=0.4))
    identifier.learn([Crossing(1, 1, 0, "in", 1)])
    # Sebelas menit kemudian hanya orang ketiga yang terlihat.
    play(identifier, 3300, 5, seen(3, x=0.7))
    assert list(identifier.state()["people"]) == ["1", "3"]
    assert identifier.state()["apart"] == []


def test_visible_person_is_not_forgotten():
    identifier = Identifier(FakeEmbedder({0.1: 0}), Gallery())
    assert play(identifier, 0, 3600, seen(1)) == [1]
    assert list(identifier.state()["people"]) == ["1"]


def test_state_of_a_busy_day_is_quick():
    rng = np.random.default_rng(0)
    gallery = Gallery(threshold=0.99)
    gallery.restore({"next": 1001, "people": {str(n): rng.normal(size=512).tolist() for n in range(1, 1001)}})
    spent = []
    for _ in range(3):
        started = time.thread_time()
        gallery.state()
        spent.append(time.thread_time() - started)
    # Dipanggil dari thread deteksi. Di laptop sekitar 0,06 detik, dan 0,3 detik jika dibulatkan satu per satu.
    assert min(spent) < 0.15


def test_track_that_moved_to_someone_else_gets_another_number():
    embedder = FakeEmbedder({0.1: 0})
    identifier = Identifier(embedder, Gallery())
    play(identifier, 0, 5, seen(1))
    identifier.learn([Crossing(1, 1, 0, "in", 1)])
    embedder.looks[0.1] = 90
    assert play(identifier, 5, 100, seen(1)) == [2]
    assert not identifier.assign(105 * STEP, IMAGE, [seen(1)])[0].returning
    # Orang pertama bisa mendapat nomornya kembali.
    embedder.looks[0.7] = 0
    assert play(identifier, 106, 5, seen(1), seen(2, x=0.7)) == [2, 1]


def test_track_that_moved_to_a_known_person_gets_that_number():
    embedder = FakeEmbedder({0.1: 0, 0.7: 50})
    identifier = Identifier(embedder, Gallery())
    play(identifier, 0, 5, seen(1))
    play(identifier, 40, 5, seen(2, x=0.7))
    embedder.looks[0.1] = 50
    # Tidak terlalu berbeda dari orang 1, tetapi jelas orang 2.
    assert play(identifier, 80, 5, seen(3)) == [2]
    embedder.looks[0.1] = 0
    play(identifier, 120, 5, seen(4))
    embedder.looks[0.1] = 50
    assert play(identifier, 125, 100, seen(4)) == [2]


def test_other_pose_keeps_the_number():
    """Kemiripan 0,64: di bawah ambang, tetapi tidak mirip orang lain mana pun."""
    embedder = FakeEmbedder({0.1: 0})
    identifier = Identifier(embedder, Gallery())
    play(identifier, 0, 5, seen(1))
    embedder.looks[0.1] = 50
    assert play(identifier, 5, 200, seen(1)) == [1]


def test_new_day_keeps_only_visible_people():
    """Yang sedang mengantre lewat pergantian hari tidak boleh menjadi dua orang."""
    identifier = Identifier(FakeEmbedder({0.1: 0, 0.4: 60, 0.7: 120}), Gallery())
    play(identifier, 0, 5, seen(1), seen(2, x=0.7))
    identifier.learn([Crossing(1, 1, 0, "in", 1), Crossing(1, 2, 0, "in", 2)])
    play(identifier, 5, 1, seen(2, x=0.7))
    identifier.new_day()
    (track,) = identifier.assign(6 * STEP, IMAGE, [seen(2, x=0.7)])
    assert (track.person, track.returning) == (2, False)
    assert list(identifier.state()["people"]) == ["2"]
    assert play(identifier, 7, 5, seen(2, x=0.7), seen(3, x=0.4)) == [2, 3]
