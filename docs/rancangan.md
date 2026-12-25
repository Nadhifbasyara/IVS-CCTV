# Rancangan: IVS Restoran dan Kafe Berbasis Web

Tanggal: 2026-12-23. Status: **disetujui Nadhif 2026-12-23**. Kode ditulis oleh Claude. PC server sementara ditaruh di lab.

Tanda **[usulan]** berarti pilihan yang diajukan Claude dan boleh diubah. Tanpa tanda berarti keputusan Nadhif atau isi buku TA.

## 1. Maksud

Tugas akhir "Intelligent Video Surveillance Multi-Kamera Berbasis NVIDIA DeepStream dengan Dashboard Analitik Pelanggan dan Pegawai pada Restoran dan Kafe".

Aplikasi lama (PyQt6) hanya bisa dipakai di PC tempat ia berjalan. Versi baru dibuat dari awal sebagai website, sehingga pemilik bisa membukanya dari laptop atau HP. DeepStream tetap menjadi mesin analitiknya.

## 2. Tujuan dan batas

**Tujuan**

1. Analitik berjalan terus di PC server, walaupun website tidak dibuka.
2. Pemilik melihat video live, data pelanggan, dan data pegawai dari browser.
3. Alert muncul di website dan dikirim ke Telegram kalau area kerja terlalu lama kosong.
4. Satu sistem melayani beberapa toko, dan setiap pengguna hanya melihat toko yang menjadi haknya.
5. Kinerja DeepStream tetap bisa dibandingkan dengan jalur Python (tujuan ke-3 di buku TA).

**Tidak dikerjakan**

- Absensi atau pengenalan wajah. Data pegawai per orang semula tidak dikerjakan, lalu diubah Nadhif pada 25 Desember 2026 (lihat [rancangan Fase 5](rancangan-fase-5.md)).
- Pelatihan model baru.
- Penyimpanan rekaman video.
- Aplikasi HP. [usulan]

**Dianggap gagal kalau**

- Kamera mati tercatat sebagai "area kosong".
- Admin atau pegawai bisa melihat data atau video toko lain.
- Membuka halaman Live membuat analitik tersendat.
- Dashboard hanya berisi grafik, tanpa menjawab "apa yang perlu saya tindak lanjuti?".

## 3. Kendala

- Server: Ubuntu 24.04, RTX 5060 8 GB, Ryzen 5 5600, RAM 32 GB.
- Laptop pengembangan tidak punya GPU NVIDIA, jadi web harus bisa dikembangkan dengan data contoh.
- Server harus selalu tersambung ke internet, untuk menerima video toko, melayani website, dan mengirim Telegram.
- Kecepatan unggah internet toko membatasi jumlah kameranya. Contoh: 8 kamera × 2 Mbps = 16 Mbps unggah terus-menerus.
- Kamera sebaiknya memancarkan H.264 tanpa B-frame. Dukungan H.265 lewat WebRTC tidak merata di browser.
- Pelacakan orang tetap di modul analitik, bukan `nvtracker` (bab 3).

## 4. Cara yang dipertimbangkan

| Cara | Untung | Rugi |
|---|---|---|
| **A. Teruskan video asli lewat WebRTC, kotak digambar di browser (dipilih)** | Tanpa encode ulang, jeda rendah, kotak bisa dimatikan | Perlu menyamakan waktu kotak dan video |
| B. Gambar kotak di server, encode ulang di GPU | Kotak selalu pas | Jumlah encode terbatas, hasil modul harus dikirim balik ke jalur video |
| C. Kirim JPEG terus-menerus | Paling mudah | Boros CPU dan jaringan |

A dipilih Nadhif. Alasannya: beban tampilan paling sedikit mengganggu kapasitas analitik.

## 5. Arsitektur

```
Kamera/NVR ──RTSP──> MediaMTX ──RTSP──> Mesin analitik ──> PostgreSQL
                        │               (DeepStream +          │
                        │                modul Python)         │
                        │                     │ kotak + ID     │
                        │                     v                v
                        │                  Backend FastAPI <───┘
                        │ WebRTC              │ REST + WebSocket
                        └────────> Browser <──┘
                                   (React)
```

| Bagian | Tugas |
|---|---|
| **MediaMTX** | Satu-satunya yang terhubung ke kamera. Membagikan video ke mesin analitik dan browser. |
| **Mesin analitik** (Python + DeepStream) | Decode, deteksi, menjalankan modul, menulis hasil. Proses terpisah dari backend. |
| **Backend** (FastAPI) [usulan] | Login dan hak akses, pengaturan toko, kamera, dan zona, data dashboard, aturan alert, laporan. |
| **Pengirim Telegram** | Mengirim alert lewat bot. Bagian dari backend, berjalan di latar belakang. |
| **Database** (PostgreSQL) [usulan] | Pengaturan dan data analitik. |
| **Frontend** (React) [usulan] | Semua halaman. |

