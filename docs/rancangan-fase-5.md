# Rancangan Fase 5: Analitik Pelanggan dan Pegawai

Tanggal: 25 Desember 2026. Status: **disetujui Nadhif 25 Desember 2026**. Melengkapi [`rancangan.md`](rancangan.md). Kalau berbeda, dokumen ini yang berlaku untuk Fase 5.

Tanda **[usulan]** berarti pilihan Claude yang boleh diubah. Semua angka batas adalah usulan awal dan bisa diatur.

## 1. Maksud

Modul analitik dibuat sendiri, supaya TA tidak bergantung pada modul rekan. Pemilik bisa mengetahui berapa lama pelanggan antre, menunggu pelayan, dan menunggu pesanan, serta seberapa produktif tim pegawainya.

**Tujuan**

1. Mengukur lama antre, lama tunggu pelayan, lama tunggu pesanan, dan lama di meja.
2. Mengukur produktivitas pegawai per area, per tim, dan per orang tanpa nama asli.
3. Mengenali pengunjung yang keluar lalu kembali di kamera yang sama, supaya tidak dihitung dua kali.
4. Kedua modul tetap bisa dilepas dan diganti tanpa mengubah kode inti.

**Tidak dikerjakan**

- Melatih model.
- Mengenali wajah, atau mencocokkan orang dengan akun pegawai secara otomatis.
- Mendeteksi makanan dan minuman secara langsung.
- Mengenali orang yang sama di kamera berbeda.

**Dianggap gagal kalau**

- Pelanggan berbaju mirip seragam membuat waktu tunggu berhenti.
- Kunjungan yang meragukan ditampilkan sebagai angka pasti.
- Kunjungan satu pegawai tercatat atas pegawai lain tanpa tanda bahwa hasilnya perkiraan.
- Kamera mati tercatat sebagai pelanggan pergi atau pelayan tidak datang.

## 2. Cara mengenali pelayan

| Cara | Untung | Rugi |
|---|---|---|
| **A. Perilaku + warna seragam (dipilih Nadhif, untuk sementara)** | Tanpa melatih model, baju yang kebetulan sewarna tidak cukup | Perlu disetel per kamera, lemah kalau pelacakan terputus |
| B. Perilaku saja | Paling sederhana | Pelayan dari luar pandangan kamera sulit dikenali |
| C. Melatih model pengenal seragam | Berpotensi paling akurat | Perlu foto berlabel, dan bertentangan dengan batasan TA |

A dipakai lebih dulu. C baru dipertimbangkan bersama dosen pembimbing kalau A gagal di percobaan bagian 7.

**Aturan**

Setiap orang yang dilacak punya satu status: pelanggan, pelayan, atau belum yakin.

- **Pelayan:** warna bajunya cocok, **dan** pernah berada di area kerja atau mendatangi sedikitnya dua meja, **dan** tidak menetap di satu meja lebih dari 3 menit.
- **Belum yakin:** warnanya cocok tetapi perilakunya belum cukup, atau perilakunya cocok tetapi warnanya tidak.
- **Pelanggan:** selain itu.

Warna diambil dari bagian badan atas dan dinilai dari banyak frame, bukan satu. Admin memilih 1 sampai 3 warna seragam per toko dengan mengeklik seragam pada gambar kamera. [usulan]

Status bisa berubah setelah perilakunya jelas. Kunjungan yang sudah lewat ikut diperbaiki selama pelanggan meja itu belum pergi.

## 3. Yang diukur

| Ukuran | Mulai | Selesai |
|---|---|---|
| Lama antre | Masuk zona antrean | Keluar zona antrean |
| Tunggu pelayan | Pelanggan pertama masuk zona meja | Kunjungan pelayan pertama |
| Tunggu pesanan | Kunjungan pertama berakhir | Kunjungan yang dianggap mengantar |
| Lama di meja | Pelanggan pertama masuk zona meja | Pelanggan terakhir pergi |

- **Meja terisi** setelah ada pelanggan menetap 30 detik, supaya orang lewat tidak dihitung. Waktunya tetap dihitung sejak pelanggan itu masuk.
- **Meja selesai** setelah kosong 30 detik (diputuskan Nadhif).
- **Kunjungan** adalah pelayan yang berada di dekat meja minimal 5 detik. "Dekat" berarti di dalam zona meja atau sedikit di luarnya, karena pelayan berdiri di samping meja.
- **Mengantar** adalah kunjungan pertama yang berjarak minimal 3 menit dari akhir kunjungan sebelumnya. Kunjungan yang lebih rapat dianggap masih proses memesan, misalnya memberi menu lalu kembali mencatat.
- Kunjungan yang belum yakin tidak dipakai menghitung, tetapi jumlahnya ditampilkan.
- Meja yang tidak pernah terlihat dikunjungi tidak masuk rata-rata, dan jumlahnya ditampilkan.
- Kalau kamera terputus, pengukuran yang sedang berjalan ditandai "tidak lengkap" dan tidak masuk rata-rata.

