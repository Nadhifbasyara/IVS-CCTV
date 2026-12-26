from pathlib import Path

import pytest

from ivs_engine.modules import Frame, ModuleRunner, Track, load_modules
from ivs_engine.packet import Box
from ivs_engine.records import CameraHourRow, Visit
from ivs_engine.work_area import AreaTracker, ZoneConfig

ROOT = Path(__file__).parent.parent / "modules"
SQUARE = ((0.4, 0.4), (0.6, 0.4), (0.6, 0.6), (0.4, 0.6))
YAML = 'name: {name}\nversion: "1"\ncontract: "{contract}"\ndescription: uji\nzones: [{zones}]\n'
# Mengembalikan satu catatan per zona, supaya terlihat zona mana yang diterima.
ECHO = """
from ivs_engine.records import Visit

class Analyzer:
    def __init__(self, zones): self.zones = zones
    def set_zones(self, zones): self.zones = zones
    def update(self, frame): return [Visit(z.id, 0, frame.t_ms, frame.t_ms, frame.t_ms, "open") for z in self.zones]
    def state(self): return {}
    def restore(self, state): pass
"""
FAILS = ECHO.replace("def update(self, frame): return", "def update(self, frame): raise RuntimeError('rusak')\n    def lama(self, frame): return")


def write(root, name, code=ECHO, zones="table", contract="2.0", yaml=YAML):
    folder = root / name
    folder.mkdir()
    (folder / "module.yaml").write_text(yaml.format(name=name, zones=zones, contract=contract))
    (folder / "analyzer.py").write_text(code)


def zone(id, kind="table", points=SQUARE):
    return ZoneConfig(id, kind, points, 10_000)


def frame(t_ms=0, *boxes):
    return Frame(t_ms, tuple(Track(i, box, None, False) for i, box in enumerate(boxes)))


def test_foot_is_bottom_centre():
    assert Track(1, Box(0.2, 0.3, 0.1, 0.4, 0.9), None, False).foot == pytest.approx((0.25, 0.7))


def test_loads_valid_and_skips_broken(tmp_path, caplog):
    write(tmp_path, "baik")
    write(tmp_path, "yaml_rusak", yaml="name: [")
    write(tmp_path, "yaml_kosong", yaml="")
    write(tmp_path, "impor_gagal", code="import tidak_ada")
    write(tmp_path, "salah_tulis", code="class")
    write(tmp_path, "tanpa_kelas", code="")
    write(tmp_path, "versi_lama", contract="1.1")
    write(tmp_path, "zona_asing", zones="kolam")
    (tmp_path / "__pycache__").mkdir()
    assert list(load_modules(tmp_path)) == ["baik"]
    for name in ("yaml_rusak", "yaml_kosong", "impor_gagal", "salah_tulis", "tanpa_kelas", "versi_lama", "zona_asing"):
        assert name in caplog.text


def test_module_can_import_its_own_files(tmp_path):
    write(tmp_path, "berpecah", code="from .bagian import Analyzer")
    (tmp_path / "berpecah" / "bagian.py").write_text(ECHO)
    assert load_modules(tmp_path)["berpecah"].analyzer([zone(1)]).update(frame())[0].zone_id == 1


def test_failing_module_does_not_stop_others(tmp_path, caplog):
    write(tmp_path, "a_rusak", code=FAILS)
    write(tmp_path, "b_baik")
    now = [0.0]
    runner = ModuleRunner(load_modules(tmp_path), ("a_rusak", "b_baik"), [zone(1)], clock=lambda: now[0])
    for second in range(120):
        now[0] = second
        assert [record.zone_id for record in runner.update(frame(second * 1000))] == [1]
    assert caplog.text.count("modul a_rusak gagal") == 2