Semua dijalankan dengan Docker Compose di server. [usulan]

Kalau backend mati, mesin analitik tetap mencatat data. Kalau mesin analitik mati, dashboard tetap menampilkan data lama dan memberi tahu bahwa analitik berhenti.

**Dua jalur untuk perbandingan.** Mesin analitik punya dua sumber deteksi yang bisa ditukar: Jalur B (DeepStream, dipakai sehari-hari) dan Jalur A (Python, hanya untuk pengujian). Keduanya mengirim hasil ke modul yang sama.

**Banyak toko, satu server.** Satu PC RTX 5060 bertugas sebagai server dan memproses kamera semua toko. Setiap kamera terdaftar pada satu toko. Setiap toko membuka IVS lewat internet. Untuk TA, beberapa toko bisa disimulasikan dengan membagi kamera dan video uji. Kalau internet sebuah toko putus, analitik toko itu berhenti dan statusnya "tidak diketahui", sedangkan toko lain tetap berjalan.

**Jalur internet** [usulan]

```
Toko A: kamera ──┐ VPN                      ┌── HTTPS ──> browser admin/pegawai
Toko B: kamera ──┴──────> VPS gerbang ──────┴── WebRTC ─> video live
                              │ VPN
                              v
                    PC server RTX 5060 (semua analitik dan data)
```

- **VPS gerbang** adalah server sewaan kecil dengan alamat publik. Tugasnya hanya meneruskan lalu lintas: VPN WireGuard, HTTPS untuk website, dan relay TURN untuk video. Tidak ada analitik atau database di sana. Kuota dan kecepatan jaringannya harus cukup, karena video kamera dan video live lewat sini.
- VPS dipakai karena internet rumahan dan kampus sering tidak memberi alamat publik. **Kalau PC server punya IP publik dan port bisa dibuka, VPS tidak diperlukan** dan gerbang dijalankan langsung di PC server.
- Setiap toko memerlukan router yang mendukung WireGuard atau satu perangkat kecil yang menyala terus, supaya kamera bisa dijangkau server. Kamera tidak pernah dibuka langsung ke internet.
- Admin dan pegawai cukup memakai browser, tanpa memasang VPN.
- Kamera mengirim aliran sekitar 720p, 15 FPS, 1–2 Mbps untuk menghemat internet toko. Ketepatan deteksinya diperiksa pada percobaan awal.

**Keamanan** [usulan]: yang terbuka ke internet hanya website HTTPS, port video WebRTC/TURN, dan port VPN. Database dan RTSP tidak terbuka. Login dibatasi setelah beberapa kali gagal, dan setiap video memakai izin sementara dari backend.

**Kode baru.** Seluruh kode ditulis dari awal, termasuk pipeline DeepStream. Jalur A juga ditulis baru [usulan], supaya kedua jalur dibandingkan pada sistem yang sama. Format modul (`module.yaml` + `analyzer.py`, kontrak v1.1) tetap diikuti supaya modul rekan bisa dipasang. [usulan]

## 6. Menyamakan kotak dengan video

Ini risiko teknis terbesar, jadi dibuktikan paling awal dengan percobaan satu kamera.

- Setiap paket kotak membawa ID kamera, waktu frame, dan daftar `{track_id, x, y, lebar, tinggi, zona}`. Koordinat bernilai 0–1 supaya cocok dengan semua ukuran layar.
- Browser menahan paket sebentar, lalu menggambar paket yang waktunya paling dekat dengan frame yang tampil.
- Cadangan: jeda tetap per kamera yang bisa diatur.
- Target: selisih kotak dan video umumnya tidak lebih dari 300 ms. [usulan]
- Jika target tidak tercapai setelah cadangan dicoba, cara B dipertimbangkan lagi hanya untuk kamera yang sedang diperbesar.

## 7. Zona

Digambar di browser di atas snapshot kamera.

| Peran | Bentuk | Menghasilkan |
|---|---|---|
| Pintu | Garis | Jumlah pengunjung masuk dan keluar |
| Meja | Area | Meja terisi, lama duduk |
| Antrean | Area | Jumlah orang, lama antre |
| Area kerja | Area | Terisi atau kosong, lama kosong |

Seseorang dianggap berada di zona kalau titik tengah bawah kotaknya ada di dalam area. [usulan]

## 8. Area kerja dan alert kosong

**Status area kerja**

| Status | Arti |
|---|---|
| Terisi | Ada minimal satu orang di area |
| Kosong | Tidak ada orang, dan kamera bekerja normal |
| Tidak diketahui | Kamera atau analitik mati |