**Anggapan:** pelanggan memesan di meja. Kalau memesan di kasir lalu pesanan diantar, kunjungan pertama sebenarnya sudah mengantar, sehingga ukuran ini tidak cocok.

**Istilah:** di buku TA, *dwell time* berarti lama di dalam zona. Jadi istilah itu tetap untuk "lama di meja", sedangkan dua waktu tunggu memakai nama sendiri.

**Produktivitas pegawai per area dan tim**

- Persentase area kerja terisi (sudah ada dari Fase 4).
- Jumlah kunjungan ke meja per jam.
- Nilai tengah tunggu pelayan dan tunggu pesanan per jam dan per shift.

Kedua waktu tunggu juga dipengaruhi jumlah pelanggan dan lama memasak, jadi selalu ditampilkan bersama jumlah meja yang dilayani.

**Produktivitas pegawai per orang**

- Lama terlihat di area kerja, jumlah kunjungan ke meja, dan nilai tengah tunggu pelayan pada meja yang ia kunjungi pertama kali.
- Orangnya ditampilkan sebagai "Pegawai 1", "Pegawai 2", dan seterusnya. Lihat bagian 4.
- Selalu diberi keterangan "perkiraan". Tidak terlihat kamera bukan berarti tidak bekerja, jadi angka ini tidak dipakai sendirian untuk menilai orang.

## 4. Mengenali orang yang sama (Re-ID)

| Cara untuk pegawai | Untung | Rugi |
|---|---|---|
| A. Penanda berbeda per pegawai, misalnya warna topi | Paling bisa diandalkan tanpa wajah | Saat ini pegawai hanya memakai baju seragam |
| **B. Re-ID saja (dipilih Nadhif, untuk sementara)** | Tanpa perlengkapan tambahan | Seragam yang sama membuat orang mudah tertukar, dan satu orang bisa tercatat sebagai beberapa pegawai |
| C. Pengenalan wajah | Bisa langsung ke nama | Wajah kecil di CCTV, dan datanya sensitif |

Aturan [usulan]:

- Memakai model Re-ID yang sudah dilatih. Pencocokan dilakukan saat orang baru muncul dan diulang sesekali, bukan di setiap frame, untuk menghemat GPU.
- Pencocokan hanya di dalam satu kamera. Pegawai yang terlihat di dua kamera tercatat sebagai dua orang.
- Dua orang yang terlihat bersamaan tidak mungkin orang yang sama.
- Kalau dua calon hampir sama miripnya, orang itu masuk ke "pegawai tidak dikenali", bukan ditebak. Kunjungannya tetap masuk hitungan tim. Kecuali kedua calon itu juga mirip satu sama lain dan belum pernah terlihat bersamaan: keduanya dianggap satu orang yang terlanjur punya dua nomor (lihat [hasil Re-ID](hasil/fase-5a-reid.md)).
- Nomor pegawai berlaku satu hari dan mulai lagi besoknya. Nomornya tampil pada kotak di halaman Live untuk admin.
- Admin bisa menggabungkan dua nomor yang ternyata orang yang sama, dan memberinya nama untuk hari itu.
- Ciri penampilan berupa angka, disimpan sampai akhir hari lalu dihapus. Gambarnya tidak disimpan.
- Pengunjung yang kembali di hari dan kamera yang sama tidak dihitung sebagai pengunjung baru. Jumlah lintasan pintu tetap dicatat apa adanya.

Pegawai perlu diberi tahu bahwa aktivitasnya dipantau per orang.

## 5. Susunan [usulan]

```
video ─> deteksi orang ─> pelacakan ─> Re-ID dan status orang ─┬─> modul pelanggan ─> database
         (satu kali)      per kamera                           └─> modul pegawai   ─> database
```

- Deteksi dijalankan satu kali untuk kedua modul, supaya GPU tidak bekerja dua kali.
- Model: YOLO11m yang sudah dilatih pada COCO, hanya kelas orang. Bobot dari aplikasi lama tidak wajib.
- Pelacakan memakai ByteTrack di sisi Python, bukan `nvtracker`, supaya Jalur A dan B memakai pelacak yang sama.
- Setiap modul berupa `module.yaml` + `analyzer.py`. Kontrak v1.1 diikuti kalau dokumennya ada. Kalau tidak, formatnya ditulis ulang dan didokumentasikan sendiri.
- Aturan dibuat terpisah dari video dan database, supaya bisa diuji dengan data buatan, seperti area kerja di Fase 4.
- Mode data contoh menambahkan pelanggan dan pelayan buatan yang jadwalnya diketahui.
- Yang disimpan permanen hanya waktu, jenis kejadian, dan nomor pegawai. Gambar orang dan data wajah tidak disimpan.

