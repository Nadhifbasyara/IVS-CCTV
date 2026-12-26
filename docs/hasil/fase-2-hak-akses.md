# Hasil Fase 2: Hak Akses

Diuji pada 24 Desember 2026 di laptop, dengan backend, database, MediaMTX, dan Chrome yang sebenarnya. Kamera berasal dari video yang diputar ulang, dan kotaknya data contoh.

## Hak setiap peran

| Kegiatan | Superadmin | Admin toko | Pegawai |
|---|---|---|---|
| Melihat video dan kotak di tokonya | Ya, semua toko | Ya | Ya |
| Melihat atau mengubah data toko lain | Ya | Tidak | Tidak |
| Menambah, mengubah, menghapus kamera | Ya, semua toko | Ya | Tidak |
| Melihat zona (Fase 3) | Ya, semua toko | Ya | Ya |
| Menggambar, mengubah, menghapus zona (Fase 3) | Ya, semua toko | Ya | Tidak |
| Melihat status area kerja dan alert (Fase 4) | Ya, semua toko | Ya | Ya |
| Melihat riwayat area kerja, menandai alert sudah dibaca (Fase 4) | Ya, semua toko | Ya | Tidak |
| Melihat Ringkasan (Fase 5A) | Ya, semua toko | Ya | Ya |
| Melihat halaman Pelanggan dan heatmap (Fase 5A) | Ya, semua toko | Ya | Tidak |
| Melihat nomor orang di Live (Fase 5A) | Ya, semua toko | Ya | Tidak, nomornya tidak dikirim |
| Menambah dan menonaktifkan pegawai | Ya, semua toko | Ya | Tidak |
| Menambah admin toko | Ya | Tidak | Tidak |
| Menambah dan menonaktifkan toko | Ya | Tidak | Tidak |
| Mengganti kata sandi sendiri | Ya | Ya | Ya |

## Hasil uji

| Yang dicoba | Hasil yang diharapkan | Hasil |
|---|---|---|
| Membuka 18 endpoint tanpa login atau token | Ditolak (401) | Sesuai |
| Admin Toko B mencoba 9 permintaan ke kamera, pengguna, dan video Toko A | Ditolak (404) | Sesuai |
| Admin Toko B membuka aliran kotak Toko A | Ditolak | Sesuai |
| Pegawai mencoba 9 permintaan perubahan atau pengelolaan di tokonya | Ditolak (403) | Sesuai |
| Mengambil video langsung dari MediaMTX tanpa tiket | Ditolak (401) | Sesuai |
| Admin mendaftarkan kamera yang menunjuk ke aliran toko lain di MediaMTX | Tidak tersambung | Sesuai |
| Pegawai dinonaktifkan saat sedang menonton | Video dan kotak berhenti dalam 5 detik | Sesuai, tiga kali uji: 0,1 sampai 2,0 detik |
| Toko dinonaktifkan saat pegawainya menonton | Video dan kotak diputus | Sesuai |
| Pemutusan video gagal karena MediaMTX sedang tidak menjawab | Diulang tiap detik sampai berhasil | Sesuai |
| MediaMTX dimulai ulang | Semua kamera tersambung lagi dalam 15 detik | Sesuai, 9,8 detik untuk 3 kamera |

Data toko lain dijawab 404, bukan 403, supaya orang luar tidak tahu nomor kamera mana yang ada.

Baris "menunjuk ke aliran toko lain" dan "MediaMTX dimulai ulang" diperiksa dengan skrip terpisah, jadi tidak termasuk tes otomatis. Baris "toko dinonaktifkan" dan "pemutusan gagal" diuji di `backend/tests/test_live_access.py` dengan tiruan MediaMTX. Baris lainnya ada di `backend/tests/test_routes_guarded.py` dan `web/e2e/access.spec.ts`.

Uji hak akses untuk zona ada di [hasil Fase 3](fase-3-zona.md), untuk area kerja serta alert di [hasil Fase 4](fase-4-area-kerja.md), dan untuk data pelanggan di [hasil Fase 5A](fase-5a-pelanggan.md).

## Sinkronisasi setelah ada login

Pengukuran Fase 1 diulang selama 60 detik dengan login dan izin video terpasang. Kedua mode diukur bersamaan.

| Mode | Sampel | Tanpa kotak | Median | p90 | p95 | Terbesar |
|---|---|---|---|---|---|---|
| Nomor frame (`exact`) | 755 | 0% | 0 ms | 0 ms | 0 ms | 0 ms |
| Jeda tetap (`fixed`) | 755 | 0% | 60 ms | 130 ms | 200 ms | 340 ms |

Targetnya p90 paling banyak 300 ms. Angka ini satu kali pengukuran di laptop dengan video uji, belum dengan DeepStream atau kamera asli.

## Batas

- Percobaan login dibatasi per username. Orang lain bisa membuat satu username terkunci 15 menit dengan sengaja salah sandi. Ini dibereskan di Fase 7 sebelum website dibuka ke internet.
- Sistem belum memakai HTTPS, jadi hanya boleh dijalankan di laptop atau jaringan lokal sampai Fase 7.