**Aturan** [usulan untuk semua angka, bisa diatur per zona]

1. Area baru dinyatakan kosong setelah 10 detik tanpa orang, supaya deteksi yang berkedip tidak dihitung. Lama kosong tetap dihitung sejak orang terakhir terlihat.
2. Alert muncul setelah area kosong **5 menit**.
3. Satu kejadian kosong menghasilkan satu alert, tidak berulang-ulang.
4. Saat area terisi lagi, alert otomatis ditandai selesai dan total lama kosongnya dicatat.
5. Aturan hanya aktif pada jam kerja area tersebut.
6. Status "tidak diketahui" menghentikan hitungan. Setelah kamera pulih, hitungan mulai dari nol.

**Tampilan alert:** muncul di semua halaman website dengan suara, dan tersimpan di riwayat. Contoh: "Kasir kosong 5 menit, sejak 14.02". Alert yang sama dikirim ke Telegram.

Alert lain: antrean melebihi batas orang dan kamera terputus.

**Telegram** [usulan untuk rinciannya]

1. Satu bot dipakai untuk semua toko. Token bot disimpan di server dan tidak pernah ditampilkan di website.
2. Pengguna menekan "Hubungkan Telegram" di website, lalu membuka tautan bot berisi kode sekali pakai. Setelah itu akunnya terhubung.
3. Pesan hanya dikirim ke pengguna yang berhak atas toko tersebut dan menyalakan notifikasi. Secara awal: admin menyala, superadmin dan pegawai mati.
4. Contoh pesan: "[Toko A] Kasir kosong 5 menit, sejak 14.02". Saat terisi lagi: "[Toko A] Kasir terisi kembali, kosong selama 9 menit".
5. Pesan berupa teks tanpa foto, untuk menjaga privasi.
6. Kalau internet mati, pesan dicoba lagi sampai 15 menit, lalu ditandai gagal di riwayat alert. Alert di website tidak terpengaruh.
7. Bot mengambil pesan dari Telegram secara berkala (*long polling*), jadi server tidak perlu alamat publik.

**Keterbatasan:** sistem tidak membedakan pegawai dari pelanggan. Pelanggan yang masuk ke area kerja akan dihitung sebagai "terisi", jadi zona sebaiknya digambar di area yang hanya dilalui pegawai, misalnya di belakang meja kasir.

Bagian ini dibuat sebagai modul sendiri dengan model deteksi orang yang sudah ada, jadi tidak menunggu modul rekan. Modul rekan bisa dipasang nanti.

## 9. Halaman

1. **Ringkasan**: halaman pertama setelah login.

```
┌ Pengunjung ┐ ┌ Meja terisi ┐ ┌ Antrean ┐ ┌ Area kosong ┐
│    128     │ │    7 / 12   │ │ 3 orang │ │  1 dari 3   │
└────────────┘ └─────────────┘ └─────────┘ └─────────────┘
 Perlu ditindaklanjuti
 ! Kasir kosong 6 menit, sejak 14.02          [Lihat kamera]
 Pengunjung per jam  ▁▂▅█▆▃▂
```
(Angka di atas hanya contoh.)

2. **Live**: grid sampai 9 kamera, kotak dan zona bisa dimatikan, klik untuk memperbesar.
3. **Pelanggan**: pengunjung per jam, okupansi dan lama duduk per meja, antrean, heatmap.
4. **Pegawai**: persentase waktu terisi per area, daftar kejadian kosong, tren per shift.

```
 Kasir   ████████░░██████████░░░░████   terisi 84%
 Dapur   ██████████████████░█████████   terisi 97%
         08.00        12.00        16.00
```

5. **Alert**: riwayat dan pengaturan aturan.
6. **Laporan**: pilih periode, ekspor CSV dan PDF.
7. **Pengaturan**: kamera, zona, modul per kamera, shift, pengguna, Telegram.
8. **Semua toko** (superadmin): ringkasan tiap toko, tambah toko, dan tunjuk admin.

Halaman 1–6 menampilkan satu toko. Superadmin memilih toko lewat menu di bagian atas.

Ringkasan, Alert, dan Live harus nyaman di HP. Menggambar zona cukup di laptop. [usulan]

## 10. Data yang disimpan

| Data | Isi |
|---|---|
| Toko | Nama, alamat, jam buka |
| Pengguna | Nama, kata sandi (di-hash), peran, toko, akun Telegram |
| Kamera, zona, shift | Pengaturan, masing-masing milik satu toko |
| Kunjungan zona | Kamera, zona, track ID, waktu masuk dan keluar |
| Lintasan pintu | Waktu dan arah |
| Status area kerja | Status, waktu mulai dan selesai |
| Heatmap | Jumlah posisi per kotak grid per jam |
| Alert | Jenis, zona, waktu mulai, waktu selesai, sudah dibaca, status kirim Telegram |
| Kesehatan kamera | FPS, waktu proses, waktu terputus |