@pytest.mark.parametrize("result", ["None", "['bukan catatan']"])
def test_wrong_result_is_a_failure(tmp_path, caplog, result):
    write(tmp_path, "aneh", code=ECHO.replace("def update(self, frame): return", f"def update(self, frame): return {result}\n    def lama(self, frame): return"))
    assert ModuleRunner(load_modules(tmp_path), ("aneh",), [zone(1)]).update(frame()) == []
    assert "modul aneh gagal" in caplog.text


def test_module_failing_to_start_is_retried_when_zones_change(tmp_path, caplog):
    code = ECHO.replace("def __init__(self, zones): self.zones = zones", "def __init__(self, zones): self.zones = [zones[0]]")
    write(tmp_path, "butuh_zona", code=code)
    write(tmp_path, "z_baik")
    runner = ModuleRunner(load_modules(tmp_path), ("butuh_zona", "z_baik"), [])
    assert runner.update(frame()) == []
    assert "modul butuh_zona gagal" in caplog.text
    runner.configure(("butuh_zona", "z_baik"), [zone(1)])
    assert len(runner.update(frame(1_000))) == 2


def test_disabled_module_is_not_called(tmp_path):
    write(tmp_path, "satu")
    write(tmp_path, "dua", zones="queue")
    runner = ModuleRunner(load_modules(tmp_path), ("satu",), [zone(1), zone(2, "queue")])
    assert [record.zone_id for record in runner.update(frame())] == [1]
    runner.configure(("dua",), [zone(1), zone(2, "queue")])
    assert [record.zone_id for record in runner.update(frame(1_000))] == [2]
    runner.configure((), [zone(1)])
    assert runner.update(frame(2_000)) == []


def test_enabled_but_missing_module_is_ignored(tmp_path):
    write(tmp_path, "satu")
    runner = ModuleRunner(load_modules(tmp_path), ("satu", "tidak_ada"), [zone(1)])
    assert len(runner.update(frame())) == 1


def test_module_gets_only_its_zones():
    seen = []

    class Spy:
        def __init__(self, zones):
            seen.append([z.id for z in zones])

        def set_zones(self, zones):
            seen.append([z.id for z in zones])

        def update(self, _frame):
            return []

    specs = load_modules(ROOT)
    object.__setattr__(specs["pegawai"], "analyzer", Spy)
    zones = [zone(1, "table"), zone(2, "work_area"), zone(3, "queue"), zone(4, "door", SQUARE[:2])]
    runner = ModuleRunner(specs, ("pegawai",), zones)
    runner.update(frame())
    runner.configure(("pegawai",), zones)
    runner.update(frame(1_000))
    runner.configure(("pegawai",), [*zones, zone(5, "work_area")])
    runner.update(frame(2_000))
    assert seen == [[2], [2, 5]]


def test_runner_fills_camera(tmp_path):
    code = ECHO.replace("from ivs_engine.records import Visit", "from ivs_engine.records import CameraHourRow").replace(
        "return [Visit(z.id, 0, frame.t_ms, frame.t_ms, frame.t_ms, \"open\") for z in self.zones]",
        'return [CameraHourRow(0, "uji", 1.0, (), 0)]',
    )
    write(tmp_path, "panas", code=code)
    runner = ModuleRunner(load_modules(tmp_path), ("panas",), [], camera_id=9)
    assert runner.update(frame()) == [CameraHourRow(0, "uji", 1.0, (), 0, camera_id=9)]


def test_pegawai_matches_work_area(caplog):
    person = Box(0.45, 0.2, 0.1, 0.3, 0.9)
    area = zone(7, "work_area")
    runner = ModuleRunner(load_modules(ROOT), ("pegawai",), [area])
    direct = AreaTracker()
    direct.apply({"cam-1": [area]})
    total = 0
    for second in [*range(0, 50), *range(70, 100)]:
        boxes = [person] if second < 20 or 40 < second < 80 else []
        expected = direct.update("cam-1", second * 1000, boxes)
        assert runner.update(frame(second * 1000, *boxes)) == expected
        total += len(expected)
    assert total > 50 and not caplog.records