## 6. Urutan

| Bagian | Hasil yang bisa dicoba |
|---|---|
| **5A. Pelanggan dasar** | Deteksi orang sungguhan, Re-ID pengunjung, pengunjung masuk dan keluar, meja terisi, lama di meja, lama antre, alert antrean, heatmap, halaman Pelanggan dan Ringkasan |
| **5B. Waktu tunggu** | Percobaan bagian 7 lebih dulu, lalu warna seragam, tunggu pelayan, dan tunggu pesanan |
| **5C. Produktivitas** | Shift, kunjungan per jam, waktu tunggu per shift, dan hasil per orang di halaman Pegawai |

Setiap bagian punya rencana kerja sendiri. Kalau 5B gagal, 5A tetap utuh, dan 5C hanya memakai data area terisi. Kalau Re-ID pegawai gagal, hasil per tim tetap dipakai dan hasil per orang tidak ditampilkan.

Fase 6 sampai 8 tidak berubah. Sisa Fase 1 (DeepStream) dikerjakan begitu PC lab bisa dipakai, walaupun Fase 5 belum selesai.

Di laptop, video diproses dari file dan boleh lebih lambat dari waktu sebenarnya. Pemrosesan langsung diuji di PC lab.

## 7. Percobaan mengenali pelayan dan pegawai

Dilakukan sebelum halaman 5B dibuat.

1. Siapkan video sudut CCTV, minimal 30 menit, dengan sedikitnya 10 kunjungan pelayan dan 2 pegawai berbeda. Video `resto1.mp4` hanya 157 detik, jadi tidak cukup.
2. Nadhif mencatat manual kapan pelanggan duduk, pelayan datang, pesanan diantar, dan pegawai mana yang datang, sebelum melihat hasil sistem.
3. Hasil sistem dibandingkan dengan catatan itu.

| Yang dinilai | Target awal [usulan] |
|---|---|
| Kunjungan pelayan yang ditemukan | Minimal 80% |
| Kunjungan yang salah, misalnya pelanggan dianggap pelayan | Maksimal 10% dari yang ditemukan |
| Selisih waktu tunggu pelayan, nilai tengah | Maksimal 30 detik |
| Selisih waktu tunggu pesanan, nilai tengah | Maksimal 60 detik |
| Kunjungan yang tercatat pada pegawai yang benar, dari kunjungan yang diberi nomor | Minimal 80% |
| Kunjungan yang masuk "pegawai tidak dikenali" | Dicatat, tanpa target |

Batas-batas aturan disetel pada sebagian video, lalu dinilai pada bagian lain, supaya hasilnya tidak terlihat lebih bagus dari kenyataan. Kalau target tidak tercapai, hasilnya tetap dicatat, dan langkah berikutnya diputuskan bersama dosen pembimbing.

## 8. Dampak ke buku TA

Dibicarakan dengan dosen pembimbing sebelum 5A dibuat:

- **Bab 1, latar belakang dan batasan 3:** modul tidak lagi berasal dari penelitian rekan. Batasan "tidak melatih model" tetap berlaku, tetapi ketepatan waktu tunggu sekarang dievaluasi.
- **Bab 2 dan 3:** alasan tidak memakai `nvtracker` berubah, begitu juga pembagian kerja dengan rekan.
- **Bab 3:** tambahkan aturan mengenali pelayan, definisi waktu tunggu, Re-ID pegawai, dan percobaan bagian 7.
- **Bab 1:** jelaskan bahwa hasil per orang berupa perkiraan tanpa nama asli, bukan penilaian kinerja atau absensi.
- **Pengujian penggantian modul:** tetap bisa dilakukan, memakai dua modul buatan sendiri.
- **Bab 2 dan 3, termasuk skenario fungsional nomor 8:** Re-ID dipertahankan, tetapi modelnya tidak lagi dibawa modul rekan, dan batasnya satu kamera dalam satu hari.

## 9. Diserahkan ke pembuat

Cara membandingkan warna, pilihan model Re-ID, lebar tambahan di sekitar meja, detail tabel database, tata letak halaman, dan cara menjalankan YOLO di laptop, selama perilaku di atas terpenuhi.
