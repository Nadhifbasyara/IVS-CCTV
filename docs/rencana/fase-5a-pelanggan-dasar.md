# Fase 5A: Pelanggan Dasar - Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sistem mendeteksi orang sungguhan dari video, lalu menampilkan jumlah pengunjung, meja terisi, lama di meja, lama antre, dan heatmap di halaman Ringkasan dan Pelanggan.

**Architecture:** Mesin analitik menjalankan satu deteksi, pelacakan, dan Re-ID per kamera, lalu memberikan hasilnya ke modul `pelanggan` dan `pegawai`. Modul hanya berisi aturan dan mengembalikan catatan, yang ditulis `Recorder` langsung ke PostgreSQL seperti di Fase 4. Backend merangkum catatan itu untuk website.

**Tech Stack:** Sama dengan Fase 4. Tambahan di engine: `onnxruntime` (CPU, laptop), `trackers` (ByteTrack dari Roboflow, Apache 2.0), dan `python3-yaml`. Model: YOLO11 COCO dan OSNet x0_25 MSMT17, diekspor ke ONNX.

**Spec:** [`../rancangan-fase-5.md`](../rancangan-fase-5.md), bagian 3 (lama antre, lama di meja), 4 (pengunjung), 5, 6 (5A), dan 8. Juga [`../rancangan.md`](../rancangan.md) bagian 7, 8 (alert antrean), 9 (Ringkasan, Pelanggan), 10, dan 11.

## Global Constraints