Posisi orang per frame hanya dikirim ke browser, tidak disimpan. Track ID bukan identitas pribadi.

**Peran pengguna** (tiga peran diputuskan Nadhif, rincian haknya [usulan])

| Hak | Superadmin | Admin toko | Pegawai |
|---|---|---|---|
| Cakupan | Semua toko | Tokonya sendiri | Tokonya sendiri |
| Tambah toko dan tunjuk admin | Ya | Tidak | Tidak |
| Atur kamera, zona, shift, aturan alert | Ya | Ya | Tidak |
| Kelola akun pegawai | Ya | Ya | Tidak |
| Halaman Pelanggan, Pegawai, Laporan | Ya | Ya | Tidak |
| Ringkasan, Live, Alert | Ya | Ya | Ya, hanya melihat |

Satu admin memegang satu toko. Hak akses diperiksa di backend untuk setiap permintaan, termasuk WebSocket dan video, bukan hanya dengan menyembunyikan menu.

Alamat RTSP berisi kata sandi kamera, jadi tidak pernah dikirim ke browser setelah disimpan.

## 11. Mode data contoh

Mesin analitik diganti program kecil yang mengirim kotak dan data buatan dalam format yang sama, dengan video dari file. Web bisa dikerjakan penuh di laptop. Website menampilkan label "Data contoh" selama mode ini aktif, supaya datanya tidak tertukar dengan hasil uji TA.

## 12. Pengujian

1. **Fungsional:** skenario bab 3, ditambah akses dari HP, login, dan alert area kosong.
   - **Hak akses:** setiap peran mencoba membuka data, video, dan pengaturan yang bukan haknya, termasuk milik toko lain, dan harus ditolak.
   - **Telegram:** pesan sampai ke penerima yang benar, dan tetap terkirim setelah internet sempat putus.
2. **Alert area kosong:** orang keluar sebentar (tidak ada alert), keluar melewati batas (satu alert), kembali (alert selesai), kamera dicabut (status tidak diketahui, tanpa alert).
3. **Ketepatan lama kosong:** hasil sistem dibandingkan dengan pencatatan manual dari video. [usulan]
4. **Akses internet:** website dan video live dibuka dari jaringan lain (misalnya data seluler), lalu internet satu toko diputus untuk memastikan toko lain tidak terganggu.
5. **Kapasitas:** Diukur di jaringan lokal dengan video uji, supaya hasilnya tidak dipengaruhi internet. Jalur A dan B dengan kriteria bab 3 (minimal 8 FPS per kamera, latensi p95 maksimal 500 ms). Diukur tanpa penonton, lalu diulang dengan 9 video live terbuka. [usulan]
6. **Jeda video dan selisih kotak** di browser, lewat jaringan lokal dan internet. [usulan]

## 13. Dampak ke buku TA

Perlu dibicarakan dengan dosen pembimbing:

- **Bab 1, batasan 3:** modul pegawai tertulis berasal dari penelitian rekan. Sekarang modul area kerja dibuat sendiri.
- **Bab 1 dan 3:** istilah PC tunggal diperjelas menjadi server, yang melayani beberapa toko lewat internet, dengan akses lewat browser.
- **Bab 3:** PyQt6 diganti arsitektur web. Tahap optimasi "render hemat" dihapus atau diganti karena server tidak lagi menggambar tampilan.
- **Bab 1, batasan 4 dan Bab 3:** alert tertulis hanya di dalam aplikasi. Telegram, tiga peran pengguna, dan banyak toko perlu ditambahkan.
- **Bab 4:** tangkapan layar dan uji kapasitas diulang. Angka 48 dan 20 kamera adalah hasil aplikasi lama.

## 14. Urutan pengerjaan

1. Percobaan satu kamera: DeepStream, MediaMTX, dan kotak di browser (perlu PC RTX 5060). Dicoba di jaringan lokal dulu, lalu lewat internet.
2. Fondasi: database, login, toko dan tiga peran, pengaturan kamera, mode data contoh.
3. Live dan penggambaran zona.
4. Area kerja, alert kosong, dan Telegram.
5. Analitik pelanggan dan Ringkasan.
6. Laporan.
7. Akses internet: gerbang, VPN toko, dan HTTPS.
8. Jalur A, uji kapasitas, dan pengujian akhir.

Rencana rincinya ada di [`rencana/README.md`](rencana/README.md).

## 15. Diserahkan ke pembuat

Pustaka grafik dan komponen UI, struktur folder, detail tabel dan alamat API, serta cara mengirim data dari mesin analitik ke backend, selama perilaku di atas terpenuhi.
