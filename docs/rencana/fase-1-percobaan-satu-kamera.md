# Fase 1: Percobaan Satu Kamera - Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Membuktikan bahwa kotak deteksi bisa digambar di browser tepat di atas video WebRTC, dengan selisih terukur paling banyak 300 ms, lalu menjalankannya dengan DeepStream di PC lab.

**Architecture:** MediaMTX membagikan satu aliran ke mesin analitik (RTSP) dan browser (WebRTC). Keduanya menghitung waktu tiap frame dari jam MediaMTX, sehingga kotak dan frame dicocokkan berdasarkan waktu. Di laptop, detektor kotak merah menggantikan DeepStream supaya selisihnya bisa diukur otomatis.

**Tech Stack:** MediaMTX v1.23.0, GStreamer 1.24 + PyGObject, FastAPI, React + TypeScript + Vite, Vitest, Playwright (Google Chrome), DeepStream 9.2.

**Spec:** [`../rancangan.md`](../rancangan.md), bagian 5 dan 6.

## Global Constraints

Lihat [README](README.md#global-constraints). Khusus fase ini:

- Lulus jika **p90 selisih ≤ 300 ms** pada pengukuran 60 detik. Median dan p95 ikut dilaporkan.
- Format paket kotak: `{"camera": str, "t_ms": int, "boxes": [{"x","y","w","h","conf": float, "track_id": int|null, "zone": str|null}]}`. Pelacakan dan zona belum ada di fase ini, jadi keduanya `null`.
- Paket tetap dikirim ketika tidak ada orang, dengan `boxes: []`.

> **Perubahan 2026-12-24:** MediaMTX 1.23.0 tidak mendukung `abs-capture-time`. Kotak dicocokkan lewat nomor RTP: paket mendapat `"rtp": int`, `PtsClock.record(pts, ntp, rtp)` menghasilkan `FrameTime(t_ms, rtp)`, `rtpDeltaMs` menggantikan `toUnixMs` dan `frameCaptureMs`, dan mode `capture` bernama `exact`. Task 6 juga harus mengisi `rtp`, yang dibaca dari kepala paket sebelum `rtph264depay`. Alasannya di [`../hasil/fase-1-sinkronisasi.md`](../hasil/fase-1-sinkronisasi.md).

## Review Focus

1. **Aliran baru tersambung dan waktu dari RTCP belum datang**: paket tidak dikirim, bukan dikirim dengan waktu salah (Task 2).
2. **Orang keluar dari gambar**: kotak langsung hilang, tidak tertinggal di layar (Task 4).
3. **Browser tanpa waktu capture (Safari, Firefox)**: beralih ke jeda tetap dan memberi tahu pengguna (Task 4).
4. **Kamera putus lalu tersambung lagi**: hitungan waktu dimulai ulang dan kotak kembali pas (Task 2).
5. **Penghitung waktu RTP 32-bit kembali ke nol** (kira-kira tiap 13 jam): kotak tidak melompat (Task 4).

## Struktur file

| File | Tanggung jawab |
|---|---|
| `compose.yaml` | Layanan laptop: mediamtx, publisher, engine, backend, web |
| `compose.gpu.yaml` | Mengganti engine dengan DeepStream di PC lab |
| `infra/mediamtx.yml` | Konfigurasi MediaMTX |
| `engine/ivs_engine/packet.py` | Bentuk paket kotak |
| `engine/ivs_engine/clock.py` | Mengubah waktu frame menjadi waktu Unix |
| `engine/ivs_engine/marker.py` | Detektor kotak merah |
| `engine/ivs_engine/publish.py` | Mengirim paket ke backend, menyambung ulang |
| `engine/ivs_engine/run_marker.py` | Pipeline GStreamer untuk laptop |
| `engine/ivs_engine/run_deepstream.py` | Pipeline DeepStream untuk PC lab |
| `backend/app/main.py`, `backend/app/relay.py` | Meneruskan paket ke browser lewat WebSocket |
| `web/src/live/whep.ts` | Koneksi WebRTC ke MediaMTX |
| `web/src/live/sync.ts` | Mencocokkan kotak dengan frame |
| `web/src/live/LivePlayer.tsx` | Video, kotak, dan status |
| `web/e2e/measure-sync.spec.ts` | Pengukur selisih otomatis |

---

### Task 1: Repo dan video live di browser

**Files:**
- Create: `.gitignore`, `.env.example`, `compose.yaml`, `infra/mediamtx.yml`, `web/` (Vite `react-ts`), `web/src/live/whep.ts`, `web/src/live/LivePlayer.tsx`
- Test: `web/e2e/live.spec.ts`

**Interfaces:**
- Produces: `connectWhep(url: string, video: HTMLVideoElement): Promise<RTCPeerConnection>`; `<LivePlayer camera={string} />`; aliran MediaMTX `marker` dan `resto1`.

- [x] **Step 1:** `git init`. `.gitignore` memuat `.env`, `node_modules/`, `media/`, `*.engine`, `__pycache__/`. Commit `docs/`.
- [x] **Step 2:** Tulis `infra/mediamtx.yml`: path `marker` dan `resto1` dengan `source: publisher`, `pathDefaults.useAbsoluteTimestamp: false`, `webrtcAdditionalHosts: [127.0.0.1]`, UDP 8189.
- [x] **Step 3:** Tulis `compose.yaml` dengan `bluenviron/mediamtx:1.23.0` dan dua layanan `publisher` ffmpeg. Aliran `marker`: 1280×720, 15 FPS, latar abu-abu, kotak merah 100×100 di `y=310`, `x=mod(t*200,1180)` (200 piksel per detik). Aliran `resto1`: `media/resto1.mp4` diulang terus. Encode keduanya `libx264 -bf 0 -g 30 -b:v 2M`.
- [x] **Step 4:** Tulis tes Playwright `live.spec.ts` (`channel: 'chrome'`) yang membuka `/?camera=marker`, lalu memastikan `video.videoWidth === 1280` dan `currentTime` bertambah dalam 10 detik.
- [x] **Step 5:** Jalankan `npx playwright test live`. Expected: FAIL karena pemutar belum ada.
- [x] **Step 6:** Tulis `connectWhep`: transceiver `recvonly`, POST SDP ke `http://localhost:8889/<camera>/whep`, pasang jawabannya. Pastikan alamat WHEP benar dengan melihat log MediaMTX. Lempar `Error("Video tidak bisa dibuka")` jika status bukan 201.
- [x] **Step 7:** Tulis `LivePlayer` yang memutar video tanpa suara dan menyambung ulang setiap 3 detik jika koneksi `failed`.
- [x] **Step 8:** `docker compose up -d`, lalu `npx playwright test live`. Expected: PASS untuk `marker` dan `resto1`.
- [x] **Step 9:** Commit `feat: tampilkan video live lewat WebRTC`.

### Task 2: Mesin analitik laptop dengan waktu frame yang benar

**Files:**
- Create: `engine/Dockerfile` (Ubuntu 24.04, GStreamer 1.24, PyGObject, numpy, websockets, pytest), `engine/ivs_engine/{packet,clock,marker,publish,run_marker}.py`
- Test: `engine/tests/test_packet.py`, `test_clock.py`, `test_marker.py`

**Interfaces:**
- Produces:
  - `Box(x, y, w, h, conf, track_id=None, zone=None)` dan `BoxPacket(camera: str, t_ms: int, boxes: tuple[Box, ...])` dengan `to_json() -> str`
  - `ntp_ns_to_unix_ms(ntp_ns: int) -> int`
  - `PtsClock.record(pts_ns: int, ntp_ns: int | None) -> None`, `PtsClock.lookup(pts_ns: int) -> int | None`
  - `find_red_square(rgb: numpy.ndarray) -> Box | None`
  - `async publish(queue: asyncio.Queue[BoxPacket], url: str) -> None`

- [x] **Step 1: Tulis tes yang gagal**

```python
def test_empty_packet_keeps_boxes_list():
    assert json.loads(BoxPacket("a", 5, ()).to_json()) == {"camera": "a", "t_ms": 5, "boxes": []}

def test_ntp_epoch():
    assert ntp_ns_to_unix_ms(2_208_988_800 * 10**9 + 1_500_000_000) == 1500

def test_unknown_before_sender_report():
    c = PtsClock(); c.record(0, None)
    assert c.lookup(0) is None

def test_lookup_exact_and_unknown():
    c = PtsClock(); c.record(1_000, NTP0)
    assert c.lookup(1_000) == ntp_ns_to_unix_ms(NTP0)
    assert c.lookup(9_000_000_000) is None

def test_reconnect_resets_clock():
    c = PtsClock(); c.record(50 * 10**9, NTP0); c.record(0, NTP0 + 10**9)
    assert c.lookup(50 * 10**9) is None
    assert c.lookup(0) == ntp_ns_to_unix_ms(NTP0 + 10**9)

def test_find_red_square():
    img = np.full((720, 1280, 3), 128, np.uint8); img[310:410, 640:740] = (255, 0, 0)
    b = find_red_square(img)
    assert abs(b.x - 0.5) < 0.005 and abs(b.w - 100 / 1280) < 0.005

def test_no_square():
    assert find_red_square(np.full((720, 1280, 3), 128, np.uint8)) is None
```

- [x] **Step 2:** `docker compose run --rm engine pytest`. Expected: FAIL (modul belum ada).
- [x] **Step 3:** Implementasikan `packet.py`, `clock.py`, `marker.py`. `PtsClock` menyimpan 300 frame terakhir, mencocokkan PTS dengan toleransi 5 ms, dan mengosongkan isinya jika PTS mundur lebih dari 1 detik.
- [x] **Step 4:** Jalankan tes lagi. Expected: PASS.
- [x] **Step 5:** Tulis `run_marker.py`: `rtspsrc add-reference-timestamp-meta=true protocols=tcp ! rtph264depay ! h264parse ! avdec_h264 ! videoconvert ! RGB ! appsink`. Probe setelah depay membaca `buffer.get_reference_timestamp_meta(Gst.Caps("timestamp/x-ntp"))` dan mengisi `PtsClock`. Frame dengan waktu `None` tidak dikirim. Jika pipeline error atau 5 detik tanpa frame, pipeline dibuat ulang.
- [x] **Step 6:** Tulis `publish.py`: mengirim ke `ws://backend:8000/ws/ingest?token=$INGEST_TOKEN`, menyambung ulang setelah 1 detik, dan membuang paket lama jika antrean lebih dari 30.
- [x] **Step 7:** Jalankan engine dengan `LOG_PACKETS=1`. Expected: sekitar 15 paket per detik dan `t_ms` berselisih kurang dari 2 detik dari jam container MediaMTX. Mulai ulang `publisher`. Expected: paket kembali dalam 10 detik.
- [x] **Step 8:** Commit `feat: mesin analitik laptop dengan waktu frame`.

### Task 3: Backend penerus kotak

**Files:**
- Create: `backend/Dockerfile` (python:3.12-slim), `backend/app/main.py`, `backend/app/relay.py`
- Test: `backend/tests/test_relay.py`

**Interfaces:**
- Consumes: JSON `BoxPacket` dari Task 2.
- Produces: `WS /ws/ingest?token=`, `WS /ws/boxes/{camera}`, `GET /api/health` → `{"status":"ok"}`.

- [x] **Step 1:** Tulis tes dengan `TestClient`:
  - `test_viewer_gets_only_its_camera`: penonton `a` menerima paket `a` dan tidak menerima paket `b`.
  - `test_wrong_token_rejected`: ditutup dengan kode 1008.
  - `test_bad_packet_ignored`: JSON rusak tidak memutus koneksi, dan paket sah berikutnya tetap diteruskan.
  - `test_slow_viewer_drops_oldest`: antrean berkapasitas 30 yang diberi 40 paket berisi paket ke-11 sampai ke-40.
- [x] **Step 2:** `docker compose run --rm backend pytest`. Expected: FAIL.
- [x] **Step 3:** Implementasikan `Relay` dengan `subscribe(camera) -> asyncio.Queue[str]`, `unsubscribe(camera, queue)`, `publish(camera, message)`, lalu endpoint-nya. Paket divalidasi dengan Pydantic.
- [x] **Step 4:** Jalankan tes. Expected: PASS.
- [x] **Step 5:** Commit `feat: teruskan kotak deteksi ke browser`.

### Task 4: Kotak yang sinkron di browser

**Files:**
- Create: `web/src/live/sync.ts`, `web/src/live/sync.test.ts`
- Modify: `web/src/live/whep.ts`, `web/src/live/LivePlayer.tsx`

**Interfaces:**
- Consumes: `WS /ws/boxes/{camera}`.
- Produces:
  - `toUnixMs(ts: number): number`
  - `frameCaptureMs(ref: {rtp: number; captureMs: number}, frameRtp: number): number`
  - `class BoxBuffer { push(p: BoxPacket): void; at(tMs: number, toleranceMs = 150): BoxPacket | null; newest(): BoxPacket | null }`
  - `window.__ivsDebug: {mode: 'capture' | 'fixed', box: Box | null}`, diisi tiap frame, hanya di mode pengembangan

- [x] **Step 1: Tulis tes yang gagal**

```ts
test('waktu NTP dan Unix sama-sama diterima', () => {
  expect(toUnixMs(2208988800000 + 1.8e12)).toBe(1.8e12)
  expect(toUnixMs(1.8e12)).toBe(1.8e12)
})
test('RTP kembali ke nol tidak membuat waktu melompat', () => {
  expect(frameCaptureMs({ rtp: 2 ** 32 - 4500, captureMs: 1000 }, 4500)).toBe(1100)
})
test('frame sebelum acuan', () => {
  expect(frameCaptureMs({ rtp: 9000, captureMs: 1000 }, 0)).toBe(900)
})
test('memilih paket terdekat, dan null di luar toleransi', () => {
  const b = new BoxBuffer(); b.push(pkt(1000)); b.push(pkt(1100))
  expect(b.at(1080)?.t_ms).toBe(1100)
  expect(b.at(1300)).toBeNull()
})
test('paket kosong menghapus kotak', () => {
  const b = new BoxBuffer(); b.push(pkt(1000, [box])); b.push(pkt(1066, []))
  expect(b.at(1070)?.boxes).toEqual([])
})
```

- [x] **Step 2:** `npx vitest run`. Expected: FAIL.
- [x] **Step 3:** Implementasikan `sync.ts`. RTP video berjalan 90 kHz. `BoxBuffer` menyimpan 10 detik terakhir dan mengurutkan berdasarkan `t_ms`.
- [x] **Step 4:** `npx vitest run`. Expected: PASS.
- [x] **Step 5:** Di `whep.ts`, sebelum membuat offer, aktifkan ekstensi `http://www.webrtc.org/experiments/rtp-hdrext/abs-capture-time` lewat `setHeaderExtensionsToNegotiate` jika tersedia. Set `receiver.jitterBufferTarget = 400` supaya kotak sempat tiba sebelum frame-nya tampil.
- [x] **Step 6:** Di `LivePlayer`, gambar kotak pada canvas di dalam `requestVideoFrameCallback`. Acuan waktu dari `getSynchronizationSources()` (`rtpTimestamp`, `captureTimestamp`), dan waktu frame dari `metadata.rtpTimestamp`.
- [x] **Step 7:** Jika `captureTimestamp` tidak tersedia setelah 5 detik, beralih ke mode `fixed`: gambar paket pada `newest().t_ms - jeda`, dengan pengatur jeda 0–2000 ms yang tersimpan per kamera di `localStorage`. Tampilkan "Sinkronisasi perkiraan: atur jeda jika kotak tidak pas".
- [x] **Step 8:** Tes Playwright: hapus `RTCRtpReceiver.prototype.getSynchronizationSources` lewat `addInitScript`. Expected: pesan "Sinkronisasi perkiraan" muncul dan video tetap berjalan.
- [x] **Step 9:** Commit `feat: gambar kotak sesuai waktu frame`.

### Task 5: Ukur selisih secara otomatis

**Files:**
- Create: `web/e2e/measure-sync.spec.ts`, `docs/hasil/fase-1-sinkronisasi.md`

**Interfaces:**
- Consumes: `window.__ivsDebug`, aliran `marker`.

- [x] **Step 1:** Tulis pengukur: selama 60 detik, pada tiap frame, baca posisi kotak merah asli dari piksel video, bandingkan dengan `__ivsDebug.box`, lalu hitung `selisih_ms = |x_asli - x_kotak| / 200 * 1000`. Abaikan frame saat kotak merah berada kurang dari 100 piksel dari tepi lintasan. Frame tanpa kotak dihitung terpisah.
- [x] **Step 2:** `npx playwright test measure-sync`. Expected: lebih dari 600 sampel, p90 ≤ 300 ms, frame tanpa kotak kurang dari 5%.
- [x] **Step 3:** Pastikan pengukurnya benar: tambahkan 500 ms ke `t_ms` di engine lewat `DEBUG_OFFSET_MS=500`. Expected: pengukuran gagal.
- [x] **Step 4:** Ulangi dengan mode `fixed`, lalu catat median, p90, dan p95 kedua mode di `docs/hasil/fase-1-sinkronisasi.md`.
- [x] **Step 5:** Commit `test: ukur selisih kotak dan video`.

### Task 6: DeepStream di PC lab

Perlu PC RTX 5060. Dikerjakan langsung di PC itu, atau Nadhif menjalankan perintahnya dan mengirim hasilnya.

**Files:**
- Create: `compose.gpu.yaml`, `engine/Dockerfile.deepstream`, `engine/ivs_engine/run_deepstream.py`, `docs/hasil/fase-1-deepstream.md`

**Interfaces:**
- Consumes: `BoxPacket`, `PtsClock`, `publish` dari Task 2.

- [ ] **Step 1:** Periksa PC: `nvidia-smi` (driver minimal 595.58.03) dan `docker run --rm --gpus all ghcr.io/nvidia/deepstream:9.2-triton-multiarch nvidia-smi`. Expected: RTX 5060 terlihat di dalam container.
- [ ] **Step 2:** Di dalam container, catat ke `docs/hasil/fase-1-deepstream.md`: atribut `FrameMetadata` dan `ObjectMetadata` dari `pyservicemaker`, apakah `pyds` bisa di-import, lokasi `resnet18_trafficcamnet_pruned.onnx`, dan isi file labelnya. Dokumentasi NVIDIA tidak menyebutkan rincian ini.
- [ ] **Step 3:** Pilih cara membaca waktu frame, dengan urutan ini: (a) `pyservicemaker` dengan `ntp_timestamp` dan `attach-sys-ts=false`, jika nilainya berselisih kurang dari 50 ms dari `PtsClock`; (b) `pyservicemaker` dengan PTS frame dan `PtsClock`; (c) `pyds` dengan PTS dan `PtsClock`. `pyds` sudah berstatus *deprecated*, jadi dipakai terakhir. Catat pilihan dan alasannya.
- [ ] **Step 4:** Tulis `run_deepstream.py`: `rtspsrc → rtph264depay → h264parse → nvv4l2decoder → nvstreammux → nvinfer (TensorRT FP16) → fakesink`. Hanya kelas orang yang dikirim, dengan `conf ≥ 0.4`. Model bawaan ini hanya untuk percobaan dan diganti YOLO di Fase 5.
- [ ] **Step 5:** Jalankan `docker compose -f compose.yaml -f compose.gpu.yaml up` dengan aliran `resto1`. Expected: kotak mengikuti orang di browser, dan log menunjukkan paket minimal 10 per detik.
- [ ] **Step 6:** Catat jeda paket (jam server dikurangi `t_ms`) selama 5 menit. Expected: p95 di bawah 400 ms, yaitu sama dengan `jitterBufferTarget`. Jika lebih, naikkan targetnya dan catat.
- [ ] **Step 7:** Ambil 10 tangkapan layar saat orang bergerak. Expected: kotak menempel pada orangnya. Tangkapan layar yang memperlihatkan wajah tidak dimasukkan ke git.
- [ ] **Step 8:** Buka dari HP di jaringan lab, dengan alamat PC ditambahkan ke `webrtcAdditionalHosts`. Catat browser dan mode sinkronisasinya.
- [ ] **Step 9:** Commit `feat: pipeline DeepStream satu kamera`.

### Task 7: Keputusan akhir Fase 1

**Files:**
- Modify: `docs/hasil/fase-1-sinkronisasi.md`, `docs/rancangan.md` (bagian 6)

- [ ] **Step 1:** Tulis ringkasan hasil: angka selisih, cara membaca waktu, versi yang dipakai, dan masalah yang ditemukan.
- [ ] **Step 2:** Tentukan: **lanjut** jika p90 ≤ 300 ms dan Task 6 berhasil. Jika tidak, bahas cara B untuk kamera yang diperbesar dengan Nadhif sebelum Fase 2.
- [ ] **Step 3:** Perbarui bagian 6 rancangan dengan cara yang terbukti berhasil, lalu commit `docs: hasil percobaan satu kamera`.

## Di luar fase ini

Login, izin menonton video, database, zona, pelacakan orang, dan akses internet belum ada. Jadi versi ini **hanya boleh dijalankan di jaringan lokal**.
