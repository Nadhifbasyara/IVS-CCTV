# Hasil Fase 4: Area Kerja dan Alert

Diuji pada 25 Desember 2026 di laptop, dengan mesin analitik, backend, database, MediaMTX, dan Chrome yang sebenarnya. Kamera berasal dari video yang diputar ulang, dan orangnya data contoh yang geraknya sudah dijadwalkan. Pengiriman alert ke Telegram asli berhasil pada satu kali uji.

## Tampilan

| Gambar | Isi |
|---|---|
| ![Live](gambar/fase-4-live.png) | Alert tampil di atas halaman Live, dan area yang kosong diberi warna serta teks |
| ![Alert](gambar/fase-4-alert.png) | Alert yang masih berlangsung dan riwayatnya, beserta alasan selesainya |
| ![Pegawai](gambar/fase-4-pegawai.png) | Garis waktu, persentase terisi, dan daftar kejadian kosong |
| ![Telegram](gambar/fase-4-telegram.png) | Akun terhubung ke bot, lalu alert area kosong diterima |

Area "Dapur" di gambar dibuat sementara untuk pengujian. Mesin baru mencatat sejak pukul 06.58, jadi waktu sebelumnya "tidak diketahui".

## Skenario alert area kosong

Skenario rancangan bagian 12 nomor 2, dijalankan satu kali. Orang buatan pergi pukul 07.23.43,0 dan kembali 07.25.13,0, jadi lamanya bisa dibandingkan dengan jadwal.

| Yang dicoba | Hasil yang diharapkan | Hasil |
|---|---|---|
| Keluar 90 detik, batas 2 menit | Tidak ada alert | Sesuai |
| Keluar 90 detik, batas 1 menit | Satu alert | Sesuai, muncul 61,9 detik setelah orang pergi |
| Orang kembali | Alert selesai dengan alasan "terisi kembali" | Sesuai, akhirnya tercatat 07.25.13,0 |
| Lama kosong yang tercatat | 90 detik | 90,05 detik. Awal dan akhirnya meleset paling banyak 0,05 detik dari jadwal |
| Kamera dicabut 11 detik setelah area terlihat kosong | Area menjadi "tidak diketahui", tanpa alert area kosong | Sesuai, status berubah sekitar 14 detik setelah dicabut |
| Kamera tetap tercabut | Alert "kamera terputus" setelah 60 detik | Sesuai, 60,7 detik |
| Kamera dipasang lagi | Alert kamera selesai, dan hitungan kosong mulai dari nol | Sesuai. Alert area baru muncul 62,6 detik setelah kamera pulih |

Ketelitian 0,05 detik berlaku untuk pencatatannya saja. Dengan deteksi orang yang sebenarnya, selisihnya akan lebih besar dan diukur di PC lab.

## Pencatatan saat layanan mati

| Yang dicoba | Hasil yang diharapkan | Hasil |
|---|---|---|
| Backend mati 20 detik | Periode tidak terputus | Sesuai |
| Database mati 20 detik | Periode tidak terputus, ditulis setelah database pulih | Sesuai |
| Mesin analitik dihentikan | Status di Live menjadi "tidak diketahui" dalam 15 detik, bukan "kosong" | Sesuai |

## Telegram asli

Diuji satu kali dengan akun superadmin dan data contoh.

| Yang dicoba | Hasil yang diharapkan | Hasil |
|---|---|---|
| Menghubungkan akun lewat tautan dan tombol Start | Bot membalas bahwa akun terhubung | Sesuai |
| Area Kasir kosong 5 menit | Pesan alert diterima di Telegram | Sesuai, tercatat terkirim 1,1 detik setelah alert muncul |

Pesan "terisi kembali", alert kamera, dan pengiriman ulang setelah internet putus belum dicoba dengan bot asli.

## Uji otomatis

| Yang dicoba | Hasil yang diharapkan | Hasil |
|---|---|---|
| Alert diperiksa 100 kali selama satu kejadian | Tetap satu alert | Sesuai |
| Area kosong sejak malam, jam kerja mulai 08.00, batas 5 menit | Alert pukul 08.05, dihitung sejak 08.00 | Sesuai |
| MediaMTX tidak bisa dihubungi 5 menit | Tidak dianggap kamera terputus | Sesuai |
| Orang terdeteksi hanya di satu frame | Waktu sesudahnya tercatat kosong | Sesuai setelah diperbaiki. Sebelumnya tercatat terisi, sehingga alert tidak muncul |
| Status tertulis terlambat karena database mati | Alert yang telanjur ditutup dibuka lagi | Sesuai setelah diperbaiki |
| Browser memblokir suara | Alert tetap terlihat, dengan tombol "Nyalakan suara" | Sesuai |
| Alert baru saat halaman terbuka | Berbunyi satu kali | Sesuai |
| Server tidak menjawab | Halaman menyebut sejak kapan alert tidak diperbarui | Sesuai |
| Telegram: internet mati 14 menit | Pesan terkirim satu kali setelah pulih | Sesuai, dengan bot tiruan |
| Telegram: lebih dari 15 menit | Pesan dibatalkan dan riwayat menandai "Telegram gagal terkirim" | Sesuai, dengan bot tiruan |
| Telegram: akun dinonaktifkan setelah pesan diantrekan | Pesan tidak dikirim | Sesuai, dengan bot tiruan |
| Telegram: pengguna memblokir bot | Hanya akun itu yang terputus | Sesuai, dengan bot tiruan |
| Token bot di log dan pesan kesalahan | Tidak ada | Sesuai |
| Admin Toko B membaca status, riwayat, dan alert Toko A | Ditolak (404) | Sesuai |
| Pegawai membuka riwayat area atau menandai alert di tokonya | Ditolak (403) | Sesuai |

Tesnya ada di `engine/tests/test_work_area.py`, `engine/tests/test_recorder*.py`, `backend/tests/test_{duty,alerts,work_areas,telegram}.py`, dan `web/e2e/{alerts,staff,telegram,access}.spec.ts`.

Semua tes lulus: 45 untuk mesin analitik, 239 untuk backend, 69 tes unit web, dan 72 tes di Chrome.

## Sinkronisasi setelah ada alert

Pengukuran Fase 1 diulang satu kali selama 60 detik, tanpa tes lain yang berjalan.

| Mode | Sampel | Tanpa kotak | Median | p90 | p95 | Terbesar |
|---|---|---|---|---|---|---|
| Nomor frame (`exact`) | 756 | 0% | 0 ms | 0 ms | 0 ms | 0 ms |
| Jeda tetap (`fixed`) | 756 | 0% | 60 ms | 70 ms | 70 ms | 200 ms |

Targetnya p90 paling banyak 300 ms. Pengukuran untuk buku tetap diulang di PC lab.

## Batas

- Sistem tidak membedakan pegawai dari pelanggan. Pelanggan yang masuk ke area kerja dihitung "terisi".
- Kamera yang gambarnya membeku tetapi alirannya tetap berjalan tidak dikenali sebagai mati.
- Jika mesin analitik berhenti, website menampilkan "Deteksi berhenti", tetapi Telegram tidak memberi tahu.
- Alert bisa muncul sekitar 2 sampai 3 detik setelah batasnya lewat.
- Di mode data contoh, tidak ada orang buatan yang melewati area "Kasir" di "Area Makan" sejak areanya digambar ulang, jadi area itu selalu kosong.
- Untuk shift yang melewati tengah malam, halaman Pegawai pada pukul 01.00 membuka tanggal baru. Shift yang sedang berjalan ada di hari sebelumnya.