def test_smallest_example_in_docs_runs(tmp_path):
    """Contoh di dokumen kontrak benar-benar bisa dijalankan."""
    docs = Path("/docs/kontrak-modul.md")
    if not docs.exists():
        pytest.skip("folder docs tidak dipasang")
    text = docs.read_text(encoding="utf-8")
    folder = tmp_path / "contoh"
    folder.mkdir()
    (folder / "module.yaml").write_text(text.split("```yaml\n")[1].split("```")[0])
    (folder / "analyzer.py").write_text(text.split("```python\n")[1].split("```")[0])
    runner = ModuleRunner(load_modules(tmp_path), ("contoh",), [zone(1)])
    (visit,) = runner.update(frame(0, Box(0.45, 0.2, 0.1, 0.3, 0.9)))
    assert isinstance(visit, Visit) and visit.zone_id == 1


def test_bad_values_are_blamed_on_the_module(tmp_path, caplog):
    """Nilai yang salah di catatan yang benar tidak boleh sampai ke Recorder, karena dipakai semua kamera."""
    write(tmp_path, "a_rusak", code=ECHO.replace("Visit(z.id, 0,", "Visit(z.id, None,"))
    write(tmp_path, "b_daftar", code=ECHO.replace("Visit(z.id, 0,", "Visit(z.id, [1],"))
    write(tmp_path, "c_baik")
    runner = ModuleRunner(load_modules(tmp_path), ("a_rusak", "b_daftar", "c_baik"), [zone(1)])
    assert [record.person for record in runner.update(frame())] == [0]
    assert "modul a_rusak gagal" in caplog.text and "modul b_daftar gagal" in caplog.text


def test_numpy_values_become_plain(tmp_path):
    code = ECHO.replace("Visit(z.id, 0,", "Visit(z.id, numpy.int64(3),")
    write(tmp_path, "hitung", code="import numpy\n" + code)
    (visit,) = ModuleRunner(load_modules(tmp_path), ("hitung",), [zone(1)]).update(frame())
    assert type(visit.person) is int and visit.person == 3


REMEMBERS = """
class Analyzer:
    def __init__(self, zones): self.count = 0
    def set_zones(self, zones): pass
    def update(self, frame):
        self.count += 1
        return []
    def state(self): return {"count": self.count}
    def restore(self, state): self.count = state["count"]
"""


def test_state_is_given_back_after_restart(tmp_path):
    write(tmp_path, "ingat", code=REMEMBERS)
    specs = load_modules(tmp_path)
    before = ModuleRunner(specs, ["ingat"], [])
    before.update(frame())
    before.update(frame())
    assert before.state() == {"ingat": {"count": 2}}

    after = ModuleRunner(specs, ["ingat"], [])
    assert after.names() == ("ingat",)
    after.restore(before.state())
    after.update(frame())
    assert after.state() == {"ingat": {"count": 3}}


def test_old_state_is_not_given_to_a_module_enabled_again(tmp_path):
    write(tmp_path, "ingat", code=REMEMBERS)
    runner = ModuleRunner(load_modules(tmp_path), ["ingat"], [])
    runner.restore({"ingat": {"count": 5}})
    runner.update(frame())
    runner.configure([], [])
    runner.update(frame())
    runner.configure(["ingat"], [])
    runner.update(frame())
    assert runner.state() == {"ingat": {"count": 1}}


def test_broken_state_does_not_stop_the_module(tmp_path, caplog):
    write(tmp_path, "ingat", code=REMEMBERS)
    write(tmp_path, "rusak", code=REMEMBERS.replace('return {"count": self.count}', "return [object()]"))
    runner = ModuleRunner(load_modules(tmp_path), ["ingat", "rusak"], [])
    runner.restore({"ingat": {"lain": 1}})
    runner.update(frame())
    assert runner.state() == {"ingat": {"count": 1}}
    assert "modul ingat gagal" in caplog.text and "modul rusak gagal" in caplog.text
