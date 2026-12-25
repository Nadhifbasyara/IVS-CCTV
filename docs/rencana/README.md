# Rencana Kerja: IVS Restoran dan Kafe

**Spec:** [`../rancangan.md`](../rancangan.md). Kode ditulis Claude. PC server RTX 5060 sementara di lab.

## Urutan fase

Setiap fase berakhir dengan sesuatu yang bisa dicoba. Rencana rinci suatu fase ditulis tepat sebelum fase itu dikerjakan, karena hasil Fase 1 menentukan isi fase berikutnya.

| Fase | Hasil yang bisa dicoba | Tempat | Rencana rinci |
|---|---|---|---|
| 1. Percobaan satu kamera | Video live dengan kotak yang pas di browser, dan selisihnya terukur | Laptop (selesai), lalu PC lab (menunggu) | [fase-1](fase-1-percobaan-satu-kamera.md) |
| 2. Fondasi | Login, toko, tiga peran, pengaturan kamera, mode data contoh | Laptop (selesai) | [fase-2](fase-2-fondasi.md) |
| 3. Live dan zona | Menggambar zona di browser (grid 9 kamera sudah dibuat di akhir Fase 2) | Laptop (selesai) | [fase-3](fase-3-live-dan-zona.md) |
| 4. Area kerja dan alert | Status terisi/kosong, alert di website dan Telegram | Laptop (selesai, Telegram asli belum diuji) | [fase-4](fase-4-area-kerja-dan-alert.md) |
| 5. Analitik pelanggan | YOLO + ByteTrack, format modul v1.1, pengunjung, meja, antrean, heatmap, Ringkasan | Laptop, PC lab | Setelah Fase 4 |
| 6. Laporan | Ekspor CSV dan PDF | Laptop | Setelah Fase 5 |
| 7. Akses internet | Website dan video dibuka dari data seluler, kamera toko lewat VPN | PC lab, VPS bila perlu | Setelah Fase 6 |
| 8. Jalur A dan pengujian akhir | Data uji untuk bab 4 | PC lab | Setelah Fase 7 |

## Yang perlu disiapkan Nadhif

| Kebutuhan | Untuk fase |
|---|---|
| Docker Desktop menyala di laptop | 1 |
| Akses ke PC lab, dengan Docker dan `nvidia-container-toolkit` | 1 |
| Cara memindahkan kode ke PC lab (misalnya repo GitHub privat) | 1 |
| Persetujuan dosen pembimbing atas perubahan di bagian 13 rancangan | Sebelum Fase 2 |
| Token bot dari @BotFather, disimpan di `.env` dan tidak dikirim lewat chat | 4 |
| Bobot YOLO11m dan dokumen kontrak modul v1.1 dari aplikasi lama | 5 |
| Info jaringan lab: IP publik, izin membuka port, izin kampus | 7 |

## Global Constraints

Berlaku untuk semua fase.

- Bahasa tampilan dan pesan error: Indonesia. Nama variabel, fungsi, dan file kode: Inggris.
- Struktur: `engine/` (Python, analitik), `backend/` (FastAPI), `web/` (React + TypeScript + Vite), `infra/` (konfigurasi). Semua dijalankan dengan Docker Compose.
- Tes Python dijalankan di dalam container (Python 3.12), bukan dengan Python di laptop.
- Waktu disimpan dan dikirim sebagai UTC. Di jaringan memakai milidetik Unix (`t_ms`). Tampilan memakai zona waktu toko.
- Koordinat kotak bernilai 0–1, dengan `x` dan `y` pada pojok kiri atas.
- MediaMTX satu-satunya yang terhubung ke kamera, dengan `useAbsoluteTimestamp: false`. Dengan begitu browser dan mesin analitik memakai jam yang sama, yaitu jam MediaMTX, walaupun jam kamera salah.
- Video ke browser: H.264 tanpa B-frame.
- Video tidak pernah disimpan.
- Alamat RTSP, token, dan kata sandi hanya ada di `.env` atau database. `.env` tidak masuk git.
- Kamera mati tidak pernah dicatat sebagai area kosong.
- DeepStream 9.2, driver NVIDIA minimal 595.58.03. Driver PC lab menurut buku TA adalah 595.99.02.
