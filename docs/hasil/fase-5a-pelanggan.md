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

Diuji dengan `resto1.mp4` (157 detik), YOLO11n, 5 frame per detik, dan zona yang sedang dipakai di "Area Makan". Nadhif mencatat hasil manualnya sebelum melihat hasil sistem.

### Jumlah orang

Angka sistem dihitung seperti di website, yaitu nilai tengah selama satu detik. Sistem menemukan **80,6%** orang. Rata-rata selisihnya 2,25 orang, terbesar 5, dan 13 dari 20 waktu meleset paling banyak 2 orang. Selisihnya selalu ke arah kurang, tidak pernah lebih.

| Detik | Manual | Sistem | Selisih |
|---|---|---|---|
| 4 | 12 | 9 | -3 |
| 12 | 12 | 10 | -2 |
| 20 | 12 | 9 | -3 |
| 28 | 12 | 10 | -2 |
| 36 | 11 | 9 | -2 |
| 44 | 12 | 7 | -5 |
| 52 | 12 | 10 | -2 |
| 60 | 11 | 8 | -3 |
| 68 | 10 | 8 | -2 |
| 76 | 11 | 8 | -3 |
| 84 | 12 | 10 | -2 |
| 92 | 12 | 10 | -2 |
| 100 | 12 | 10 | -2 |
| 108 | 12 | 11 | -1 |
| 116 | 12 | 11 | -1 |
| 124 | 12 | 9 | -3 |
| 132 | 12 | 8 | -4 |
| 140 | 11 | 10 | -1 |
| 148 | 10 | 9 | -1 |
| 156 | 12 | 11 | -1 |

Pada gambar yang diperiksa, yang terlewat adalah orang kecil atau tertutup: petugas di balik kasir, orang di lantai atas, dan yang duduk di meja belakang.

Sebagai pembanding, kedua model dijalankan pada 20 gambar itu saja, tanpa pelacakan, dengan keyakinan minimal 0,4:

| Model | Orang ditemukan | Rata-rata selisih | Selisih terbesar |
|---|---|---|---|
| YOLO11n | 56,0% | 5,1 orang | 8 |
| YOLO11m | 77,6% | 2,6 orang | 5 |

Pelacakan menaikkan hasil YOLO11n karena orang yang sudah dikenal tetap diikuti walaupun keyakinannya turun. YOLO11m dengan pelacakan belum diukur.

### Meja

Menurut catatan manual, keempat meja terisi sepanjang video.

| Meja | Sistem | Ada orang di zona | Penilaian |
|---|---|---|---|
| Meja 1 | Satu kunjungan, detik 0,2 sampai habis | 99% waktu | Hasilnya benar, tetapi sebagian karena orang yang salah (lihat di bawah) |
| Meja 2 | Satu kunjungan, detik 0,4 sampai habis | 84% waktu | Sesuai |
| Meja 3 | Satu kunjungan, mulai detik 47,8 | 74% waktu | Mulai terlambat 47,8 detik |
| Meja 4 | Tidak ada kunjungan | 4% waktu | Tidak terdeteksi |

Rombongan Meja 1 pergi ke kasir sekitar detik 127 sampai 152. Karena kurang dari 30 detik, kunjungannya tetap satu. Namun selama meja itu kosong, sistem tetap mencatat ada orang pada 100% waktu, karena titik bawah kotak seorang tamu Meja 2 jatuh di zona Meja 1. Kalau kosongnya lebih lama, meja itu tidak akan tercatat ditinggalkan.

Penyebab utamanya bentuk zona. Zona mengikuti permukaan meja, sedangkan posisi orang dinilai dari titik tengah bawah kotaknya, yang jatuh di sekitar kursi. Titik tamu Meja 4 bahkan jatuh di zona Meja 2.

Zona yang mengikuti tempat duduk dicoba pada posisi orang yang sama, tanpa mengubah zona di sistem:

| Meja | Hasil dengan zona percobaan |
|---|---|
| Meja 1 | Satu kunjungan sejak detik 0,2. Salah terisi saat kosong turun dari 100% menjadi 40% waktu |
| Meja 2 | Satu kunjungan sejak detik 0,2 |
| Meja 3 | Lebih buruk, baru mulai detik 86,4 |
| Meja 4 | Terdeteksi, detik 1,8 sampai 149,8 |

Zona percobaan ini disetel pada video yang sama dengan yang dinilai, jadi hanya menunjukkan arah perbaikan, bukan ketepatan sistem.

Setelah pengukuran ini, zona Meja 1, 2, dan 4 di "Area Makan" diganti dengan zona percobaan tersebut. Saat dilihat langsung sekitar 3 menit, Meja 4 tercatat terisi selama 40 detik lalu selesai, padahal tamunya tidak pergi. Orangnya kecil dan sering tidak terdeteksi YOLO11n, jadi satu kunjungan masih bisa terpecah.

### Nomor orang

Dalam satu putaran video ada 125 pelacakan, yang digabung Re-ID menjadi 39 nomor. Orang yang terlihat pada satu waktu paling banyak 12, jadi satu orang masih sering mendapat beberapa nomor. Jumlah orang berbeda di seluruh video tidak dicatat manual.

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

- Ketepatan diukur pada satu video pendek dari satu kamera, dengan catatan satu orang.
- Jumlah pengunjung dan yang kembali adalah perkiraan. Alasannya ada di [fase-5a-reid.md](fase-5a-reid.md#batas).
- Penghitungan pintu belum diuji dengan orang sungguhan, karena perlu video dengan orang yang melewati pintu.
- Pegawai yang melewati pintu atau berada di meja ikut terhitung, sampai pelayan bisa dikenali di Fase 5B.
- YOLO11m, banyak kamera, dan DeepStream menunggu PC lab.
