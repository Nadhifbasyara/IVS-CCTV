# Fase 3: Live dan Zona - Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Admin menggambar pintu, meja, antrean, dan area kerja di atas gambar kamera, lalu semua pengguna toko melihatnya di Live dan bisa mematikan kotak atau zona.

**Architecture:** Zona disimpan di PostgreSQL sebagai titik bernilai 0-1 dan diperiksa bentuknya di backend. Browser mengambil satu frame dari video WebRTC sebagai gambar diam untuk menggambar, jadi tidak ada gambar yang disimpan di server. Satu komponen SVG menampilkan zona di Live dan di halaman menggambar.

**Tech Stack:** Sama dengan Fase 2, tanpa pustaka baru.

**Spec:** [`../rancangan.md`](../rancangan.md), bagian 7, 9 (Live dan Pengaturan), 10, dan 12.

## Global Constraints

Lihat [README](README.md#global-constraints) dan [Fase 2](fase-2-fondasi.md#global-constraints), termasuk aturan 401/403/404 dan bentuk pesan error. Khusus fase ini:

- Koordinat titik bernilai 0-1 terhadap gambar video, bukan terhadap kotak layar. Dibulatkan 4 angka di belakang koma oleh browser.
- Pintu tepat 2 titik. Meja, antrean, dan area kerja 3-20 titik.
- **Arah pintu:** dari titik pertama ke titik kedua, sisi **kanan** adalah "masuk". Untuk titik `p`, masuk jika `(bx-ax)*(py-ay) - (by-ay)*(px-ax) > 0`, dengan `y` ke bawah.
- Tidak ada angka atau status zona yang ditampilkan di fase ini, karena belum dihitung.
- Commit hanya lokal di branch `fase-3-zona`, tanpa push dan tanpa baris `Co-Authored-By`.

## Keputusan yang perlu dicek Nadhif

Nilai di bawah dipakai kecuali kamu mengubahnya.

| Hal | Pilihan |
|---|---|
| Nama zona | Unik per toko, bukan per kamera, karena alert hanya menyebut namanya: "[Toko A] Kasir kosong 5 menit" |
| Jenis zona | Tidak bisa diganti setelah dibuat. Hapus lalu gambar lagi |
| Zona bertumpuk | Boleh. Satu orang bisa dihitung di dua zona |
| Cara menggambar | Klik tiap sudut, klik titik pertama atau "Selesai" untuk menutup. Titik lalu bisa digeser dengan mouse, sentuhan, atau tombol panah |
| Gambar latar | Satu frame saat halaman dibuka, dengan tombol "Ambil ulang gambar" |
| Tombol di Live | "Kotak" dan "Zona", awalnya menyala, pilihannya diingat per browser |
| Nama zona di Live | Hanya saat satu kamera diperbesar. Di grid cukup garisnya |
| Hapus kamera | Zonanya ikut terhapus, dan dialognya memberi tahu |

## Review Focus

1. **Kamera bukan 16:9** (misalnya 4:3): zona dan kotak orang tetap menempel pada gambar, bukan melebar ke bagian hitam. Kanvas kotak saat ini direntangkan memenuhi panggung, jadi ini diperbaiki di Task 2.
2. **Bentuk yang tidak masuk akal** (garis saling silang, semua titik di satu tempat, klik ganda): ditolak dengan kalimat yang bisa ditindaklanjuti, dan gambar pengguna tidak hilang (Task 1 dan 3).
3. **Kamera terputus saat halaman zona dibuka**: zona lama tetap terlihat di daftar dan bisa diganti namanya atau dihapus, tetapi menggambar dimatikan dengan penjelasan (Task 3).
4. **Superadmin mengganti toko saat menggambar**: halaman memberi tahu kamera itu tidak ada di toko tersebut, dan zona tidak tersimpan ke toko yang salah (Task 3).
5. **Kotak dimatikan di Live**: jumlah orang tetap dihitung (Task 2).

## Batas yang diterima

- Memulai gambar baru memerlukan mouse atau sentuhan. Keyboard hanya bisa menggeser titik yang sudah ada.
- Jika kamera fisiknya bergeser, zona tidak ikut. Admin menggambarnya lagi.
- Dua admin yang mengubah zona yang sama: simpanan terakhir yang berlaku.

## Struktur file

| File | Tanggung jawab |
|---|---|
| `backend/app/zones.py` | Aturan bentuk zona, tanpa database |
| `backend/app/routes/zones.py` | Endpoint zona |
| `backend/migrations/versions/0002_zona.py` | Tabel `zones` |
| `web/src/zones/ZoneLayer.tsx` | Menggambar zona sebagai SVG, dipakai Live dan halaman zona |
| `web/src/zones/draft.ts` | Perubahan gambar yang sedang dibuat, tanpa React |
| `web/src/live/still.ts` | Mengambil satu frame dari kamera |
| `web/src/pages/ZonesPage.tsx` | Halaman menggambar zona |

---

### Task 1: Zona di backend

**Files:**
- Create: `backend/app/zones.py`, `backend/app/routes/zones.py`, `backend/migrations/versions/0002_zona.py`, `backend/tests/test_zones.py`
- Modify: `backend/app/{models,access,fields,main,cli}.py`, `backend/tests/{conftest,test_routes_guarded,test_seed}.py`

**Interfaces:**
- Consumes: `check_store`, `get_store`, `get_camera`, `commit_unique`, `Name`.
- Produces:
  - `ZoneKind` = `door | table | queue | work_area`
  - `Zone(id, store_id, camera_id, name, kind, points, created_at)`: `points` JSONB, `camera_id` dengan `ON DELETE CASCADE`, `UNIQUE (store_id, name)`. `store_id` selalu disalin dari kamera
  - `check_shape(kind: ZoneKind, points: list[tuple[float, float]]) -> None`, melempar `ValueError` berisi kalimat Indonesia
  - `get_zone(db, user, zone_id, manage: bool) -> Zone`
  - `GET /api/stores/{store_id}/zones`, `POST /api/cameras/{camera_id}/zones {name, kind, points}` (201), `PATCH /api/zones/{zone_id} {name?, points?}`, `DELETE /api/zones/{zone_id}` (204) → `ZoneOut {id, camera_id, name, kind, points}`
  - Fixture `make_zone(camera, name=None, kind=ZoneKind.table, points=SQUARE)`

Aturan `check_shape`:

| Aturan | Pesan |
|---|---|
| Pintu tepat 2 titik | "Pintu harus berupa garis dengan 2 titik" |
| Area 3-20 titik | "Area harus memiliki 3 sampai 20 titik" |
| Jarak antartitik berurutan minimal 0,005 (termasuk terakhir ke pertama); panjang pintu minimal 0,02 | "Ada titik yang terlalu berdekatan" |
| Sisi yang tidak bersebelahan tidak berpotongan atau bersentuhan | "Garis area tidak boleh saling memotong" |
| Luas area minimal 0,0005 | "Area terlalu kecil" |

Urutan pemeriksaan sama dengan urutan tabel.

- [x] **Step 1:** Tulis tes:

```python
SQUARE = [(0.1, 0.1), (0.4, 0.1), (0.4, 0.4), (0.1, 0.4)]

@pytest.mark.parametrize("kind, points, message", [
    ("door", [(0.1, 0.5), (0.9, 0.5)], None),
    ("table", SQUARE, None),
    ("table", [(0.1, 0.1), (0.5, 0.1), (0.3, 0.2), (0.5, 0.5), (0.1, 0.5)], None),  # cekung
    ("door", SQUARE, "2 titik"),
    ("door", [(0.5, 0.5), (0.51, 0.5)], "terlalu berdekatan"),
    ("table", SQUARE[:2], "3 sampai 20"),
    ("table", [(i / 21, (i / 21) ** 2) for i in range(21)], "3 sampai 20"),
    ("table", [SQUARE[0], *SQUARE], "terlalu berdekatan"),
    ("table", [(0.1, 0.1), (0.4, 0.4), (0.4, 0.1), (0.1, 0.4)], "saling memotong"),
    ("table", [(0.1, 0.1), (0.3, 0.1), (0.2, 0.101)], "terlalu kecil"),
])
def test_check_shape(kind, points, message): ...
```

  - `test_points_outside_image_rejected`: `-0.01`, `1.01`, dan `NaN` dijawab 422.
  - `test_zone_roles`: `admin` 201/200/204, `employee` toko sendiri 403 untuk POST, PATCH, dan DELETE tetapi 200 untuk GET, `admin` toko lain 404 untuk keempatnya.
  - `test_zone_name_unique_per_store`: nama sama di kamera lain satu toko 409 "Nama zona sudah dipakai di toko ini", di toko lain 201.
  - `test_patch_checks_shape_against_stored_kind`: 4 titik untuk pintu 422, dan titik lamanya tidak berubah.
  - `test_kind_cannot_change`: PATCH `{"kind": "queue"}` dijawab 422 "Jenis zona tidak bisa diganti".
  - `test_deleting_camera_deletes_zones`
  - `test_seed_keeps_edited_zones`: seed dua kali menghasilkan 3 zona, dan titik yang sudah diubah tidak ditimpa.
  - `test_routes_guarded.py`: tambah `zone_id=1`, batas `checked` menjadi 22.
- [x] **Step 2:** `docker compose run --rm backend python -m pytest`. Expected: FAIL (modul `app.zones` belum ada).
- [x] **Step 3:** Implementasikan. `ValueError` dari `check_shape` menjadi 422 di router. `LABELS` ditambah `kind` "Jenis zona" dan `points` "Titik zona". Seed menambah tiga zona di "Area Makan", hanya jika belum ada. Letaknya mengikuti orang buatan di `sample.py`, supaya Fase 4 punya data yang bergerak:

| Nama | Jenis | Titik |
|---|---|---|
| Pintu depan | `door` | (0.17, 0.70), (0.17, 0.92) |
| Meja 1 | `table` | (0.35, 0.55), (0.60, 0.55), (0.60, 0.75), (0.35, 0.75) |
| Kasir | `work_area` | (0.68, 0.75), (0.92, 0.75), (0.92, 0.95), (0.68, 0.95) |

- [x] **Step 4:** Jalankan lagi. Expected: PASS, termasuk `test_models_match_migrations`.
- [x] **Step 5:** Commit `feat: simpan zona per kamera`.

### Task 2: Zona dan tombol tampilan di Live

**Files:**
- Create: `web/src/zones/ZoneLayer.tsx`, `web/src/zones/shape.ts`, `web/src/zones/shape.test.ts`, `web/e2e/zones.spec.ts`
- Modify: `web/src/api/types.ts`, `web/src/live/{LivePlayer.tsx,overlay.ts}`, `web/src/pages/LivePage.tsx`, `web/src/index.css`

**Interfaces:**
- Consumes: `GET /api/stores/{id}/zones`.
- Produces:
  - `type Point = [number, number]`, `type ZoneKind`, `type Zone = {id, camera_id, name, kind, points: Point[]}` di `api/types.ts`
  - `KIND_LABEL: Record<ZoneKind, string>` = Pintu, Meja, Antrean, Area kerja
  - `doorArrow(points: Point[], width: number, height: number, length: number) -> {from: Point; to: Point}` dalam piksel, dari tengah garis ke sisi masuk
  - `labelAnchor(points: Point[]) -> Point`, titik paling atas dari bentuk
  - `<ZoneLayer zones width height labels={boolean} />`: SVG dengan `viewBox="0 0 width height"`. Tiap zona adalah `<g data-zone={name}>`
  - `<LivePlayer>` mendapat `zones: Zone[]`, `showBoxes: boolean`, `showZones: boolean`

- [x] **Step 1:** Tulis tes:

```ts
test('panah pintu menunjuk ke sisi kanan arah garis', () => {
  // Kiri ke kanan: sisi kanan adalah bawah layar.
  expect(doorArrow([[0, 0.5], [1, 0.5]], 1000, 500, 40)).toEqual({ from: [500, 250], to: [500, 290] })
  expect(doorArrow([[1, 0.5], [0, 0.5]], 1000, 500, 40)).toEqual({ from: [500, 250], to: [500, 210] })
})
```

  - `zones.spec.ts`, `pegawai-a` membuka "Area Makan": `[data-zone="Meja 1"]` terlihat beserta namanya. Mematikan "Zona" menyembunyikannya, dan pilihan itu bertahan setelah halaman dimuat ulang.
  - `zones.spec.ts`: "Kotak" dimatikan, lalu jumlah orang tetap tampil dan kanvas kosong (semua piksel transparan).
  - `zones.spec.ts` video 4:3: buat `video` berukuran 640×480 dengan mengganti `srcObject` memakai `canvas.captureStream()`. Expected: titik kiri atas SVG dan isi kanvas sama-sama mulai di tepi gambar, selisih paling banyak 2 piksel.
- [x] **Step 2:** `npm test` dan `npx playwright test zones`. Expected: FAIL.
- [x] **Step 3:** Implementasikan:
  - LivePage mengambil zona seluruh toko sekali untuk semua kamera, diulang tiap 30 detik. Kegagalan mengambil zona tidak mengganggu video.
  - Zona hanya tampil selama `info` ada, memakai `info.width` dan `info.height`. `.live-stage canvas` mendapat `object-fit: contain`.
  - `startOverlay` mendapat `showBoxes: () => boolean`. Jika mati, `draw` dipanggil dengan daftar kosong, sedangkan `people.add` tetap memakai isi paket.
  - Garis memakai `vector-effect: non-scaling-stroke`, berpasangan dengan garis gelap seperti kotak orang. Satu warna `--zone` (biru pucat) untuk semua jenis, supaya tidak tertukar dengan kuning, hijau, dan merah yang sudah punya arti. Ukuran teks tetap 14 piksel di layar berapa pun lebar videonya.
  - "Kotak" dan "Zona" berupa checkbox di atas video, di grid dan saat diperbesar, juga di HP. Disimpan di `localStorage` sebagai `ivs.showBoxes` dan `ivs.showZones`.
- [x] **Step 4:** Jalankan lagi, ditambah `npx playwright test live sync`. Expected: PASS.
- [x] **Step 5:** Commit `feat: zona dan tombol tampilan di Live`.

### Task 3: Halaman menggambar zona

**Files:**
- Create: `web/src/zones/draft.ts`, `web/src/zones/draft.test.ts`, `web/src/live/still.ts`, `web/src/pages/ZonesPage.tsx`
- Modify: `web/src/App.tsx`, `web/src/pages/CamerasPage.tsx`, `web/src/index.css`, `web/e2e/{zones.spec,names}.ts`

**Interfaces:**
- Consumes: endpoint Task 1, `ZoneLayer`, `KIND_LABEL`, `connectWhep`, `DialogForm`.
- Produces:
  - Rute `/pengaturan/kamera/:cameraId/zona` (superadmin dan admin), dibuka dari tombol "Zona" di tiap baris kamera
  - `captureFrame(cameraId: number, signal: AbortSignal) -> Promise<ImageBitmap>`: menutup sambungan setelah satu frame, gagal setelah 10 detik
  - `type Draft = {kind: ZoneKind; points: Point[]; closed: boolean}` dan fungsi murni `click(draft, point, radius)`, `move(draft, index, point)`, `finish(draft)`, `undo(draft)`, `flip(draft)`

- [x] **Step 1:** Tulis tes `draft.test.ts`:
  - `click` menambah titik. Klik dalam `radius` dari titik terakhir diabaikan (klik ganda). Klik dalam `radius` dari titik pertama menutup area jika sudah ada 3 titik.
  - Pintu tertutup sendiri pada titik kedua. Area tertutup sendiri pada titik ke-20.
  - `move` membatasi nilai ke 0-1 dan membulatkan 4 angka. `flip` menukar kedua titik pintu. `undo` membuka lagi area yang sudah tertutup, lalu menghapus titik terakhir pada panggilan berikutnya.
- [x] **Step 2:** Tulis tes `zones.spec.ts` (nama dari `unique('Zona')`, kamera dibuat tes sendiri dengan `test/marker` supaya ikut terhapus oleh teardown):
  - Admin memilih "Meja", mengklik empat sudut, menutup, memberi nama, lalu menyimpan. Zona muncul di daftar dan di Live, dan titiknya di API meleset paling banyak 0,01 dari tempat klik.
  - Admin menggambar pintu, menekan "Balik arah", dan urutan titik di API terbalik.
  - Titik yang difokuskan lalu ditekan panah kanan bergeser 0,01.
  - Bentuk angka delapan ditolak dengan "Garis area tidak boleh saling memotong", gambarnya masih ada, dan setelah titiknya digeser bisa disimpan.
  - `POST /api/cameras/*/live` digagalkan: tampil "Gambar kamera tidak bisa diambil" dan "Coba lagi", tombol gambar mati, tetapi zona lama bisa diganti namanya dan dihapus.
  - `super` membuka halaman ini lalu mengganti toko: tampil "Kamera ini tidak ada di Toko B" dengan tautan ke daftar kamera.
  - `pegawai-a` membuka alamatnya langsung: "Halaman ini tidak tersedia untuk akun Anda".
- [x] **Step 3:** Jalankan keduanya. Expected: FAIL.
- [x] **Step 4:** Implementasikan. Gambar di kiri, daftar zona di kanan:

```
 < Kamera      Zona Area Makan            [Ambil ulang gambar]
┌───────────────────────────────┐  Tambah zona
│   ┌─ Meja 1 ─┐                │  [Pintu] [Meja] [Antrean] [Area kerja]
│   └──────────┘      ┌─Kasir─┐ │  ─────────────────────────────
│  │→ Pintu depan     └───────┘ │  Meja 1   Meja    [Ubah] [Hapus]
└───────────────────────────────┘  Kasir    Area kerja  [Ubah] [Hapus]
 Klik tiap sudut meja. Klik titik pertama untuk selesai.
```

  - Selama menggambar, panel kanan berisi nama, "Selesai", "Hapus titik terakhir", "Balik arah" (pintu saja, dengan keterangan "Panah menunjuk ke arah masuk"), "Batal", dan "Simpan". Escape sama dengan "Batal".
  - Area kerja menampilkan saran dari rancangan bagian 8: "Gambar di area yang hanya dilalui pegawai, misalnya di belakang meja kasir."
  - Titik adalah elemen yang bisa difokuskan dengan label "Titik 1 dari 4". Area sentuhnya minimal 44 piksel. Radius klik 12 piksel layar.
  - Gagal menyimpan tidak menghapus gambar. "Ambil ulang gambar" tidak menghapus gambar yang sedang dibuat.
  - Dialog hapus kamera ditambah kalimat "Zona di kamera ini ikut terhapus."
  - `CREATED` di `names.ts` ditambah `Zona`.
- [x] **Step 5:** Jalankan lagi, ditambah `npm run lint` dan `npm run build`. Expected: PASS.
- [x] **Step 6:** Periksa tampilan di 1280×720 dan 390×844 lewat tangkapan layar. Expected: tidak ada geseran ke samping.
- [x] **Step 7:** Commit `feat: gambar zona di browser`.

### Task 4: Uji akses, dokumen, dan hasil untuk bab 4

**Files:**
- Create: `docs/hasil/fase-3-zona.md`, `docs/hasil/gambar/fase-3-{gambar-zona,live-zona,live-zona-hp}.png`
- Modify: `web/e2e/access.spec.ts`, `docs/hasil/fase-2-hak-akses.md`, `docs/rencana/README.md`, `README.md`

**Interfaces:**
- Consumes: semua dari Task 1-3.

- [x] **Step 1:** Tambah ke `access.spec.ts`: `admin-b` membaca, membuat, mengubah, dan menghapus zona Toko A (404 semua); `pegawai-a` membuat, mengubah, dan menghapus zona di tokonya (403 semua).
- [x] **Step 2:** Jalankan semua tes backend, engine, unit web, dan `npm run e2e`. Expected: PASS. `measure-sync` tidak stabil di laptop ini sejak Fase 2; jika gagal, catat angkanya apa adanya dan ulangi di PC lab.
- [x] **Step 3:** Ambil tiga tangkapan layar dengan data contoh. Tulis tabel skenario dan hasilnya di `docs/hasil/fase-3-zona.md`, dan tambahkan baris zona ke tabel hak akses.
- [x] **Step 4:** Tandai Fase 3 selesai di `docs/rencana/README.md`.
- [x] **Step 5:** Commit `docs: hasil fase 3`.

## Di luar fase ini

- Menghitung siapa yang ada di zona, status terisi/kosong, dan alert (Fase 4). Endpoint zona untuk mesin analitik juga dibuat di sana.
- Jam kerja, batas menit, dan batas antrean per zona (Fase 4).
- Nasib riwayat ketika zona dihapus atau digambar ulang: diputuskan di Fase 4, saat riwayatnya mulai ada.