Lihat [README](README.md#global-constraints) dan [Fase 4](fase-4-area-kerja-dan-alert.md#global-constraints). Khusus fase ini:

- Tidak ada model yang dilatih. Bobot disimpan di `models/`, tidak masuk git.
- Deteksi orang dijalankan satu kali per frame untuk semua modul.
- Pelacakan memakai ByteTrack di sisi Python, bukan `nvtracker`.
- Posisi orang adalah titik tengah bawah kotaknya, `(x + w/2, y + h)`.
- Meja terisi setelah ada orang menetap 30 detik, dihitung sejak orang itu masuk. Meja selesai setelah kosong 30 detik.
- Kamera terputus lebih dari 5 detik (`GAP_MS`) membuat pengukuran yang berjalan "tidak lengkap". Yang tidak lengkap tidak masuk rata-rata, tetapi jumlahnya ditampilkan.
- Waktu yang tidak teramati ditampilkan sebagai "tidak ada data", tidak pernah 0.
- Re-ID hanya mencocokkan di dalam satu kamera dan satu hari. Cirinya dihapus setelah hari berganti. Gambar orang tidak pernah disimpan atau dicatat di log.
- Sumber data: `sample` (orang buatan), `python` (deteksi di CPU atau Jalur A), `deepstream` (Jalur B). Hanya `sample` dan `marker` yang diberi label "Data contoh".
- Commit hanya lokal di branch `fase-5-analitik`, tanpa push dan tanpa baris `Co-Authored-By`.

## Keputusan yang perlu dicek Nadhif

Nilai di bawah dipakai kecuali kamu mengubahnya.

| Hal | Pilihan |
|---|---|
| Halaman pertama setelah login | Ringkasan, untuk semua peran. Halaman Pelanggan hanya untuk admin dan superadmin |
| Pengunjung | Orang yang melewati garis pintu ke arah masuk. Yang sudah masuk hari itu di kamera yang sama dicatat "kembali" dan tidak dihitung lagi |
| Pegawai ikut terhitung | Ya, sampai pelayan bisa dikenali di 5B. Halaman Pelanggan memberi tahu hal ini |
| Lama di meja | Per rombongan, bukan per orang. Dua rombongan yang berganti dalam kurang dari 30 detik tercatat sebagai satu. Sebaliknya, meja yang kosong lebih dari 30 detik lalu diduduki lagi oleh orang yang sama tercatat sebagai dua |
| Lama antre | Per orang. Yang berada di zona kurang dari 10 detik dianggap lewat. Hilang sampai 5 detik masih dianggap sama |
| Angka "rata-rata" | Memakai nilai tengah (median), supaya satu pelanggan yang sangat lama tidak menggeser hasil |
| Alert antrean | Batas per zona 2-50 orang (bawaan 5), muncul setelah sebanyak itu mengantre bersama selama 30 detik, hanya pada jam buka toko. Ikut terkirim ke Telegram |
| Heatmap | Grid 32×18, lama orang berada di tiap kotak, per kamera dan per hari |
| Modul per kamera | Admin bisa mematikan modul `pelanggan` atau `pegawai` di pengaturan kamera. Awalnya keduanya menyala |
| Format modul | Dokumen v1.1 dari aplikasi lama tidak ada, jadi ditulis ulang di `docs/kontrak-modul.md`, tetap `module.yaml` + `analyzer.py` dan bisa menyimpan ingatan |
| Laptop | YOLO11n, satu kamera, paling banyak 5 frame per detik. YOLO11m dan banyak kamera diuji di PC lab |
| Lisensi | YOLO11 dari Ultralytics berlisensi AGPL-3.0. Aman untuk TA dengan kode yang dibuka, tetapi perlu ditinjau lagi kalau dijual |

## Review Focus

1. **Orang berdiri tepat di garis pintu** dan kotaknya bergoyang: tidak menghasilkan banyak lintasan (Task 3).
2. **Mesin analitik dimulai ulang saat meja terisi**: catatan lama menjadi tidak lengkap, bukan terus "terisi", dan pengunjung hari itu tidak dihitung dari nol (Task 2 dan 5).
3. **Satu modul rusak**: modul lain dan video tetap berjalan (Task 2).
4. **Toko tanpa zona pintu, meja, atau antrean**: Ringkasan menjelaskan apa yang harus digambar, bukan menampilkan 0 (Task 6 dan 7).
5. **Hari berganti saat halaman terbuka, atau toko buka melewati tengah malam**: angka hari ini mengikuti zona waktu toko, dan kunjungan yang melewati pergantian hari masuk ke hari mulainya (Task 5 dan 6).

## Batas yang diterima

- Orang yang keluar lalu masuk dengan baju berbeda dihitung sebagai pengunjung baru. Dua orang berpakaian mirip bisa dianggap orang yang sama.
- Pengunjung yang masuk lewat dua kamera pintu berbeda dihitung dua kali.
- Kecepatan di laptop tidak mewakili kemampuan sistem dan tidak dipakai di bab 4.

## Struktur file

| File | Tanggung jawab |
|---|---|
| `engine/ivs_engine/modules.py` | Memuat modul, menjalankannya, dan menahan kesalahannya |
| `engine/modules/{pelanggan,pegawai}/` | `module.yaml` + `analyzer.py`, hanya aturan |
| `engine/ivs_engine/records.py` | Bentuk catatan dan SQL penyimpannya |
| `engine/ivs_engine/{detect,track,reid}.py` | Deteksi, pelacakan, dan pengenalan ulang |
| `engine/ivs_engine/replay.py` | Memproses file video tanpa layanan lain, untuk mengukur ketepatan |
| `tools/models/` | Mengunduh bobot dan mengekspornya ke ONNX |
| `backend/app/customers.py` | Merangkum catatan, tanpa HTTP |
| `backend/app/routes/{summary,customers}.py` | Endpoint |
| `web/src/pages/{SummaryPage,CustomersPage}.tsx` | Halaman |
| `web/src/customers/` | Grafik per jam dan heatmap |

---

### Task 1: Tabel dan pengaturan

**Files:**
- Create: `backend/migrations/versions/0004_pelanggan.py`
- Modify: `backend/app/{models,analytics_status}.py`, `backend/app/routes/{internal,zones,cameras}.py`, `backend/tests/{conftest,test_zones,test_cameras,test_analytics_status}.py`

**Interfaces:**
- Produces:
  - `DoorCrossing(id, zone_id, source, track_id, at, direction, person: int | None, returning: bool)`: `direction` = `in | out`, `UNIQUE (zone_id, at, track_id)`
  - `ZoneVisit(id, zone_id, source, person, started_at, until_at, observed_at, state)`: `state` = `open | done | incomplete`, `UNIQUE (zone_id, started_at, person)`. Untuk meja, `person = 0` karena dihitung per rombongan
  - `CameraHour(id, camera_id, source, hour, run, observed_seconds, cells: list[float])`: detik per kotak grid 32×18 (576 angka, baris demi baris), `UNIQUE (camera_id, hour, run)`. `run` membedakan setiap kali mesin dijalankan, supaya penulisan ulang tidak menggandakan hitungan
  - `ModuleState(camera_id, module, day: date, state: JSONB)`, kunci utama `(camera_id, module)`
  - Semua FK ke zona dan kamera memakai `ON DELETE CASCADE`
  - `Camera.modules: list[str]`, bawaan `["pelanggan", "pegawai"]`. `CameraOut` dan `CameraChanges` ikut memuatnya
  - `Zone.queue_limit: int`, bawaan 5
  - `AlertKind.queue_long`, `EndReason.normal`, dan indeks unik `uq_alerts_open_queue` pada `zone_id` untuk `ended_at IS NULL AND kind = 'queue_long'`
  - `Source` ditambah `"python"`, yang berstatus `live`
  - `GET /internal/cameras` → `[{path, rtsp_url, modules, timezone}]`; `GET /internal/zones` → semua jenis zona, `[{id, path, kind, points, empty_after_seconds}]`
  - Fixture `make_visit(zone, started_at, until_at, state="done", person=0, observed_at=None, source="sample")`, `make_crossing(zone, at, direction="in", returning=False, source="sample")`, `make_hour(camera, hour, observed_seconds=3600, cells=None, source="sample")`

- [ ] **Step 1:** Tulis tes:
  - `test_queue_limit`: 1 dan 51 dijawab 422, 2 dan 50 dijawab 200. Untuk `table` dijawab 422 "Pengaturan ini hanya untuk antrean".
  - `test_camera_modules`: `["pelanggan"]` dan `[]` diterima. `["lain"]` dijawab 422 "Modul tidak dikenal", dan nama ganda disatukan.
  - `test_internal_zones`: keempat jenis zona muncul beserta `kind`, tetapi tidak untuk kamera nonaktif.
  - `test_python_source_is_live`
  - `test_deleting_zone_deletes_visits`
- [ ] **Step 2:** `docker compose run --rm backend python -m pytest`. Expected: FAIL.
- [ ] **Step 3:** Implementasikan. Nilai enum baru ditambahkan dengan `ALTER TYPE ... ADD VALUE` di dalam `op.get_context().autocommit_block()`, sebelum indeks yang memakainya. PostgreSQL menolak nilai baru dipakai di transaksi yang sama.
- [ ] **Step 4:** Jalankan lagi. Expected: PASS, termasuk `test_models_match_migrations`.
- [ ] **Step 5:** Commit `feat: tabel dan pengaturan analitik pelanggan`.

### Task 2: Modul yang bisa dilepas

**Files:**
- Create: `engine/ivs_engine/{modules,records}.py`, `engine/modules/pegawai/{module.yaml,analyzer.py}`, `docs/kontrak-modul.md`, `engine/tests/{test_modules,test_records}.py`
- Modify: `engine/ivs_engine/{recorder,cameras,run_laptop,work_area}.py`, `engine/tests/{test_recorder,test_recorder_sql,test_cameras}.py`, `engine/Dockerfile` (`python3-yaml`)

**Interfaces:**
- Consumes: tabel dan endpoint internal Task 1.
- Produces:
  - `Track(id: int, box: Box, person: int | None, returning: bool)` dan `Frame(t_ms: int, tracks: tuple[Track, ...])`, frozen. `Track.foot -> tuple[float, float]`
  - `ZoneConfig` ditambah `kind: str`; `CameraConfig(path, rtsp_url, modules: tuple[str, ...], timezone: str)`
  - `Crossing`, `Visit`, `CameraHourRow` di `records.py`, dengan isian yang sama dengan tabelnya, waktu dalam milidetik. Bersama `Period`, keempatnya disebut `Record`. Setiap jenis punya `key` dan perintah `INSERT ... ON CONFLICT DO UPDATE` yang menulis nilai akhir, bukan menambah
  - `Recorder.put(records: Iterable[Record])`, dan `Recorder.close_stale(source: str)`: saat mesin dimulai, semua `ZoneVisit` yang masih `open` dari sumber itu menjadi `incomplete`
  - Kontrak modul: `class Analyzer` dengan `__init__(self, zones: Sequence[ZoneConfig])`, `set_zones(zones)`, `update(frame: Frame) -> list[Record]`, `state() -> dict`, dan `restore(state: dict) -> None`
  - `module.yaml`: `name`, `version`, `contract: "2.0"`, `description`, `zones` (jenis zona yang dipakai)
  - `load_modules(root: Path) -> dict[str, ModuleSpec]`, dan `ModuleRunner(specs, enabled, zones)` dengan `update(frame) -> list[Record]`

- [ ] **Step 1:** Tulis tes `test_modules.py`, dengan modul kecil yang dibuat di `tmp_path`:
  - `test_loads_valid_and_skips_broken`: YAML rusak, `analyzer.py` yang gagal diimpor, dan `contract` selain `2.0` dilewati dengan catatan di log. Modul lainnya tetap dimuat.
  - `test_failing_module_does_not_stop_others`: modul pertama melempar kesalahan di setiap frame. Catatan modul kedua tetap keluar, dan log ditulis paling banyak sekali per menit.
  - `test_disabled_module_is_not_called`, dan `test_enabled_but_missing_module_is_ignored` (`pelanggan` baru ada setelah Task 3).
  - `test_module_gets_only_its_zones`: `pegawai` hanya menerima `work_area`.
  - `test_pegawai_matches_work_area`: masukan yang sama menghasilkan periode yang sama dengan `AreaTracker` langsung.
- [ ] **Step 2:** Tulis tes `test_records.py` dan tambah `test_recorder_sql.py`, pada PostgreSQL asli dengan tabel sementara:
  - `test_same_record_twice_is_one_row`, untuk setiap jenis catatan.
  - `test_later_values_win`: `state` berubah dari `open` ke `done`, dan `returning` dari `false` ke `true`.
  - `test_close_stale_only_own_source`
- [ ] **Step 3:** Jalankan `docker compose run --rm engine python3 -m pytest`. Expected: FAIL.
- [ ] **Step 4:** Implementasikan. Setiap kamera punya `ModuleRunner` sendiri, jadi modul tidak perlu aman terhadap thread. Tulis `docs/kontrak-modul.md`: bentuk masukan, keluaran, `state`, dan contoh modul terkecil yang bisa dijalankan.
- [ ] **Step 5:** Jalankan lagi, lalu `npx playwright test alerts staff --workers=1` setelah engine dimulai ulang. Expected: PASS, area kerja tetap berfungsi seperti di Fase 4.
- [ ] **Step 6:** Commit `feat: modul analitik yang bisa dilepas`.

### Task 3: Aturan modul pelanggan

**Files:**
- Create: `engine/modules/pelanggan/{module.yaml,analyzer.py,door.py,visits.py,heatmap.py}`, `engine/tests/{test_door,test_visits,test_heatmap}.py`
- Modify: `engine/ivs_engine/{sample,run_laptop}.py`, `engine/tests/test_sample.py`

**Interfaces:**
- Consumes: `Frame`, `Track`, `Crossing`, `Visit`, `CameraHourRow`, `inside`, `GAP_MS`.
- Produces:
  - `Door(zone: ZoneConfig).update(frame) -> list[Crossing]`
  - `TableVisits(zone).update(frame) -> list[Visit]`, dengan `SETTLE_MS = 30_000` dan `LEAVE_MS = 30_000`
  - `QueueVisits(zone).update(frame) -> list[Visit]`, dengan `MIN_QUEUE_MS = 10_000` dan `LOST_MS = 5_000`
  - `Heatmap(run: str).update(frame) -> list[CameraHourRow]`
  - `sample_tracks(path: str, t_ms: int) -> tuple[Track, ...]`, menggantikan `sample_boxes`

Aturan:

| Bagian | Aturan |
|---|---|
| Pintu | Setiap orang punya sisi terakhir yang pasti, yaitu saat kakinya berjarak lebih dari 0,01 dari garis. Lintasan dicatat jika sisi pastinya berubah dan jalur antara kedua titik itu memotong garis pintu. Ke sisi kanan arah garis berarti `in` |
| Meja | Dihitung per zona, bukan per ID, jadi ID yang berganti tidak memutus. "Menetap" berarti zona tidak kosong selama 30 detik dengan jeda paling lama 5 detik. `until_at` adalah saat orang terakhir terlihat |
| Antrean | `person` memakai nomor Re-ID jika ada, atau ID pelacakan yang dibuat negatif. Orang yang mendapat nomor di tengah antre melanjutkan catatan lamanya |
| Heatmap | Yang ditambahkan ke kotak adalah selang waktu sejak frame sebelumnya, paling banyak 1 detik. Jadi hasilnya tidak bergantung pada FPS |
| Celah lebih dari `GAP_MS` | Kunjungan yang terbuka menjadi `incomplete` di `until_at` terakhir. Sisi pintu dilupakan |

- [ ] **Step 1:** Tulis tes pintu:

```python
@pytest.mark.parametrize("path, expected", [
    ([(0.3, 0.5), (0.7, 0.5)], ["out"]),           # garis dari atas ke bawah di x=0.5: sisi kanan arahnya adalah kiri layar
    ([(0.7, 0.5), (0.3, 0.5)], ["in"]),
    ([(0.3, 0.95), (0.7, 0.95)], []),              # melewati perpanjangan garis, bukan garisnya
    ([(0.3, 0.5), (0.495, 0.5), (0.505, 0.5), (0.495, 0.5), (0.3, 0.5)], []),  # bergoyang di garis lalu mundur
    ([(0.3, 0.5), (0.505, 0.5), (0.495, 0.5), (0.505, 0.5), (0.7, 0.5)], ["out"]),
])
def test_door_from_top_to_bottom(path, expected): ...  # garis (0.5, 0.2)-(0.5, 0.8)
```

- [ ] **Step 2:** Tulis tes kunjungan dan heatmap:
  - `test_table_counts_from_first_seen`: duduk pada detik 100, catatan pertama keluar pada detik 130 dengan `started_at` = 100.
  - `test_passer_by_is_not_a_visit`: 29 detik di zona meja, tanpa catatan.
  - `test_table_survives_id_change`, dan `test_table_ends_after_30_seconds_empty`: kosong 29 detik masih satu kunjungan, 30 detik selesai. `until_at` adalah saat orang terakhir terlihat, bukan 30 detik sesudahnya.
  - `test_two_people_in_queue_are_two_visits`, `test_queue_under_10_seconds_ignored`, `test_queue_continues_when_person_known`.
  - `test_gap_makes_incomplete`: untuk meja dan antrean. Setelah celah, pengukuran baru mulai dari nol.
  - `test_heatmap_same_at_5_and_15_fps`: selisih jumlah detiknya paling banyak 2%.
  - `test_heatmap_hour_boundary`: detik dibagi ke jam yang benar.
- [ ] **Step 3:** Jalankan. Expected: FAIL.
- [ ] **Step 4:** Implementasikan. Pada mode contoh, orang 1 sampai 3 tidak berubah, karena tes Fase 4 bergantung padanya. Ditambah orang 4 dengan siklus 120 detik: berjalan dari `x` 0,05 ke 0,9 (detik 0-20), berdiri (20-60), lalu kembali dan hilang (60-80), dengan kaki di `y` 0,95. Nomor orangnya berganti tiap dua siklus, jadi setiap kunjungan kedua adalah "kembali".
- [ ] **Step 5:** Jalankan lagi. Expected: PASS. Sesuaikan tes Chrome yang menghitung jumlah orang contoh.
- [ ] **Step 6:** Commit `feat: aturan pengunjung, meja, antrean, dan heatmap`.

### Task 4: Deteksi dan pelacakan orang sungguhan

**Files:**
- Create: `tools/models/{Dockerfile,export.py,README.md}`, `engine/ivs_engine/{detect,track,replay}.py`, `engine/tests/{test_detect,test_track,test_replay}.py`
- Modify: `engine/Dockerfile`, `engine/ivs_engine/run_laptop.py`, `compose.yaml` (`./models:/models:ro`, `DETECT_CAMERA`, `MODEL_SIZE`), `.env.example`, `.gitignore`, `web/src/live/{sync.ts,overlay.ts,useCameraCount.ts}`

**Interfaces:**
- Produces:
  - `models/yolo11n.onnx`, `models/yolo11m.onnx` (640×640, keluaran mentah `[1, 84, 8400]`), dan `models/osnet_x0_25.onnx` (256×128)
  - `Detector(model_path: Path)` dengan `detect(image: np.ndarray) -> list[Box]`: hanya kelas orang, keyakinan minimal 0,1, NMS IoU 0,7. Nilai rendah dibiarkan karena ByteTrack memakainya
  - `PersonTracker(fps: float)` dengan `update(t_ms: int, boxes: list[Box]) -> list[Track]`, dibuat ulang setelah celah lebih dari `GAP_MS`. Nomornya tidak pernah dipakai ulang selama mesin berjalan
  - `ENGINE_MODE=detect` dengan sumber `python`: hanya kamera `DETECT_CAMERA`, frame diproses paling banyak 5 per detik, dan frame yang tertinggal dilewati
  - `python3 -m ivs_engine.replay VIDEO --zones zones.json [--out hasil.jsonl]`: waktu dihitung dari posisi di video, mulai dari nol

- [ ] **Step 1:** Periksa pustaka lebih dulu: pasang `onnxruntime` dan `trackers` dalam venv `--system-site-packages` di image engine, lalu jalankan `import gi, numpy, onnxruntime, trackers`. Expected: berhasil, dan versi yang terpasang dikunci. Jika `trackers` membawa `torch` atau bentrok dengan `gi`, tulis ByteTrack sendiri di `track.py` dengan `scipy.optimize.linear_sum_assignment`, dengan antarmuka yang sama. Catat keputusannya.
- [ ] **Step 2:** Tulis `tools/models` dan ekspor ketiga model. `README.md` menuliskan asal, versi, lisensi, dan SHA-256 bobotnya. Expected: ukuran masukan dan keluaran sesuai Interfaces. Panjang ciri OSNet dicatat dari modelnya, tidak diasumsikan.
- [ ] **Step 3:** Tulis tes. Yang memerlukan model dilewati dengan alasan yang jelas jika filenya tidak ada:
  - `test_letterbox_round_trip`: kotak pada gambar 1280×720 dan 640×480 kembali ke posisi asalnya, selisih paling banyak 1 piksel.
  - `test_nms_keeps_neighbours`: dua orang berdekatan dengan IoU 0,5 tetap dua, dan kotak ganda dengan IoU 0,9 menjadi satu.
  - `test_only_people`: kelas lain dengan keyakinan tinggi dibuang.
  - `test_detects_people_in_resto1`: frame detik ke-5 `resto1.mp4` menghasilkan sedikitnya 4 orang dengan keyakinan 0,4.
  - `test_track_keeps_id_through_short_miss`: hilang 3 frame pada 5 FPS, ID tetap sama.
  - `test_track_ids_not_reused_after_gap`
  - `test_replay_uses_video_time`: hasilnya sama walaupun diproses lebih lambat.
- [ ] **Step 4:** Jalankan. Expected: FAIL. Implementasikan, lalu jalankan lagi. Expected: PASS.
- [ ] **Step 5:** Di web, `source` ditambah `'python'`, dan label contoh hanya untuk `sample` dan `marker`. Jalankan `npm test`. Expected: PASS.
- [ ] **Step 6:** Jalankan `ENGINE_MODE=detect` selama 3 menit untuk kamera Area Makan. Expected: kotak menempel pada orang di Live. Catat FPS, waktu deteksi, dan pemakaian CPU. Kembalikan ke `sample` sesudahnya.
- [ ] **Step 7:** Commit `feat: deteksi dan pelacakan orang`.

### Task 5: Mengenali pengunjung yang kembali

**Files:**
- Create: `engine/ivs_engine/{reid,states}.py`, `engine/tests/{test_reid,test_states}.py`, `backend/app/customers.py` (baru berisi `purge_states`), `backend/tests/test_customers.py`
- Modify: `engine/ivs_engine/{run_laptop,replay}.py`, `backend/app/main.py`

**Interfaces:**
- Consumes: `models/osnet_x0_25.onnx`, `ModuleState`, `CameraConfig.timezone`, kontrak `state` dan `restore`.
- Produces:
  - `Embedder(model_path).embed(image, boxes: Sequence[Box]) -> np.ndarray`, satu baris per orang dengan panjang vektor 1
  - `Gallery(threshold: float = 0.7, margin: float = 0.05)` dengan `match(vector, visible: set[int]) -> tuple[int, bool]` (nomor orang, kembali atau tidak), `state()`, dan `restore()`
  - `Identifier(embedder, gallery).assign(image, tracks) -> list[Track]`
  - `StateStore(connect)` dengan `load(camera, module, day) -> dict | None` dan `save(...)`, tiap 30 detik dan saat mesin berhenti
  - `purge_states(db, now)`: menghapus state yang `day`-nya sudah lewat menurut zona waktu tokonya

Aturan:

- Ciri diambil saat orang sudah terlihat di 5 frame, dari kotak yang tingginya minimal 64 piksel dan tidak terpotong tepi gambar. Rata-rata 5 ciri dipakai untuk mencocokkan, lalu diperbarui paling sering tiap 10 detik.
- Yang dianggap sama harus melewati `threshold`, dan unggul minimal `margin` dari calon kedua. Selain itu orangnya mendapat nomor baru.
- Orang yang sedang terlihat tidak bisa dicocokkan dengan orang lain.
- Lintasan pintu ditulis saat itu juga, lalu dilengkapi setelah nomor orangnya diketahui.
- `returning` bernilai benar jika orang itu sudah pernah `in` hari itu di kamera yang sama.

- [ ] **Step 1:** Tulis tes dengan vektor buatan:
  - `test_same_vector_returns_same_person`, `test_below_threshold_is_new`, `test_two_similar_candidates_is_new`.
  - `test_visible_person_is_not_matched`: dua orang berbaju sama yang terlihat bersamaan mendapat dua nomor.
  - `test_state_round_trip`: setelah `restore`, orang yang sama dikenali dan nomornya tidak dipakai ulang.
  - `test_new_day_starts_empty`: pergantian hari menurut `Asia/Jakarta`, bukan UTC.
  - `test_crossing_completed_later`: baris yang sama mendapat `person` dan `returning`.
  - `test_state_never_contains_image`: isi state hanya angka dan nomor.
  - Backend, `test_purge_states`: state kemarin dihapus dan hari ini tetap ada, untuk toko di Jakarta dan Jayapura pada saat yang sama.
- [ ] **Step 2:** Jalankan. Expected: FAIL. Implementasikan. `purge_states` dijalankan backend tiap 10 menit, karena mesin analitik bisa sedang mati.
- [ ] **Step 3:** Jalankan lagi. Expected: PASS.
- [ ] **Step 4:** Ukur kemiripan pada `resto1.mp4`: sebaran nilai antara potongan orang yang sama dan orang berbeda. Setel `threshold` dari hasil itu dan catat angkanya. Video ini pendek, jadi nilainya ditandai sementara.
- [ ] **Step 5:** Commit `feat: kenali pengunjung yang kembali`.

### Task 6: Rangkuman dan alert antrean di backend

**Files:**
- Create: `backend/app/routes/{summary,customers}.py`, `backend/tests/test_summary.py`
- Modify: `backend/app/{customers,alerts,main,telegram}.py`, `backend/tests/{test_customers,test_alerts,test_telegram,test_routes_guarded}.py`

**Interfaces:**
- Consumes: tabel Task 1, `is_fresh`, `duty_on`, `duty_at`, `queue_messages`.
- Produces:
  - `GET /api/stores/{id}/summary` (semua peran) → `{visitors: int | null, tables: {occupied, total, unknown}, queue: {people: int | null, zones: int}, areas: {empty, total, unknown}, hours: Hour[], sample, missing: ('door' | 'table' | 'queue' | 'work_area')[]}`. `null` berarti tidak ada zonanya atau tidak ada data
  - `Hour` = `{starts_at, visitors: int | null, returning: int | null}`; `null` jika jam itu tidak teramati
  - `GET /api/stores/{id}/customers?day=YYYY-MM-DD` (admin ke atas) → `{starts_at, ends_at, hours, out: int, tables: [{zone_id, name, visits, occupied_seconds, median_seconds, incomplete}], queues: [{zone_id, name, people, median_seconds, max_seconds, incomplete}], sample}`
  - `GET /api/cameras/{id}/heatmap?day=YYYY-MM-DD` (admin ke atas) → `{columns: 32, rows: 18, seconds: number[576], observed_seconds, sample}`
  - `check_queues(db, now, *, notify=True)`, dipanggil bersama `check_areas`

Aturan:

- Kunjungan `open` yang `observed_at`-nya lebih dari 10 detik lalu diperlakukan sebagai tidak lengkap.
- Kunjungan masuk ke hari mulainya, menurut jam buka toko. Tanpa jam buka, dari tengah malam ke tengah malam.
- Jika satu hari berisi `sample` dan sumber asli, hanya sumber asli yang dihitung, supaya data contoh tidak tercampur.
- Alert antrean dibuka jika sedikitnya `queue_limit` orang sudah mengantre 30 detik atau lebih. `started_at` adalah saat orang yang melengkapi batas itu datang. Alert ditutup `normal` ketika jumlahnya di bawah batas selama 30 detik, `unknown` jika datanya tidak segar, dan `off_duty` setelah toko tutup.
- Teks Telegram: "[Toko A] Antrean Kasir 6 orang, sejak 14.02" dan "[Toko A] Antrean Kasir kembali normal setelah 7 menit".

- [ ] **Step 1:** Tulis tes:
  - `test_no_door_is_null_not_zero`, dan `test_door_without_visitors_is_zero`: jam teramati tanpa lintasan bernilai 0, jam tidak teramati bernilai `null`.
  - `test_returning_not_counted`: 3 masuk, 1 di antaranya kembali, hasilnya 2 pengunjung.
  - `test_table_median_skips_incomplete`: 10, 20, dan 60 menit ditambah satu yang tidak lengkap, hasilnya 20 menit dan `incomplete` 1.
  - `test_stale_open_visit_is_unknown`: meja masuk `unknown`, bukan `occupied`.
  - `test_visit_over_midnight_belongs_to_start_day`, untuk toko yang buka 17.00-02.00.
  - `test_real_data_hides_sample`
  - `test_heatmap_sums_runs`
  - `test_queue_alert`: 5 orang selama 29 detik tanpa alert, 30 detik satu alert. Satu orang pergi lalu orang lain datang 10 detik kemudian, alertnya tetap satu. Di bawah batas 30 detik, ditutup `normal`. Data berhenti, ditutup `unknown`.
  - `test_roles`: pegawai 200 untuk ringkasan, 403 untuk pelanggan dan heatmap. Admin toko lain 404 untuk ketiganya.
- [ ] **Step 2:** Jalankan. Expected: FAIL. Implementasikan, lalu jalankan lagi. Expected: PASS, dan batas `checked` di `test_routes_guarded.py` dinaikkan 3.
- [ ] **Step 3:** Commit `feat: rangkuman pelanggan dan alert antrean`.

### Task 7: Halaman Ringkasan dan Pelanggan

**Files:**
- Create: `web/src/pages/{SummaryPage,CustomersPage}.tsx`, `web/src/customers/{HourChart.tsx,Heatmap.tsx,heat.ts,heat.test.ts}`, `web/src/components/DayPicker.tsx`, `web/e2e/{summary,customers}.spec.ts`
- Modify: `web/src/{App.tsx,index.css}`, `web/src/api/types.ts`, `web/src/alerts/{text.ts,text.test.ts}`, `web/src/layout/AppLayout.tsx`, `web/src/pages/{StaffPage,CamerasPage,ZonesPage,AlertsPage}.tsx`, `web/e2e/login.spec.ts`

**Interfaces:**
- Consumes: ketiga endpoint Task 6, `captureFrame`, `duration`, alert terbuka dari `AppLayout`.
- Produces: `heatColors(seconds: number[], columns, rows) -> ImageData`: kotak tanpa orang tembus pandang, dan skalanya relatif terhadap persentil ke-98 supaya satu titik ramai tidak menutupi lainnya

- [ ] **Step 1:** Baca skill `dataviz` sebelum membuat grafik. Tulis `heat.test.ts` dan tambahan `text.test.ts` untuk kalimat antrean. Jalankan. Expected: FAIL.
- [ ] **Step 2:** Tulis tes Chrome dengan jawaban API dipalsukan:
  - `summary.spec.ts`: empat angka tampil. Tanpa zona pintu tampil "Belum ada zona pintu" dengan tautan ke halaman Kamera untuk admin, tanpa tautan untuk pegawai. Jam tanpa data digambar berbeda dari jam bernilai 0. Setelah login, halaman ini yang terbuka.
  - `customers.spec.ts`: nilai tengah dan jumlah yang tidak lengkap tampil. Hari tanpa data menampilkan "Belum ada data". Kamera mati saat heatmap dibuka: heatmap tetap tampil di atas latar polos, dengan penjelasan. Pegawai tidak bisa membuka halamannya.
- [ ] **Step 3:** Implementasikan:

```
 Ringkasan                                       Jumat, 25 Des
┌ Pengunjung ┐ ┌ Meja terisi ┐ ┌ Antrean ┐ ┌ Area kosong ┐
│    128     │ │    3 / 4    │ │ 2 orang │ │  1 dari 1   │
└────────────┘ └─────────────┘ └─────────┘ └─────────────┘
 Perlu ditindaklanjuti
 ! Kasir kosong 6 menit, sejak 14.02          [Lihat kamera]
 Pengunjung per jam  ▁▂▅█▆▃▂

 Pelanggan                          [<] Jumat, 25 Des 2026 [>]
 Meja     Rombongan   Lama di meja   Terisi
 Meja 1       6         42 menit     4 jam 10 menit
 Antrean      Orang   Lama antre     Terlama
 Kasir         31        3 menit     11 menit
 Heatmap  [Area Makan v]
```

  - "Perlu ditindaklanjuti" memakai alert terbuka yang sudah diambil `AppLayout`. Tanpa alert tertulis "Tidak ada yang perlu ditindaklanjuti".
  - Kalau `sample` bernilai benar, label "Data contoh" tampil. Halaman Pelanggan juga menulis "Pegawai yang lewat pintu atau meja ikut terhitung".
  - Grafik dan heatmap punya padanan teks untuk pembaca layar.
  - Pengaturan antrean ada di halaman Zona, dan pilihan modul di formulir kamera. Mematikan modul menjelaskan data apa yang berhenti dicatat.
  - Pemilih hari dari `StaffPage` dipindah ke `DayPicker` dan dipakai bersama.
- [ ] **Step 4:** Jalankan `npm test`, `npm run lint`, `npm run build`, dan `npx playwright test summary customers staff login alerts`. Expected: PASS. Periksa tangkapan layar pada 1280×720 dan 390×844.
- [ ] **Step 5:** Commit `feat: halaman ringkasan dan pelanggan`.

### Task 8: Uji akhir, ketepatan, dan dokumen

**Files:**
- Create: `docs/hasil/fase-5a-pelanggan.md`, `docs/hasil/gambar/fase-5a-{ringkasan,pelanggan,deteksi}.png`
- Modify: `web/e2e/access.spec.ts`, `docs/hasil/fase-2-hak-akses.md`, `docs/rencana/README.md`, `README.md`

- [ ] **Step 1:** Tambah tiga endpoint baru ke `access.spec.ts`. Jalankan semua tes sekali. Expected: PASS. Bagian yang tidak saling mengganggu dijalankan bersamaan, sedangkan `reconnect`, `measure-sync`, dan tes yang menghentikan mesin dijalankan sendiri.
- [ ] **Step 2:** Skenario dengan data contoh dan layanan asli: pasang zona pintu, meja, dan antrean sementara di Kamera Uji, jalankan 8 menit, lalu bandingkan dengan jadwal orang buatan. Expected: setiap waktu meleset paling banyak 1 detik. Mulai ulang engine di tengahnya dan pastikan kunjungan yang terbuka menjadi tidak lengkap. Hapus zona sementaranya.
- [ ] **Step 3:** Ketepatan pada video asli: jalankan `replay` dengan YOLO11n pada `resto1.mp4`. Nadhif mencatat manual jumlah orang pada 20 waktu yang ditentukan, serta kapan tiap meja terisi dan ditinggalkan, **sebelum** melihat hasil sistem. Catat selisihnya apa adanya, bersama jumlah ID yang berganti. Jika catatan manualnya belum ada, tulis "belum diuji".
- [ ] **Step 4:** Tulis dokumen hasil. Yang diukur di laptop diberi keterangan bahwa itu bukan hasil PC lab. Tambahkan cara mengekspor model dan `ENGINE_MODE=detect` ke `README.md`, dan pecah baris Fase 5 di `docs/rencana/README.md` menjadi 5A, 5B, dan 5C.
- [ ] **Step 5:** Commit `docs: hasil fase 5a`.

## Di luar fase ini

- Mengenali pelayan, tunggu pelayan, dan tunggu pesanan (5B).
- Shift, produktivitas per tim, dan per orang (5C). Re-ID pegawai memakai `reid.py` dari Task 5.
- DeepStream dan kecepatan sebenarnya: sisa Fase 1, begitu PC lab bisa dipakai.
