# Kontrak Modul Analitik 2.0

Modul analitik berisi aturan: masukannya posisi orang di setiap frame, keluarannya catatan untuk database. Modul tidak membuka video, tidak menjalankan deteksi, dan tidak menulis ke database. Karena itu, modul bisa dilepas atau diganti tanpa mengubah kode inti.

Dokumen v1.1 dari aplikasi lama tidak tersedia, jadi versi ini ditulis ulang.

## Letak

```
engine/modules/<nama>/
  module.yaml
  analyzer.py
```

Nama folder sama dengan `name`, dan hanya boleh berisi huruf kecil, angka, dan garis bawah. File lain di folder itu diimpor dengan titik di depan, misalnya `from .door import Door`.

Modul dimuat saat mesin dimulai. Modul baru juga perlu ditambahkan ke `MODULES` di `backend/app/models.py`, supaya bisa dinyalakan di pengaturan kamera.

## `module.yaml`

| Isian | Arti |
|---|---|
| `name` | Nama modul |
| `version` | Versi modul, bebas |
| `contract` | Harus `"2.0"` |
| `description` | Penjelasan singkat |
| `zones` | Jenis zona yang diterima: `door`, `table`, `queue`, `work_area` |

## `analyzer.py`

Harus berisi `class Analyzer` dengan lima fungsi:

| Fungsi | Dipanggil |
|---|---|
| `__init__(zones)` | Satu kali untuk setiap kamera. `zones` hanya berisi jenis yang diminta, dan boleh kosong |
| `set_zones(zones)` | Saat zona di kamera itu berubah. Zona yang titiknya sama sebaiknya meneruskan hitungannya |
| `update(frame)` | Setiap frame. Mengembalikan daftar catatan yang baru atau berubah, boleh kosong |
| `state()` | Mengembalikan ingatan modul berupa `dict` yang bisa dijadikan JSON |
| `restore(state)` | Mengembalikan ingatan setelah mesin dimulai ulang di hari yang sama |

Ingatan disimpan tiap 30 detik dan saat mesin berhenti, di tabel `module_states`, lalu dihapus setelah harinya berakhir di toko itu. `dict` kosong berarti tidak ada yang perlu diingat. `restore` dipanggil sebelum `update` pertama, atau di tengah jalan jika database sempat mati. Saat ini ingatan hanya dipakai saat mendeteksi orang sungguhan, bukan di mode data contoh. Isinya tidak boleh berupa gambar orang.

Satu `Analyzer` hanya dipanggil dari satu thread, jadi tidak perlu pengunci.

## Masukan

| Nama | Isi |
|---|---|
| `Frame.t_ms` | Waktu frame dalam milidetik (UTC). Bisa melompat jika kamera terputus |
| `Frame.tracks` | Orang yang terlihat di frame itu |
| `Track.id` | Nomor pelacakan. Bisa berganti walaupun orangnya sama |
| `Track.box` | Kotak `x, y, w, h` bernilai 0-1, dengan `x, y` di kiri atas |
| `Track.person` | Nomor dari Re-ID, atau `None` jika belum dikenali |
| `Track.returning` | Benar jika orang itu sudah pernah masuk lewat pintu hari ini, di kamera yang sama |
| `Track.foot` | Titik tengah bawah kotak, dipakai untuk menentukan posisi orang |
| `ZoneConfig` | `id`, `kind`, `points` (0-1), dan `empty_after_ms` |

## Keluaran

Semua waktu dalam milidetik. Catatan dengan kunci yang sama menimpa nilai lama, jadi modul selalu mengirim **nilai akhir**, bukan tambahannya.

| Catatan | Kunci | Isi |
|---|---|---|
| `Period` | zona, `started_ms` | Area kerja terisi atau kosong |
| `Visit` | zona, `started_ms`, `person` | Kunjungan di meja (`person` = 0) atau antrean |
| `Crossing` | zona, `at_ms`, `track_id` | Orang melewati garis pintu |
| `CameraHourRow` | kamera, `hour_ms`, `run` | Lama teramati, frame terakhir, dan heatmap satu jam. `camera_id` diisi oleh kode inti |

## Jika modul gagal

- Modul yang tidak bisa dimuat dilewati, dan alasannya ditulis di log.
- Modul yang melempar kesalahan saat berjalan kehilangan catatan dari frame itu saja. Hal yang sama berlaku jika isi catatannya bertipe salah, misalnya teks di tempat angka. Angka numpy diubah otomatis menjadi angka biasa. Modul lain dan video tetap berjalan. Lognya paling banyak satu baris per menit.

## Contoh terkecil

Mencatat setiap frame yang memuat orang di dalam meja. Contoh ini ikut dijalankan di `engine/tests/test_modules.py`.

```yaml
name: contoh
version: "1.0"
contract: "2.0"
description: Mencatat orang di dalam meja
zones: [table]
```

```python
from ivs_engine.records import Visit
from ivs_engine.work_area import inside


class Analyzer:
    def __init__(self, zones):
        self.zones = zones

    def set_zones(self, zones):
        self.zones = zones

    def update(self, frame):
        return [
            Visit(zone.id, 0, frame.t_ms, frame.t_ms, frame.t_ms, "done")
            for zone in self.zones
            if any(inside(zone.points, *track.foot) for track in frame.tracks)
        ]

    def state(self):
        return {}

    def restore(self, state):
        pass
```
