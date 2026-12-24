# Fase 2: Fondasi - Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pengguna bisa login, melihat video kamera tokonya sendiri, dan mengatur toko, kamera, serta akun sesuai perannya, dengan mode data contoh yang berjalan penuh di laptop.

**Architecture:** Backend FastAPI menyimpan pengaturan di PostgreSQL dan memeriksa hak akses di setiap permintaan. MediaMTX menanyakan izin setiap sambungan video ke backend, dan backend mendaftarkan kamera ke MediaMTX lewat Control API. Mesin data contoh membaca daftar kamera dari backend lalu mengirim kotak buatan dengan nomor RTP asli.

**Tech Stack:** FastAPI, SQLAlchemy 2.1 (sinkron) + psycopg 3, Alembic, PostgreSQL 16, argon2-cffi, React + React Router 8, MediaMTX 1.23.0.

**Spec:** [`../rancangan.md`](../rancangan.md), bagian 5, 9, 10, 11, dan 12.

## Global Constraints

Lihat [README](README.md#global-constraints). Khusus fase ini:

- Hak akses diperiksa di backend, termasuk untuk WebSocket dan video. Menyembunyikan menu tidak dihitung sebagai pengamanan.
- Data milik toko lain dijawab **404**. Data toko sendiri yang tidak boleh diubah perannya dijawab **403**. Belum login dijawab **401**.
- Alamat RTSP tidak pernah ada di jawaban API, pesan error, atau log. API hanya mengembalikan `host`.
- Pesan error API berbentuk `{"detail": "<kalimat Indonesia>"}` dan tidak memuat ulang isian pengguna.
- Backend berjalan sebagai **satu proses**, karena tiket video dan daftar penonton disimpan di memori.
- Port yang dibuka ke laptop hanya web (5173), WHEP (8889), dan UDP 8189, semuanya di `127.0.0.1`. Port 8000 dan 8554 ditutup.
- Commit hanya lokal, tanpa push dan tanpa baris `Co-Authored-By`.

## Keputusan yang perlu dicek Nadhif

Rancangan belum mengatur hal-hal ini. Nilai di bawah dipakai kecuali kamu mengubahnya.

| Hal | Pilihan |
|---|---|
| Login memakai | Username dan kata sandi, minimal 8 karakter. Tanpa email |
| Lama login | 30 hari sejak masuk, lalu masuk lagi (diputuskan Nadhif) |
| Salah kata sandi | 5 kali dalam 15 menit untuk username dan alamat IP yang sama, lalu ditolak sampai jendela 15 menit itu lewat |
| Lupa kata sandi | Admin mengganti kata sandi pegawai, superadmin mengganti milik siapa saja. Superadmin yang lupa memakai perintah di server |
| Superadmin pertama | Dibuat lewat perintah di server, bukan lewat website |
| Akun dan toko | Dinonaktifkan, tidak dihapus, supaya riwayatnya utuh. Kamera boleh dihapus |
| Data toko (nama, alamat, jam buka) | Hanya superadmin yang mengubah |

## Review Focus

1. **Hak pengguna dicabut saat sedang menonton** (akun atau toko dinonaktifkan): video dan kotak terputus dalam 5 detik, bukan menunggu login habis (Task 5).
2. **MediaMTX dimulai ulang**: semua kamera terdaftar lagi dalam 15 detik tanpa menyentuh website, karena pengaturan lewat API hilang saat restart (Task 4).
3. **Admin memasukkan alamat RTSP yang menunjuk ke MediaMTX sendiri** untuk mengintip kamera toko lain: ditolak MediaMTX karena jalur RTSP memerlukan sandi mesin analitik (Task 5).
4. **Nama kamera sama di dua toko, atau alamat RTSP dengan karakter khusus di sandinya** (`p@ss#1` yang sudah di-*encode*): keduanya diterima dan kameranya tetap tersambung (Task 4).
5. **Login habis saat halaman terbuka**: pengguna dibawa ke halaman login dengan pesan "Sesi habis, silakan masuk lagi", bukan halaman kosong (Task 7).

## Batas yang diterima

- Selama backend mati, video dan mesin analitik yang sudah tersambung tetap berjalan, tetapi sambungan **baru** ditolak karena izinnya ditanyakan ke backend. Ditinjau lagi di Fase 4, ketika analitik mulai menulis ke database.
- Sesudah backend dimulai ulang, daftar penonton di memori hilang. Penonton lama paling lama terputus saat `expireAt` tercapai, yaitu 1 jam.

## Struktur file

| File | Tanggung jawab |
|---|---|
| `backend/app/settings.py` | Membaca variabel lingkungan |
| `backend/app/db.py`, `models.py`, `migrations/` | Koneksi, tabel, dan perubahan skema |
| `backend/app/security.py` | Hash kata sandi dan token |
| `backend/app/access.py` | Satu-satunya tempat aturan peran |
| `backend/app/routes/{auth,stores,users,cameras,live,internal}.py` | Endpoint |
| `backend/app/media.py` | Klien Control API MediaMTX dan penyelaras kamera |
| `backend/app/viewers.py` | Tiket video, daftar penonton, dan pemutusan |
| `backend/app/analytics_status.py` | Status analitik: berjalan, data contoh, atau berhenti |
| `backend/app/cli.py` | Superadmin pertama dan data awal laptop |
| `engine/ivs_engine/{pipeline,cameras,sample,run_laptop}.py` | Banyak kamera dan data contoh. `run_marker.py` dilebur ke sini |
| `web/src/{api,session,layout}`, `web/src/pages/` | Klien API, status login, kerangka, dan halaman |

---

### Task 1: Database dan tabel

**Files:**
- Create: `backend/app/{settings,db,models}.py`, `backend/alembic.ini`, `backend/migrations/`, `backend/tests/conftest.py`, `backend/tests/test_models.py`
- Modify: `compose.yaml`, `.env.example`, `backend/requirements.txt`, `backend/Dockerfile`

**Interfaces:**
- Produces:
  - `Settings(database_url, ingest_token, media_token, cookie_secure: bool)` dan `load_settings() -> Settings`, yang gagal dengan nama variabelnya jika ada yang kosong
  - `Role` = `superadmin | admin | employee`
  - `Store(id, name, address, opens_at, closes_at, timezone, active, created_at)`
  - `User(id, name, username, password_hash, role, store_id, active, created_at)`
  - `LoginSession(token_hash, user_id, created_at, expires_at)`, `LoginAttempt(id, username, ip, at)`
  - `Camera(id, store_id, name, rtsp_url, enabled, created_at)` dengan `path -> str` bernilai `cam-<id>`
  - Fixture tes: `db` (Session), `client` (TestClient), `make_store`, `make_user`, `make_camera`

- [ ] **Step 1:** Tambah layanan `db` (`postgres:16-alpine`, volume `db_data`, tanpa port ke laptop, `healthcheck` `pg_isready`). `backend` menunggu `service_healthy`. `.env.example` memuat `POSTGRES_PASSWORD`, `INGEST_TOKEN`, `MEDIA_TOKEN`, `PUBLISH_PASSWORD`, `SEED_PASSWORD`.
- [ ] **Step 2:** Tulis tes. Tes memakai database `ivs_test` di server yang sama, dibuat oleh `conftest.py` dengan migrasi, dan semua tabel dikosongkan sebelum tiap tes:
  - `test_username_unique_ignoring_case`: `Budi` dan `budi` ditolak.
  - `test_superadmin_has_no_store` dan `test_admin_needs_store`: dilanggar menghasilkan `IntegrityError` dari `CHECK ((role = 'superadmin') = (store_id IS NULL))`.
  - `test_camera_name_unique_per_store`: nama sama ditolak di satu toko, diterima di dua toko.
  - `test_models_match_migrations`: `alembic.autogenerate.compare_metadata` menghasilkan daftar kosong.
- [ ] **Step 3:** `docker compose run --rm backend python -m pytest`. Expected: FAIL (modul belum ada).
- [ ] **Step 4:** Implementasikan model dan migrasi pertama. Semua waktu `timestamptz`, `timezone` default `Asia/Jakarta`, `username` disimpan huruf kecil.
- [ ] **Step 5:** Perintah container menjadi `alembic upgrade head` lalu `uvicorn`. Jalankan tes. Expected: PASS.
- [ ] **Step 6:** Commit `feat: database toko, pengguna, dan kamera`.

### Task 2: Login dan aturan peran

**Files:**
- Create: `backend/app/{security,access,cli}.py`, `backend/app/routes/auth.py`, `backend/tests/test_auth.py`, `backend/tests/test_access.py`
- Modify: `backend/app/main.py`

**Interfaces:**
- Consumes: model dan fixture Task 1.
- Produces:
  - `hash_password(p) -> str`, `verify_password(hash, p) -> bool`, `new_token() -> tuple[str, str]` (token, hash SHA-256)
  - `current_user(...) -> User` (dependency, juga dipakai WebSocket)
  - `get_store(db, user, store_id, manage: bool) -> Store` dan `get_camera(db, user, camera_id, manage: bool) -> Camera`, keduanya melempar 404 atau 403 sesuai Global Constraints
  - `end_sessions(db, *, user_id=None, store_id=None, except_hash=None) -> list[str]`, mengembalikan hash sesi yang dihapus
  - `POST /api/login {username, password}` dan `GET /api/me` → `{id, name, username, role, store: {id, name} | null}`; `POST /api/logout`; `POST /api/me/password {current, new}`
  - `python -m app.cli create-superadmin <username> <nama>`, sandi diminta lewat `getpass`; username yang sudah ada diganti sandinya
  - Cookie `ivs_session`: `HttpOnly`, `SameSite=Lax`, `Path=/`, 30 hari, `Secure` jika `COOKIE_SECURE=1`

- [ ] **Step 1:** Tulis tes:

```python
@pytest.mark.parametrize("role, own, manage, expected", [
    ("superadmin", False, True, 200),
    ("admin", True, True, 200), ("admin", False, False, 404), ("admin", False, True, 404),
    ("employee", True, False, 200), ("employee", True, True, 403), ("employee", False, False, 404),
])
def test_store_access_matrix(db, make_store, make_user, role, own, manage, expected): ...
```

  - `test_login_sets_httponly_cookie`, `test_me_without_login_is_401`, `test_logout_ends_session`, `test_expired_session_is_401`
  - `test_wrong_password_and_unknown_user_look_the_same`: status 401 dan isi jawabannya identik, "Username atau kata sandi salah".
  - `test_sixth_attempt_blocked`: setelah 5 kali salah, kata sandi benar pun dijawab 429 "Terlalu banyak percobaan. Coba lagi dalam 15 menit". Username lain dari IP yang sama tetap bisa masuk.
  - `test_inactive_user_or_store_cannot_login`: 401 yang sama.
  - `test_change_password_ends_other_sessions`: sesi yang dipakai tetap hidup.
  - `test_database_stores_no_raw_token`
  - `test_validation_error_hides_input`: kata sandi yang dikirim tidak muncul di jawaban 422.
- [ ] **Step 2:** Jalankan. Expected: FAIL.
- [ ] **Step 3:** Implementasikan. Untuk username yang tidak ada, `verify_password` tetap dijalankan terhadap hash tiruan supaya lama jawabannya sama.
- [ ] **Step 4:** Jalankan. Expected: PASS.
- [ ] **Step 5:** Commit `feat: login dan tiga peran`.

### Task 3: Toko dan pengguna

**Files:**
- Create: `backend/app/routes/{stores,users}.py`, `backend/tests/test_stores.py`, `backend/tests/test_users.py`

**Interfaces:**
- Consumes: `current_user`, `get_store`, `end_sessions`.
- Produces:
  - `GET /api/stores` (sesuai hak), `POST /api/stores`, `PATCH /api/stores/{id}` → `StoreOut {id, name, address, opens_at, closes_at, timezone, active}`
  - `GET /api/stores/{id}/users`, `POST /api/stores/{id}/users {name, username, password, role}`, `PATCH /api/users/{id} {name?, active?}`, `POST /api/users/{id}/password {new}` → `UserOut {id, name, username, role, active}`

- [ ] **Step 1:** Tulis tes:
  - `test_only_superadmin_creates_or_edits_store`: admin dan pegawai 403.
  - `test_store_list_is_scoped`: superadmin melihat 2 toko, admin dan pegawai 1.
  - `test_admin_creates_employee_only`: `role=employee` 201, `role=admin` 403, `role=superadmin` 422.
  - `test_admin_cannot_touch_admin_account`: mengubah atau mengganti sandi admin lain di tokonya 403, pegawai toko lain 404.
  - `test_nobody_deactivates_self`: 409 "Akun sendiri tidak bisa dinonaktifkan".
  - `test_deactivating_user_ends_sessions` dan `test_deactivating_store_ends_its_users_sessions`
  - `test_password_reset_ends_all_sessions_of_that_user`
  - `test_duplicate_username_message`: 409 "Username sudah dipakai".
  - `test_unknown_timezone_rejected`: 422.
- [ ] **Step 2:** Jalankan. Expected: FAIL.
- [ ] **Step 3:** Implementasikan kedua router.
- [ ] **Step 4:** Jalankan. Expected: PASS.
- [ ] **Step 5:** Commit `feat: kelola toko dan pengguna`.

### Task 4: Kamera dan pendaftaran ke MediaMTX

**Files:**
- Create: `backend/app/media.py`, `backend/app/routes/cameras.py`, `backend/tests/test_cameras.py`, `backend/tests/test_media.py`
- Modify: `infra/mediamtx.yml` (`api: yes`; port 9997 tidak dibuka ke laptop), `backend/app/main.py`

**Interfaces:**
- Consumes: `get_store`, `get_camera`, `Camera.path`.
- Produces:
  - `GET /api/stores/{id}/cameras`, `POST /api/stores/{id}/cameras {name, rtsp_url}`, `PATCH /api/cameras/{id} {name?, rtsp_url?, enabled?}`, `DELETE /api/cameras/{id}` → `CameraOut {id, name, host, enabled, status: "online" | "offline" | "unknown"}`
  - `class MediaServer` dengan `configured() -> dict[str, str]` (path ke `source`), `put(path, source)`, `remove(path)`, `online() -> set[str]`, `kick(session_id)`
  - `plan_changes(wanted: dict[str, str], actual: dict[str, str]) -> tuple[dict[str, str], set[str]]` (yang dipasang, yang dihapus)
  - `reconcile(db, media)`, dijalankan setelah kamera berubah dan setiap 10 detik

- [ ] **Step 1:** Tulis tes:

```python
def test_plan_changes_touches_only_cam_paths():
    wanted = {"cam-1": "rtsp://a", "cam-2": "rtsp://baru"}
    actual = {"cam-2": "rtsp://lama", "cam-9": "rtsp://c", "test/marker": "publisher"}
    assert plan_changes(wanted, actual) == ({"cam-1": "rtsp://a", "cam-2": "rtsp://baru"}, {"cam-9"})
```

  - `test_rtsp_url_never_returned`: sandi dan alamat lengkap tidak ada di jawaban POST, GET, PATCH, dan 422. `host` bernilai `192.168.1.10`.
  - `test_only_rtsp_addresses`: `http://`, `file://`, dan alamat tanpa host 422 "Alamat harus diawali rtsp:// atau rtsps://".
  - `test_password_with_encoded_characters_kept`: `rtsp://u:p%40ss%231@h/1` diteruskan ke `MediaServer.put` tanpa perubahan.
  - `test_same_camera_name_in_two_stores`: 201 untuk keduanya.
  - `test_employee_cannot_edit_camera` 403, `test_other_store_camera_is_404`
  - `test_disabled_camera_or_store_not_wanted`: `reconcile` menghapus path-nya.
  - `test_camera_saved_when_media_server_down`: 201 dengan `status: "unknown"`.
- [ ] **Step 2:** Jalankan. Expected: FAIL.
- [ ] **Step 3:** Implementasikan dengan Control API `/v3/config/paths/{list,add,replace,delete}` dan `/v3/paths/list`. Path dibuat dengan `source=<rtsp_url>`, `rtspTransport=tcp`, `sourceOnDemand=false`. `useAbsoluteTimestamp` tetap `false` dari `pathDefaults`.
- [ ] **Step 4:** Jalankan. Expected: PASS.
- [ ] **Step 5:** Uji dengan MediaMTX asli: tambah kamera `rtsp://mediamtx:8554/test/marker`, tunggu `online`, lalu `docker compose restart mediamtx`. Expected: `online` lagi dalam 15 detik.
- [ ] **Step 6:** Commit `feat: kelola kamera dan daftarkan ke MediaMTX`.

### Task 5: Izin video dan kotak

**Files:**
- Create: `backend/app/viewers.py`, `backend/app/routes/{live,internal}.py`, `backend/tests/test_live_access.py`
- Modify: `infra/mediamtx.yml` (`authMethod: http`, `authHTTPAddress: http://backend:8000/internal/media/auth`), `compose.yaml` (publisher ke `test/marker` dan `test/resto1` dengan pengguna `publisher`; port 8000 dan 8554 ditutup), `backend/app/main.py`, `engine/ivs_engine/publish.py`

**Interfaces:**
- Consumes: `get_camera`, `end_sessions`, `MediaServer.kick`.
- Produces:
  - `POST /api/cameras/{id}/live` → `{whep_url, token}`. Tiket berlaku 60 detik untuk satu kamera dan satu sesi login
  - `WS /ws/boxes/{camera_id}` memakai cookie login. Ditolak dengan kode 1008
  - `WS /internal/ingest` dan `GET /internal/cameras` → `[{path, rtsp_url}]` dengan `rtsp_url` = `rtsp://mediamtx:8554/<path>`, keduanya memakai header `Authorization: Bearer <INGEST_TOKEN>`. `/ws/ingest?token=` dihapus
  - `class Viewers` dengan `issue_ticket(session_hash, path) -> str`, `redeem(token, path) -> str | None`, `add_media(session_hash, media_id)`, `add_socket(session_hash, ws)`, `disconnect(session_hashes)`
  - `POST /internal/media/auth` menerima isi permintaan MediaMTX (`user, password, token, action, path, protocol, id`)

Aturan `/internal/media/auth`, selain ini dijawab 401:

| Siapa | Syarat | Boleh |
|---|---|---|
| Browser | `token` tiket sah, `protocol=webrtc` | `read` path tiket itu, dengan `{"expireAt": sekarang + 1 jam}` |
| `engine` | sandi `MEDIA_TOKEN`, `protocol=rtsp` | `read` `cam-*` |
| `backend` | sandi `MEDIA_TOKEN` | `api` |
| `publisher` | sandi `PUBLISH_PASSWORD` | `publish` dan `read` `test/*` |

- [ ] **Step 1:** Tulis tes:
  - `test_media_auth_table`: satu kasus boleh dan satu kasus ditolak untuk tiap baris tabel, ditambah tiket kamera A untuk path kamera B, tiket kedaluwarsa, dan `read` RTSP `cam-*` sebagai `publisher`.
  - `test_live_ticket_other_store_is_404`, `test_boxes_socket_other_store_closed_1008`, `test_boxes_socket_without_login_closed_1008`
  - `test_deactivated_user_is_disconnected`: `kick` dipanggil dengan ID media-nya dan WebSocket ditutup.
  - `test_logout_disconnects_only_that_session`
  - `test_disabled_camera_gives_no_ticket`: 409 "Kamera sedang dinonaktifkan".
  - `test_internal_endpoints_need_token`: 401.
- [ ] **Step 2:** Jalankan. Expected: FAIL.
- [ ] **Step 3:** Implementasikan. `disconnect` dipanggil dari semua tempat yang memakai `end_sessions`, dan dari penonaktifan atau penghapusan kamera.
- [ ] **Step 4:** Jalankan. Expected: PASS.
- [ ] **Step 5:** Uji dengan layanan asli. WHEP tanpa token: 401. Kamera dengan alamat `rtsp://mediamtx:8554/cam-1`: tetap `offline`. Tiket sah: 201.
- [ ] **Step 6:** Commit `feat: izin video dan kotak per toko`.

### Task 6: Mode data contoh

**Files:**
- Create: `engine/ivs_engine/{pipeline,cameras,sample,run_laptop}.py`, `engine/tests/test_sample.py`, `engine/tests/test_cameras.py`, `backend/app/analytics_status.py`, `backend/tests/test_analytics_status.py`
- Modify: `engine/ivs_engine/packet.py`, `backend/app/main.py`, `backend/app/cli.py`, `compose.yaml`
- Delete: `engine/ivs_engine/run_marker.py`

**Interfaces:**
- Consumes: `GET /internal/cameras`, `WS /internal/ingest`, `PtsClock`, `find_red_square`.
- Produces:
  - `BoxPacket` mendapat `source: "sample" | "marker" | "deepstream"`
  - `sample_boxes(path: str, t_ms: int) -> tuple[Box, ...]`, hasilnya selalu sama untuk masukan yang sama
  - `changes(running: set[str], wanted: set[str]) -> tuple[set[str], set[str]]` (dimulai, dihentikan), diperiksa tiap 10 detik
  - `ENGINE_MODE=sample` (default, tanpa decode video) atau `marker` (mencari kotak merah di semua kamera)
  - `GET /api/status` → `{"analytics": "live" | "sample" | "stopped"}`. `stopped` jika 10 detik tanpa paket, `marker` dihitung `sample`
  - `python -m app.cli seed-sample`: Toko A dan Toko B, akun `super`, `admin-a`, `pegawai-a`, `admin-b` dengan `SEED_PASSWORD`, kamera "Kamera Uji" (`test/marker`) dan "Area Makan" (`test/resto1`) di Toko A, "Kasir" (`test/resto1`) di Toko B. Aman dijalankan berulang

- [ ] **Step 1:** Tulis tes:
  - `test_sample_boxes_stay_inside_frame`: untuk 60 detik, `0 ≤ x`, `x + w ≤ 1`, begitu juga `y`.
  - `test_sample_people_move_smoothly`: orang yang sama berpindah paling banyak 0,02 dalam 67 ms.
  - `test_sample_person_leaves`: `track_id` 3 tidak ada selama 10 dari setiap 40 detik.
  - `test_changes_starts_and_stops`
  - `test_status_stopped_after_10_seconds`, `test_status_sample_and_live`
  - `test_seed_twice_makes_no_duplicates`
- [ ] **Step 2:** Jalankan tes engine dan backend. Expected: FAIL.
- [ ] **Step 3:** Implementasikan. `pipeline.py` berisi `CameraPipeline` dari `run_marker.py` dengan pilihan tanpa decode, yaitu `appsink` langsung setelah `h264parse`. Satu kamera putus tidak menghentikan kamera lain.
- [ ] **Step 4:** Jalankan. Expected: PASS.
- [ ] **Step 5:** Jalankan dengan data awal. Expected: log engine menunjukkan 3 kamera terbuka, sekitar 15 paket per detik per kamera. Kamera baru lewat API ikut berjalan dalam 15 detik tanpa restart.
- [ ] **Step 6:** Commit `feat: mode data contoh untuk banyak kamera`.

### Task 7: Website: login, kerangka, dan Live

**Files:**
- Create: `web/src/api/client.ts`, `web/src/api/client.test.ts`, `web/src/session/SessionProvider.tsx`, `web/src/layout/AppLayout.tsx`, `web/src/pages/{LoginPage,LivePage,AccountPage}.tsx`, `web/e2e/{login,account}.spec.ts`, `web/e2e/accounts.ts`
- Modify: `web/src/App.tsx`, `web/src/live/{whep,boxes}.ts`, `web/src/live/LivePlayer.tsx`, `web/vite.config.ts` (proxy `/api` dan `/ws` ke backend; `/internal` tidak diteruskan)

**Interfaces:**
- Consumes: endpoint Task 2, 3, 5, dan 6.
- Produces:
  - `api<T>(method, path, body?) -> Promise<T>`, melempar `ApiError(status, message)`; 401 memanggil `onSessionExpired`
  - `useSession() -> {user, store, setStoreId, logout}`. Toko pilihan superadmin tersimpan di `localStorage`
  - `<LivePlayer cameraId={number} name={string} />`, meminta tiket baru pada setiap sambungan
  - `loginAs(page, 'super' | 'admin-a' | 'pegawai-a' | 'admin-b')` untuk tes, sandinya dari `.env`
  - Rute: `/login`, `/live/:cameraId?`, `/akun`. Rute `/` menuju `/live`

- [ ] **Step 1:** Tulis tes:
  - Vitest: `ApiError` memuat `detail` dari server, jaringan putus menjadi "Tidak bisa terhubung ke server", dan 401 memanggil `onSessionExpired`.
  - `login.spec.ts`: sandi salah menampilkan pesan server; `pegawai-a` masuk dan melihat video "Kamera Uji" beserta kotaknya; membuka `/live` tanpa login menuju `/login`, lalu kembali ke halaman semula setelah masuk.
  - `login.spec.ts`: cookie dihapus saat halaman terbuka, lalu kamera lain dipilih. Expected: `/login` dengan "Sesi habis, silakan masuk lagi".
  - `login.spec.ts` ukuran layar 390×844: tidak ada geseran ke samping, dan menu bisa dibuka.
  - `account.spec.ts`: ganti sandi pada akun yang dibuat tes itu sendiri, lalu masuk dengan sandi baru.
- [ ] **Step 2:** Jalankan. Expected: FAIL.
- [ ] **Step 3:** Implementasikan. Kerangka memuat menu sesuai peran, pemilih toko (superadmin saja), nama pengguna, dan tombol keluar. Menu hanya memuat halaman yang sudah ada. Live menampilkan satu kamera dengan daftar kamera di sampingnya; grid dikerjakan di Fase 3.
- [ ] **Step 4:** Tampilkan label tetap "Data contoh" jika `analytics` bernilai `sample`, dan "Analitik berhenti" jika `stopped`, di semua halaman. Diperbarui tiap 10 detik.
- [ ] **Step 5:** Jalankan. Expected: PASS.
- [ ] **Step 6:** Commit `feat: login dan halaman Live`.

### Task 8: Website: pengaturan dan semua toko

**Files:**
- Create: `web/src/pages/{CamerasPage,UsersPage,StoresPage}.tsx`, `web/src/components/{Dialog,FormField}.tsx`, `web/e2e/settings.spec.ts`
- Modify: `web/src/App.tsx`, `web/src/layout/AppLayout.tsx`

**Interfaces:**
- Consumes: endpoint Task 3 dan 4, `api`, `useSession`.
- Produces: rute `/pengaturan/kamera`, `/pengaturan/pengguna` (superadmin dan admin), `/toko` (superadmin).

- [ ] **Step 1:** Tulis tes `settings.spec.ts`. Setiap tes membuat data dengan nama unik:
  - Admin menambah kamera `rtsp://publisher:<sandi>@mediamtx:8554/test/marker`, statusnya menjadi "Tersambung", lalu videonya tampil di Live.
  - Formulir ubah kamera menampilkan kolom alamat kosong dengan "Kosongkan jika tidak diganti". Mengganti nama saja tidak memutus kamera.
  - Hapus kamera meminta konfirmasi yang menyebut nama kameranya.
  - Admin menambah pegawai, pegawai itu bisa masuk, lalu dinonaktifkan dan tidak bisa masuk lagi.
  - Superadmin menambah toko beserta adminnya, dan admin baru hanya melihat toko itu.
  - `pegawai-a` tidak melihat menu Pengaturan, dan membuka `/pengaturan/kamera` langsung menampilkan "Halaman ini tidak tersedia untuk akun Anda".
- [ ] **Step 2:** Jalankan. Expected: FAIL.
- [ ] **Step 3:** Implementasikan. Status kamera ditulis "Tersambung", "Terputus", atau "Belum diketahui". Tiap daftar kosong memuat satu kalimat dan tombol tambah.
- [ ] **Step 4:** Jalankan. Expected: PASS.
- [ ] **Step 5:** Commit `feat: halaman pengaturan dan semua toko`.

### Task 9: Uji hak akses menyeluruh

**Files:**
- Create: `web/e2e/access.spec.ts`, `docs/hasil/fase-2-hak-akses.md`
- Modify: `web/e2e/{live,sync,reconnect,measure-sync}.spec.ts` (login dulu, lalu buka "Kamera Uji"), `README.md`, `docs/rencana/README.md`

**Interfaces:**
- Consumes: semua endpoint, `loginAs`.

- [ ] **Step 1:** Tulis `test_every_api_route_is_guarded` di backend: setiap rute `/api` selain `/api/login` dan `/api/health` dijawab 401 tanpa login. Daftar rute dibaca dari aplikasi, supaya rute baru di fase berikutnya ikut teruji.
- [ ] **Step 2:** Tulis `access.spec.ts` dengan layanan asli:
  - `admin-b` meminta kamera, pengguna, tiket video, dan kotak milik Toko A lewat API: semuanya ditolak.
  - `pegawai-a` mencoba setiap endpoint perubahan di tokonya: 403.
  - Pegawai yang sedang menonton dinonaktifkan: video dan kotak berhenti dalam 5 detik.
- [ ] **Step 3:** Jalankan semua tes. Untuk `sync`, `reconnect`, dan `measure-sync`, engine dijalankan dengan `ENGINE_MODE=marker`. Expected: PASS, p90 mode `exact` tetap ≤ 300 ms.
- [ ] **Step 4:** Tulis tabel hasil uji hak akses di `docs/hasil/fase-2-hak-akses.md` untuk bab 4, dan cara menjalankan (data awal, akun contoh, superadmin pertama) di `README.md`.
- [ ] **Step 5:** Commit `test: hak akses tiga peran`.

## Di luar fase ini

- Grid 9 kamera dan zona (Fase 3); shift, aturan alert, dan Telegram (Fase 4); halaman Ringkasan, Pelanggan, Pegawai, Alert, dan Laporan (Fase 4-6).
- Data contoh fase ini hanya kotak orang. Data contoh untuk grafik dibuat bersama tabelnya di Fase 4 dan 5.
- HTTPS dan akses internet (Fase 7). Sampai saat itu sistem **hanya boleh dijalankan di laptop atau jaringan lokal**.
- Task 6 dan 7 Fase 1 (DeepStream) tetap menunggu PC lab. Mesin DeepStream nanti memakai `GET /internal/cameras`, `/internal/ingest`, dan `source: "deepstream"` dari fase ini.
