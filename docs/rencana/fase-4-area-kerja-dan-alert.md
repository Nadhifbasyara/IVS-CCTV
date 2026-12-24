# Fase 4: Area Kerja dan Alert - Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sistem mencatat kapan setiap area kerja terisi, kosong, atau tidak diketahui, lalu memberi tahu lewat website dan Telegram jika area kosong terlalu lama atau kamera terputus.

**Architecture:** Mesin analitik menghitung status dari kotak orang dan menulis periodenya langsung ke PostgreSQL, jadi pencatatan berlanjut walaupun backend mati. Backend memeriksa periode itu tiap 2 detik, membuat dan menutup alert, lalu mengantrekan pesan Telegram di database. Browser mengambil alert terbuka tiap 5 detik.

**Tech Stack:** Sama dengan Fase 3. Tambahan hanya `python3-psycopg` di image engine. Telegram dipanggil dengan `httpx2` yang sudah ada.

**Spec:** [`../rancangan.md`](../rancangan.md), bagian 5, 7, 8, 9 (Live, Pegawai, Alert, Pengaturan), 10, 11, dan 12.

## Global Constraints

Lihat [README](README.md#global-constraints), [Fase 2](fase-2-fondasi.md#global-constraints), dan [Fase 3](fase-3-live-dan-zona.md#global-constraints). Khusus fase ini:

- Kamera atau analitik mati berarti **tidak diketahui**, tidak pernah "kosong".
- Orang berada di area jika titik tengah bawah kotaknya, `(x + w/2, y + h)`, ada di dalam area.
- Area dinyatakan kosong setelah waktu tunggunya lewat tanpa orang (bawaan 10 detik, bisa diatur per area). Lama kosong tetap dihitung sejak orang terakhir terlihat.
- Alert bawaan muncul setelah 5 menit kosong. Satu kejadian kosong menghasilkan satu alert.
- Token bot hanya ada di `.env`. Token tidak boleh ada di jawaban API, database, atau log. URL Telegram memuat token, jadi yang dicatat dari kegagalan hanya jenis error atau kode statusnya, dan log bawaan `httpx2` dibatasi ke `WARNING`.
- Pesan Telegram hanya teks, tanpa foto.
- Mode `marker` tidak mencatat status area. Data dari mode `sample` disimpan dengan `source = 'sample'`.
- Commit hanya lokal di branch `fase-4-area-kerja`, tanpa push dan tanpa baris `Co-Authored-By`.

## Keputusan yang perlu dicek Nadhif

Nilai di bawah dipakai kecuali kamu mengubahnya.

| Hal | Pilihan |
|---|---|
| Pengaturan per area kerja | Batas kosong 1-120 menit (bawaan 5), waktu tunggu 5-60 detik (bawaan 10, bisa diatur sesuai keputusan Nadhif), dan jam kerja. Waktu tunggu baru berlaku paling lama 10 detik setelah disimpan, tanpa memutus periode yang berjalan |
| Jam kerja area | Awalnya mengikuti jam buka toko. Jika jam toko juga kosong, aturan aktif sepanjang hari. Jam yang melewati tengah malam didukung |
| Area sudah kosong saat jam kerja mulai | Dihitung sejak jam kerja mulai, bukan sejak semalam |
| Jam kerja habis atau kamera mati saat alert terbuka | Alert ditutup dengan alasannya. Hanya "terisi kembali" yang menulis lama kosong ke Telegram |
| Kamera terputus | Alert setelah 60 detik, hanya selama jam buka toko |
| Menghapus zona atau kamera | Riwayat statusnya ikut terhapus dan dialognya memberi tahu. Riwayat alert tetap ada dengan nama zonanya. Menggambar ulang zona tidak menghapus riwayat |
| Tanda "sudah dibaca" | Satu untuk seluruh toko, diberikan admin atau superadmin. Pegawai hanya melihat |
| Alert untuk superadmin di website | Toko yang sedang dipilih. Telegram, jika dinyalakan, mengirim dari semua toko |
| Alert dari data contoh | Tetap dikirim ke Telegram dengan awalan "[Data contoh]" |
| Halaman Pegawai | Masuk fase ini: garis waktu, persentase terisi, dan daftar kejadian kosong per hari. Pegawai tidak bisa membukanya |
| Ditunda | Alert antrean ke Fase 5 bersama analitik antrean. Tren per shift ke Fase 6 bersama laporan |

## Review Focus

1. **Kamera terputus saat area sedang kosong, lalu pulih**: hitungan mulai dari nol, dan masa terputusnya tidak masuk lama kosong (Task 2 dan 3).
2. **Database atau backend dimulai ulang di tengah kejadian**: periode tidak hilang, dan kejadian yang sama tidak menghasilkan alert kedua (Task 2 dan 3).
3. **Hak dicabut setelah pesan diantrekan** (akun dinonaktifkan atau notifikasi dimatikan): pesan tidak dikirim, karena hak diperiksa lagi tepat sebelum mengirim (Task 4).
4. **Browser memblokir suara sebelum halaman diklik**: alert tetap terlihat, dan ada tombol "Nyalakan suara" (Task 5).
5. **Pengguna memblokir bot**: akunnya otomatis terputus dari Telegram dan halaman Akun menampilkannya, sedangkan pesan pengguna lain tetap terkirim (Task 4 dan 6).

## Batas yang diterima

- Pelanggan yang masuk ke area kerja dihitung sebagai "terisi" (rancangan bagian 8).
- Kejadian kosong yang mulai dan selesai seluruhnya selama backend mati tercatat di riwayat Pegawai, tetapi tidak menghasilkan alert.
- Kamera yang gambarnya membeku tetapi alirannya tetap berjalan tidak dikenali sebagai mati.
- Jika mesin analitik berhenti, website menampilkan "Deteksi berhenti", tetapi Telegram tidak memberi tahu.

## Struktur file

| File | Tanggung jawab |
|---|---|
| `engine/ivs_engine/work_area.py` | Titik di dalam area dan status satu area, tanpa database |
| `engine/ivs_engine/recorder.py` | Menulis periode ke PostgreSQL dan mengulang jika gagal |
| `backend/app/duty.py` | Jam kerja, tanpa database |
| `backend/app/alerts.py` | Membuat dan menutup alert, mengantrekan pesan |
| `backend/app/telegram.py` | Bot: menghubungkan akun dan mengirim antrean pesan |
| `backend/app/routes/{alerts,work_areas,telegram}.py` | Endpoint |
| `web/src/alerts/` | Alert terbuka di semua halaman, suara, dan kalimat alert |
| `web/src/pages/{AlertsPage,StaffPage}.tsx` | Riwayat alert dan halaman Pegawai |

---

### Task 1: Tabel, pengaturan area, dan jam kerja

**Files:**
- Create: `backend/app/duty.py`, `backend/migrations/versions/0003_area_kerja.py`, `backend/tests/test_duty.py`
- Modify: `backend/app/{models,fields}.py`, `backend/app/routes/{zones,internal}.py`, `backend/tests/{conftest,test_zones,test_routes_guarded}.py`

**Interfaces:**
- Produces:
  - `Zone` ditambah `alert_after_minutes: int` (bawaan 5), `empty_after_seconds: int` (bawaan 10), `starts_at: time | None`, `ends_at: time | None`
  - `WorkAreaPeriod(id, zone_id, status, source, started_at, until_at, observed_at)`: `status` = `occupied | empty`, `zone_id` `ON DELETE CASCADE`, `UNIQUE (zone_id, started_at)`. `until_at` adalah akhir status yang sudah pasti. `observed_at` adalah frame terakhir yang diperiksa. "Tidak diketahui" tidak punya baris, melainkan celah di antara periode
  - `Alert(id, store_id, kind, camera_id, zone_id, period_id, subject, source, started_at, opened_at, ended_at, end_reason, read_at)`: `kind` = `area_empty | camera_offline`; `end_reason` = `filled | unknown | off_duty | online | removed`; tiga FK selain `store_id` memakai `SET NULL`; `subject` menyimpan nama zona atau kamera. Indeks unik parsial untuk `ended_at IS NULL`: satu per `zone_id` untuk `area_empty`, satu per `camera_id` untuk `camera_offline`
  - `AlertMessage(id, alert_id, user_id, event, status, created_at, next_try_at, attempts, sent_at)`: `event` = `opened | ended`; `status` = `pending | sent | failed`; `alert_id` dan `user_id` `ON DELETE CASCADE`; `UNIQUE (alert_id, user_id, event)`
  - `User` ditambah `telegram_chat_id: int | None` (BigInteger) dan `telegram_enabled: bool`. `TelegramLink(code_hash, user_id, expires_at)`
  - `duty_on(day: date, starts: time | None, ends: time | None, tz: str) -> tuple[datetime, datetime]`: jam kerja yang mulai pada `day`, dalam UTC. Tanpa jam berarti tengah malam ke tengah malam
  - `duty_at(now: datetime, starts, ends, tz) -> tuple[datetime, datetime] | None`: jam kerja yang memuat `now`. Tanpa jam, atau `starts == ends`, hasilnya `(datetime.min, datetime.max)` UTC supaya hitungan tidak terputus tengah malam
  - `zone_hours(zone: Zone) -> tuple[time | None, time | None]`: jam zona, atau jam buka toko jika keduanya kosong
  - `ZoneOut` dan `ZoneChanges` ditambah empat isian pengaturan
  - `GET /internal/zones` → `[{id, path, points, empty_after_seconds}]`, hanya `work_area` di kamera aktif
  - Fixture `make_period(zone, status, started_at, until_at, observed_at=None, source="sample")`

- [ ] **Step 1:** Tulis tes:

```python
@pytest.mark.parametrize("now, starts, ends, expected", [
    ("2026-12-24T03:00Z", "08:00", "17:00", ("2026-12-24T01:00Z", "2026-12-24T10:00Z")),
    ("2026-12-24T00:59Z", "08:00", "17:00", None),
    ("2026-12-24T10:00Z", "08:00", "17:00", None),  # akhir tidak termasuk
    ("2026-12-24T18:00Z", "17:00", "02:00", ("2026-12-24T10:00Z", "2026-12-24T19:00Z")),  # lewat tengah malam
    ("2026-12-24T03:00Z", None, None, "always"),
    ("2026-12-24T03:00Z", "08:00", "08:00", "always"),
])
def test_duty_at_jakarta(now, starts, ends, expected): ...
```

  - `test_zone_hours_follow_store_until_set`
  - `test_zone_settings`: `alert_after_minutes` 0 dan 121 dijawab 422, 1 dan 120 dijawab 200. `empty_after_seconds` 4 dan 61 dijawab 422, 5 dan 60 dijawab 200. Hanya salah satu jam yang terisi dijawab 422 "Isi jam mulai dan jam selesai, atau kosongkan keduanya". Pengaturan untuk `table` dijawab 422 "Pengaturan ini hanya untuk area kerja".
  - `test_internal_zones`: hanya area kerja di kamera aktif milik toko aktif, dan tanpa token dijawab 401.
  - `test_deleting_zone_keeps_alert`: periodenya hilang, alert tetap ada dengan `subject`.
- [ ] **Step 2:** `docker compose run --rm backend python -m pytest`. Expected: FAIL (modul `app.duty` belum ada).
- [ ] **Step 3:** Implementasikan. Migrasi mengisi `telegram_enabled` dengan `true` untuk admin dan `false` untuk lainnya. Akun baru mengikuti aturan yang sama.
- [ ] **Step 4:** Jalankan lagi. Expected: PASS, termasuk `test_models_match_migrations`.
- [ ] **Step 5:** Commit `feat: tabel dan pengaturan area kerja`.

### Task 2: Status area di mesin analitik

**Files:**
- Create: `engine/ivs_engine/{work_area,recorder}.py`, `engine/tests/{test_work_area,test_recorder}.py`
- Modify: `engine/ivs_engine/{cameras,run_laptop,sample}.py`, `engine/tests/test_sample.py`, `engine/Dockerfile`, `compose.yaml` (`DATABASE_URL` untuk engine, dan `depends_on` db sehat)

**Interfaces:**
- Consumes: `GET /internal/zones`, tabel `work_area_periods`.
- Produces:
  - `inside(points: Sequence[tuple[float, float]], x: float, y: float) -> bool`
  - `Period(zone_id: int, status: str, started_ms: int, until_ms: int, observed_ms: int)`, frozen
  - `WorkArea(zone_id, points, empty_after_ms)`, dengan `empty_after_ms` yang bisa diganti saat berjalan, dan `.update(t_ms: int, boxes: Sequence[Box]) -> list[Period]`: periode yang berubah, dari yang lama
  - `Recorder(connect: Callable[[], Connection], source: str)` dengan `put(periods)`, `flush() -> bool`, dan `forget(zone_id)`
  - `ZoneConfig(id: int, points: tuple[tuple[float, float], ...], empty_after_ms: int)`, frozen
  - `fetch_zones(backend_url, token) -> dict[str, list[ZoneConfig]]` per nama aliran

Aturan `WorkArea`, dengan `GAP_MS = 5_000`:

| Keadaan | Akibat |
|---|---|
| Ada orang | "Terisi" langsung mulai. `until` = frame ini |
| Tidak ada orang, waktu tunggu belum lewat | Tidak ada status baru. Periode lama hanya memperbarui `observed`, `until` tetap di orang terakhir |
| Tidak ada orang selama waktu tunggu | "Kosong" mulai di `until` periode terisi, atau di frame pertama jika belum ada periode |
| "Kosong" lalu ada orang | "Kosong" berakhir tepat di awal "terisi" yang baru |
| Jarak dari frame sebelumnya lebih dari 5 detik | Semua diulang dari awal, dan celahnya tidak punya periode |
| Waktu frame mundur atau sama | Frame diabaikan |
| Titik zona berubah | `WorkArea` baru. Ganti nama tidak berpengaruh |
| Waktu tunggu berubah | Berlaku mulai frame berikutnya. Periode yang sudah tercatat tidak berubah |

- [ ] **Step 1:** Tulis tes, dengan satu frame per detik dan waktu tunggu 10 detik kecuali disebut lain:

```python
def test_short_absence_is_not_empty(): ...      # 9 detik tanpa orang: hanya satu periode terisi
def test_empty_counts_from_last_person():       # orang sampai detik 20, kosong diumumkan detik 30
    assert empty.started_ms == occupied.until_ms == 20_000
def test_empty_ends_where_occupied_starts(): ...
def test_gap_restarts_count():                  # kosong 0-60, putus 60-90, kosong lagi
    assert [(p.started_ms, p.until_ms) for p in final] == [(0, 60_000), (90_000, 120_000)]
def test_gap_of_five_seconds_continues(): ...
def test_nobody_at_start_is_unknown_until_wait_passes(): ...
@pytest.mark.parametrize("wait_s", [5, 60])
def test_wait_is_configurable(wait_s): ...  # belum kosong 1 detik sebelumnya, kosong tepat pada waktunya
def test_changing_wait_keeps_period(): ...  # awal periode terisi tidak berubah
def test_foot_point_decides(): ...              # badan di dalam dan kaki di luar: tidak terisi
def test_concave_area(): ...
```

  - `test_recorder.py`, dengan koneksi palsu: `test_flush_failure_keeps_periods` (gagal dua kali, lalu semua periode tertulis sekali), `test_same_period_written_once_with_latest_values`, `test_deleted_zone_dropped_without_losing_others` (`ForeignKeyViolation` hanya membuang zona itu).
- [ ] **Step 2:** `docker compose build engine`, lalu `docker compose run --rm --no-deps engine python3 -m pytest`. Expected: FAIL (modul `work_area` belum ada).
- [ ] **Step 3:** Implementasikan. `flush` berjalan tiap detik di luar event loop dengan `INSERT ... ON CONFLICT (zone_id, started_at) DO UPDATE` untuk `until_at` dan `observed_at`. Daftar zona diambil bersama daftar kamera tiap 10 detik. Jika backend mati, daftar terakhir tetap dipakai. Status dihitung sebelum `DEBUG_OFFSET_MS` ditambahkan.
- [ ] **Step 4:** Ubah `sample.py`: `AWAY_SECONDS, CYCLE_SECONDS = 90, 240`, supaya "Kasir" bisa melewati batas 1 menit saat dicoba. Sesuaikan `test_sample_person_leaves` (240 detik, 90 tanpa orang).
- [ ] **Step 5:** Jalankan lagi. Expected: PASS.
- [ ] **Step 6:** Dengan layanan asli, hentikan `backend` 30 detik lalu nyalakan lagi. Expected: `SELECT * FROM work_area_periods ORDER BY id` tidak punya celah selama itu. Ulangi dengan `db`. Expected: sama.
- [ ] **Step 7:** Commit `feat: catat status area kerja`.

### Task 3: Alert di backend

**Files:**
- Create: `backend/app/alerts.py`, `backend/app/routes/{alerts,work_areas}.py`, `backend/tests/{test_alerts,test_work_areas}.py`
- Modify: `backend/app/{main,access}.py`, `backend/tests/test_routes_guarded.py`

**Interfaces:**
- Consumes: `duty_at`, `duty_on`, `zone_hours`, model Task 1.
- Produces:
  - `FRESH_SECONDS = 10`, `CAMERA_OFFLINE_SECONDS = 60`, `CHECK_SECONDS = 2`
  - `check_areas(db: Session, now: datetime) -> None`
  - `CameraWatch().check(db: Session, online: set[str] | None, now: datetime) -> None`: `None` jika MediaMTX tidak bisa dihubungi, dan saat itu tidak ada yang dibuka, ditutup, atau dihitung
  - Keduanya melakukan commit sendiri dan memanggil `queue_messages(db, alert, event)`, yang di task ini belum mengantrekan apa pun
  - `GET /api/stores/{store_id}/work-areas` → `[{zone_id, camera_id, name, status: occupied|empty|unknown, since, on_duty}]`
  - `GET /api/stores/{store_id}/work-areas/history?day=YYYY-MM-DD` (admin ke atas) → `{starts_at, ends_at, areas: [{zone_id, name, duty: {starts_at, ends_at}, periods: [{status, started_at, ended_at}], occupied_seconds, empty_seconds}], sample: bool}`. Periode dan jumlah detik dipotong ke jam kerja. `day` memakai tanggal toko
  - `GET /api/stores/{store_id}/alerts?open=true` dan `?before={id}`, 50 per permintaan dari yang terbaru → `AlertOut {id, kind, subject, camera_id, sample, started_at, opened_at, ended_at, end_reason, read_at}`
  - `POST /api/stores/{store_id}/alerts/read {up_to: int}` (admin ke atas, 204)

Aturan `check_areas`:

- Status sekarang adalah periode terakhir, jika `now - observed_at <= 10` detik. Selain itu tidak diketahui.
- Awal kosong adalah yang lebih baru antara `started_at` dan awal jam kerja. Alert dibuat jika `until_at` dikurangi awal kosong mencapai batas zona, dan belum ada alert dengan `zone_id` dan `started_at` yang sama.
- Alert terbuka ditutup berdasarkan periode sesudah `period_id`. Jika periode itu "terisi" dan mulai tepat di `until_at`, alasannya `filled`. Jika tidak bersambung, atau statusnya tidak diketahui, alasannya `unknown` dengan `ended_at = until_at`. Jika jam kerja habis, alasannya `off_duty` dengan `ended_at` = akhir jam kerja.
- Zona, kamera, atau toko yang dihapus atau dinonaktifkan menutup alertnya dengan `removed`.

- [ ] **Step 1:** Tulis tes `test_alerts.py`, dengan waktu diberikan langsung:
  - `test_empty_below_limit_no_alert`: 4 menit 59 detik.
  - `test_one_alert_per_event`: diperiksa 100 kali selama 5-20 menit, hasilnya satu alert dengan `started_at` saat orang terakhir terlihat.
  - `test_filled_closes_alert`: `ended_at` = awal periode terisi, alasan `filled`.
  - `test_unknown_closes_and_restarts`: periode berhenti di menit 6, baru lagi di menit 8. Alert pertama ditutup `unknown` di menit 6, dan alert kedua baru muncul di menit 13.
  - `test_never_empty_when_not_observed`: periode kosong 1 jam dengan `observed_at` 11 detik lalu, tanpa alert baru.
  - `test_restart_does_not_duplicate`: sesi database baru, alert tetap satu.
  - `test_filled_while_backend_down`: periode terisi dan kosong baru sudah ada saat diperiksa. Alert lama ditutup `filled`.
  - `test_counts_from_duty_start`: kosong sejak semalam, jam kerja 08.00, alert muncul 08.05 dengan `started_at` 08.00.
  - `test_off_duty_closes`
  - `test_camera_offline`: 59 detik tanpa alert, 60 detik satu alert, tersambung lagi ditutup `online`. MediaMTX mati 5 menit tidak menghasilkan alert. Di luar jam buka toko tidak menghasilkan alert.
- [ ] **Step 2:** Tulis tes `test_work_areas.py`:
  - `test_status`: terisi, kosong, dan tidak diketahui, termasuk area yang belum pernah punya periode.
  - `test_history_clips_to_duty`: periode 07.00-09.00 dengan jam kerja 08.00 dihitung 3600 detik.
  - `test_history_leaves_gaps`: celah tidak masuk `occupied_seconds` atau `empty_seconds`.
  - `test_roles`: pegawai 200 untuk status dan alert, 403 untuk riwayat dan `read`. Admin toko lain 404 untuk semuanya.
  - `test_read_marks_only_this_store`
  - `test_routes_guarded.py`: batas `checked` menjadi 26.
- [ ] **Step 3:** Jalankan. Expected: FAIL (modul `app.alerts` belum ada).
- [ ] **Step 4:** Implementasikan. Pemeriksaan berjalan sebagai tugas latar di `lifespan`, dengan pola `keep_reconciled`: satu kegagalan dicatat dan tidak menghentikan putaran berikutnya.
- [ ] **Step 5:** Jalankan lagi. Expected: PASS.
- [ ] **Step 6:** Commit `feat: alert area kosong dan kamera terputus`.

### Task 4: Telegram di backend

**Files:**
- Create: `backend/app/telegram.py`, `backend/app/routes/telegram.py`, `backend/tests/test_telegram.py`
- Modify: `backend/app/{alerts,main,settings}.py`, `backend/tests/{conftest,test_routes_guarded}.py`, `compose.yaml`, `.env.example`

**Interfaces:**
- Consumes: `queue_messages`, `AlertMessage`, `TelegramLink`.
- Produces:
  - `Settings.telegram_token: str = ""` dari `TELEGRAM_BOT_TOKEN`. Kosong berarti fitur mati dan sisa sistem tetap berjalan
  - `class Bot(Protocol)`: `username() -> str`, `updates(offset: int | None) -> list[dict]`, `send(chat_id: int, text: str) -> None`. Implementasinya `TelegramBot(token)`
  - `BotError(retry_after: float | None, permanent: bool)`: `permanent` untuk 400 dan 403, `retry_after` dari jawaban 429
  - `handle_update(db, bot, update: dict, now) -> None`, `send_pending(db, bot, now) -> None`
  - `message_text(alert: Alert, event: str) -> str`
  - `GET /api/me/telegram` → `{available, linked, enabled}`, `POST /api/me/telegram/link` → `{url}`, `PATCH /api/me/telegram {enabled}`, `DELETE /api/me/telegram` (204)
  - `create_app(..., bot: Bot | None = None)` dan fixture `FakeBot`

Aturan:

- Tautan `https://t.me/<bot>?start=<kode>` berlaku 10 menit dan sekali pakai. Database hanya menyimpan hash kodenya. Tautan baru membatalkan yang lama. Hanya chat pribadi yang diterima.
- Penerima adalah pengguna aktif yang terhubung, menyalakan notifikasi, dan berhak atas toko itu. Diperiksa saat mengantrekan dan sekali lagi saat mengirim. Dua akun dengan chat yang sama menerima satu pesan.
- Pesan `ended` hanya untuk alasan `filled` dan `online`, dan hanya dikirim kepada penerima yang pesan `opened`-nya terkirim.
- Gagal sementara dicoba lagi setelah 5, 10, 20, 40, lalu tiap 60 detik, atau sesuai `retry_after`. Setelah 15 menit sejak dibuat, statusnya `failed`.
- 403 memutus chat dari semua akun yang memakainya.

| Kejadian | Teks |
|---|---|
| Area kosong | `[Toko A] Kasir kosong 5 menit, sejak 14.02` |
| Terisi kembali | `[Toko A] Kasir terisi kembali, kosong selama 9 menit` |
| Kamera terputus | `[Toko A] Kamera Area Makan terputus sejak 14.02` |
| Tersambung lagi | `[Toko A] Kamera Area Makan tersambung lagi, terputus selama 3 menit` |
| Akun terhubung | `Telegram terhubung dengan akun <nama>. Alert toko akan dikirim ke sini.` |
| Kode salah atau habis | `Tautan ini tidak berlaku lagi. Buat tautan baru di halaman Akun.` |

Jam memakai zona waktu toko, dan menit dibulatkan ke bawah. Data contoh diawali `[Data contoh] `.

- [ ] **Step 1:** Tulis tes:
  - `test_message_text`: semua baris tabel di atas, dan awalan data contoh.
  - `test_link_once`: kode kedua kali, kode lewat 10 menit, dan kode dari grup ditolak.
  - `test_recipients`: admin toko menerima. Admin toko lain, pegawai bawaan, dan superadmin bawaan tidak. Superadmin yang menyalakan notifikasi menerima.
  - `test_revoked_before_sending`: akun dinonaktifkan setelah pesan diantrekan, statusnya `failed` dan bot tidak dipanggil.
  - `test_retry_then_sent`: internet mati 14 menit, terkirim satu kali. `test_gives_up_after_15_minutes`: 15 menit 1 detik, `failed`, dan alert di website tidak berubah.
  - `test_blocked_bot_unlinks_only_that_user`
  - `test_ended_not_sent_if_opened_failed`
  - `test_token_never_logged`: `TelegramBot` dengan alamat yang tidak bisa dihubungi. Token tidak ada di `caplog.text` maupun `str(error)`.
  - `test_without_token`: `available` bernilai `false`, `link` dijawab 409 "Telegram belum disiapkan di server", dan tidak ada pesan yang diantrekan.
  - `test_routes_guarded.py`: batas `checked` menjadi 30.
- [ ] **Step 2:** Jalankan. Expected: FAIL (modul `app.telegram` belum ada).
- [ ] **Step 3:** Implementasikan. Menerima pesan (`getUpdates`, *long polling* 25 detik) dan mengirim pesan adalah dua tugas latar terpisah, supaya menunggu pesan masuk tidak menahan pengiriman. Koneksi database tidak ditahan selama menunggu Telegram.
- [ ] **Step 4:** Jalankan lagi. Expected: PASS.
- [ ] **Step 5:** Commit `feat: kirim alert ke Telegram`.

### Task 5: Status dan alert di website

**Files:**
- Create: `web/src/alerts/{AlertBar.tsx,sound.ts,text.ts,text.test.ts}`, `web/src/pages/AlertsPage.tsx`, `web/e2e/alerts.spec.ts`
- Modify: `web/src/{App.tsx,index.css}`, `web/src/api/types.ts`, `web/src/layout/AppLayout.tsx`, `web/src/pages/{LivePage,ZonesPage,CamerasPage}.tsx`, `web/src/zones/ZoneLayer.tsx`, `web/e2e/{names,teardown}.ts`

**Interfaces:**
- Consumes: endpoint Task 1 dan 3.
- Produces:
  - `type Alert`, `type WorkArea`, dan empat isian pengaturan di `Zone`, semuanya di `api/types.ts`
  - `alertText(alert: Alert, now: Date, timezone: string) -> string`, `endText(alert: Alert, timezone: string) -> string`, `duration(ms: number) -> string` ("9 menit", "1 jam 5 menit")
  - `newAlerts(seen: ReadonlySet<number> | null, open: Alert[]) -> Alert[]`: `null` berarti halaman baru dibuka, dan hasilnya kosong
  - `sound.ts`: `play() -> Promise<boolean>`, `false` jika diblokir browser. Bunyinya dibuat dengan Web Audio, tanpa file

- [ ] **Step 1:** Tulis `text.test.ts` untuk kalimat setiap `kind` dan `end_reason`, `duration` di 59 detik, 60 detik, dan 65 menit, serta `newAlerts`. Jalankan `npm test`. Expected: FAIL.
- [ ] **Step 2:** Tulis `alerts.spec.ts` dengan layanan asli. Zona dibuat di sudut kosong "Area Makan" dengan batas 1 menit:
  - Zona menampilkan "Kosong" di Live. Setelah batasnya lewat, alert tampil di Live dan di halaman Akun, lalu ada di riwayat.
  - Alert berpindah ke riwayat setelah zonanya dihapus, dan namanya tetap tampil.
  - Pegawai melihat alert tanpa tombol "Tandai sudah dibaca".
  - `AudioContext` diblokir: tombol "Nyalakan suara" tampil.
  - Engine dihentikan: status zona menjadi "Tidak diketahui" dalam 15 detik, bukan "Kosong".
- [ ] **Step 3:** Implementasikan:
  - Alert terbuka tampil di atas isi setiap halaman, dengan "Lihat kamera". Lebih dari 3 alert diringkas menjadi "dan N lainnya" yang menuju halaman Alert. Bunyi hanya untuk alert baru.
  - Menu "Alert" untuk semua peran, dengan jumlah alert yang belum dibaca.
  - Halaman Alert: yang terbuka di atas, lalu riwayat per tanggal dan "Muat lagi".
  - Di Live, garis area kerja dibedakan dengan warna **dan** teks: "Kasir: kosong 3 menit". Di grid, teks hanya tampil untuk area kosong selama jam kerja.
  - Formulir zona area kerja ditambah "Beri tahu setelah kosong (menit)", "Waktu tunggu (detik)" dengan keterangan "Area baru dianggap kosong setelah tidak ada orang selama ini", dan "Jam kerja", dengan pilihan "Ikuti jam buka toko".
  - Dialog hapus zona dan kamera menyebut riwayat status ikut terhapus.
  - `CREATED` tetap mencakup semua nama buatan tes, dan teardown menghapus `alerts` milik zona, kamera, dan toko buatan tes.
- [ ] **Step 4:** Jalankan `npm test`, `npm run lint`, `npm run build`, dan `npx playwright test alerts zones`. Expected: PASS.
- [ ] **Step 5:** Periksa tangkapan layar di 1280×720 dan 390×844. Expected: tidak ada geseran ke samping, dan alert tidak menutupi video.
- [ ] **Step 6:** Commit `feat: status area kerja dan alert di website`.

### Task 6: Halaman Pegawai dan Telegram di halaman Akun

**Files:**
- Create: `web/src/pages/StaffPage.tsx`, `web/src/staff/{timeline.ts,timeline.test.ts}`, `web/src/components/TelegramPanel.tsx`, `web/e2e/{staff,telegram}.spec.ts`
- Modify: `web/src/{App.tsx,index.css}`, `web/src/layout/AppLayout.tsx`, `web/src/pages/AccountPage.tsx`

**Interfaces:**
- Consumes: `work-areas/history`, `/api/me/telegram`, `duration`.
- Produces: `segments(periods, start: Date, end: Date) -> {status: 'occupied' | 'empty' | 'unknown'; left: number; width: number}[]` dalam persen, dengan celah menjadi `unknown`

- [ ] **Step 1:** Tulis `timeline.test.ts`: celah menjadi `unknown`, periode dipotong ke awal dan akhir, dan jumlah lebarnya 100. Jalankan. Expected: FAIL.
- [ ] **Step 2:** Tulis tes Chrome:
  - `staff.spec.ts`: admin melihat persentase, garis waktu, dan daftar kejadian. Hari tanpa data menampilkan "Belum ada data", bukan 0%. Pegawai tidak melihat menunya dan dialihkan jika membuka alamatnya.
  - `telegram.spec.ts`, dengan jawaban API dipalsukan: belum disiapkan, belum terhubung, terhubung, dan terputus karena bot diblokir.
- [ ] **Step 3:** Implementasikan:

```
 Pegawai                          [<] Kamis, 24 Des 2026 [>]
 Kasir   ████████░░██████////████   terisi 84%
         08.00      12.00      16.00
 Kejadian kosong
 Kasir   10.12-10.21   9 menit
```

  - Persentase = terisi / (terisi + kosong). Waktu tidak diketahui tidak dihitung, digambar bergaris, dan lamanya ditulis di bawah garis waktu.
  - Garis waktu punya keterangan teks yang setara untuk pembaca layar.
  - Label "Data contoh" tampil jika `sample` bernilai benar, walaupun mesin sedang memakai data asli.
  - Panel Telegram: "Hubungkan Telegram" membuka tautan di tab baru, lalu halaman memeriksa statusnya tiap 3 detik sampai terhubung. Sesudahnya ada sakelar notifikasi dan "Putuskan".
- [ ] **Step 4:** Jalankan `npm test`, `npm run lint`, `npm run build`, dan `npx playwright test staff telegram`. Expected: PASS.
- [ ] **Step 5:** Commit `feat: halaman pegawai dan sambungan telegram`.

### Task 7: Uji akhir, dokumen, dan hasil untuk bab 4

**Files:**
- Create: `docs/hasil/fase-4-area-kerja.md`, `docs/hasil/gambar/fase-4-{live,alert,pegawai,telegram}.png`
- Modify: `web/e2e/access.spec.ts`, `docs/hasil/fase-2-hak-akses.md`, `docs/rencana/README.md`, `README.md`

- [ ] **Step 1:** Tambah ke `access.spec.ts`: admin Toko B meminta status, riwayat, dan alert Toko A (404 semua). Pegawai meminta riwayat dan menandai alert di tokonya (403).
- [ ] **Step 2:** Jalankan semua tes sekali, berurutan, karena laptop mudah panas. Expected: PASS. Kegagalan `measure-sync` dicatat apa adanya.
- [ ] **Step 3:** Jalankan skenario rancangan bagian 12 nomor 2 dengan layanan asli dan catat waktunya: keluar sebentar, keluar melewati batas, kembali, dan kamera dicabut.
- [ ] **Step 4:** Uji Telegram asli bersama Nadhif, setelah `TELEGRAM_BOT_TOKEN` diisi: hubungkan akun, terima alert, terima "terisi kembali", lalu putuskan internet backend 2 menit saat alert muncul. Expected: pesan sampai satu kali setelah internet pulih. Jika token belum ada, tulis "belum diuji" di dokumen hasil.
- [ ] **Step 5:** Tulis hasilnya dan ambil tangkapan layar tanpa nama pengguna atau nomor Telegram. Tambahkan cara membuat bot ke `README.md`, dan tandai Fase 4 di `docs/rencana/README.md`.
- [ ] **Step 6:** Commit `docs: hasil fase 4`.

## Di luar fase ini

- Alert antrean, analitik pelanggan, dan halaman Ringkasan (Fase 5).
- Tren per shift dan ekspor (Fase 6).
- Ketepatan lama kosong terhadap pencatatan manual (rancangan bagian 12 nomor 3) menunggu deteksi asli di PC lab. Data contoh tidak bisa dipakai untuk itu.
