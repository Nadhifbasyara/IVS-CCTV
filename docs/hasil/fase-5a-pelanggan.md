# Hasil Fase 5A: Pelanggan Dasar

Diuji pada 26 Desember 2026 di laptop tanpa GPU, dengan mesin analitik, backend, database, MediaMTX, dan Chrome yang sebenarnya. Angka di sini bukan hasil PC lab. Pelacakan dan Re-ID dibahas terpisah di [fase-5a-reid.md](fase-5a-reid.md).

## Tampilan

| Gambar | Isi |
|---|---|
| ![Deteksi](gambar/fase-5a-deteksi.png) | Deteksi orang sungguhan di `resto1.mp4`, dengan nomor Re-ID yang hanya bisa dilihat admin |
| ![Ringkasan](gambar/fase-5a-ringkasan.png) | Halaman pertama setelah masuk |
| ![Pelanggan](gambar/fase-5a-pelanggan.png) | Pengunjung per jam, meja, dan heatmap |

Pengunjung di gambar bernilai 0 karena tidak ada kunjungan lewat garis pintu yang tercatat dari video ini. Kunjungan meja banyak yang tidak lengkap karena hari itu mesin sering dimulai ulang untuk pengembangan, dan videonya diputar berulang.

## Skenario dengan orang buatan

Berjalan 10 menit dengan zona pintu, meja, dan antrean sementara di "Kamera Uji". Waktu yang tercatat di database dibandingkan dengan jadwal orang buatan. Targetnya meleset paling banyak 1 detik.

| Yang dicatat | Jumlah kejadian | Selisih terbesar |
|---|---|---|
| Masuk lewat pintu | 4 | 0,29 detik |
| Keluar lewat pintu | 5 | 0,29 detik |
| Mulai mengantre | 4 | 0,06 detik |
| Selesai mengantre | 5 | 0,05 detik |
| Meja mulai terisi | 3 | 0,07 detik |
| Meja ditinggalkan | 2 | 0,05 detik |

Lintasan pintu selalu tercatat sekitar 0,25 detik setelah garis dilewati, karena orang baru dianggap pindah sisi setelah 0,01 lebar gambar dari garis.

| Yang dicoba | Hasil yang diharapkan | Hasil |
|---|---|---|
| Orang yang sama datang dua kali | Kedatangan kedua ditandai kembali | Sesuai |
| Mesin dimulai ulang saat meja terisi dan ada yang mengantre | Kedua kunjungan menjadi tidak lengkap | Sesuai |
| Setelah mesin menyala lagi | Kunjungan baru dicatat dari awal, bukan disambung | Sesuai, mulai 4,4 detik setelah mesin dihentikan |

Ketelitian ini hanya berlaku untuk pencatatannya. Dengan deteksi sungguhan, selisihnya akan lebih besar.

## Ketepatan pada video asli

**Belum diuji.** Catatan manual untuk `resto1.mp4` belum ada. Lembar isiannya sudah disiapkan di `media/catatan-resto1/` (tidak masuk git): jumlah orang pada 20 waktu, serta kapan tiap meja terisi dan ditinggalkan.

Zona "Meja 1" memotong kursi di bagian depan. Posisi orang dinilai dari titik tengah bawah kotaknya, jadi orang di kursi itu bisa dianggap di luar meja.

## Nomor orang di Live

| Yang dicoba | Hasil yang diharapkan | Hasil |
|---|---|---|
| Admin dan superadmin menyalakan "Nomor" | Nomor tampil di tiap kotak yang orangnya sudah dikenali | Sesuai |
| Pegawai membuka aliran kotak yang sama | Nomor tidak dikirim server, dan pilihannya tidak ada | Sesuai |

Dalam dua kali pengukuran 12 detik, kotak hanya ada di 44% dan 62% waktu, sehingga terlihat berkedip. Laptop yang sama menjalankan deteksi sekaligus Chrome: deteksi YOLO11n memakan 117-139 ms per frame saat tidak ada halaman yang terbuka, dan sekitar 290 ms saat Chrome memutar video.

## Hak akses

| Yang dicoba | Hasil yang diharapkan | Hasil |
|---|---|---|
| Admin Toko B membuka ringkasan, data pelanggan, dan heatmap Toko A | Ditolak (404) | Sesuai |
| Pegawai membuka data pelanggan dan heatmap tokonya | Ditolak (403) | Sesuai |

## Uji otomatis

Semua tes lulus: 200 untuk mesin analitik, 315 untuk backend, 90 tes unit web, dan 91 tes di Chrome.

Tes di Chrome dijalankan dengan data contoh. Sebanyak 79 tes dijalankan tiga sekaligus, dan 3 di antaranya gagal karena saling mengganggu: satu tes melihat zona antrean sementara dari skenario di atas, satu melihat kamera sementara milik tes lain, dan satu melewati batas waktu 1 detik. Ketiganya lulus saat dijalankan sendiri. Jadi tes di Chrome tetap sebaiknya dijalankan satu per satu, seperti di README.

## Sinkronisasi

Pengukuran Fase 1 diulang satu kali selama 60 detik, tanpa tes lain yang berjalan.

| Mode | Sampel | Tanpa kotak | Median | p90 | p95 | Terbesar |
|---|---|---|---|---|---|---|
| Nomor frame (`exact`) | 756 | 0% | 0 ms | 0 ms | 0 ms | 0 ms |
| Jeda tetap (`fixed`) | 755 | 0% | 0 ms | 0 ms | 60 ms | 70 ms |

Targetnya p90 paling banyak 300 ms. Pengukuran untuk buku tetap diulang di PC lab.

## Batas

- Jumlah pengunjung dan yang kembali adalah perkiraan. Alasannya ada di [fase-5a-reid.md](fase-5a-reid.md#batas).
- Penghitungan pintu belum diuji dengan orang sungguhan, karena perlu video dengan orang yang melewati pintu.
- Pegawai yang melewati pintu atau berada di meja ikut terhitung, sampai pelayan bisa dikenali di Fase 5B.
- YOLO11m, banyak kamera, dan DeepStream menunggu PC lab.
