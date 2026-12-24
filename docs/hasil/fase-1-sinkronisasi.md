# Hasil Fase 1: Sinkronisasi Kotak dan Video

Tanggal: 2026-12-24. Tempat: laptop, semua layanan di Docker Desktop, tanpa GPU NVIDIA. DeepStream belum diuji (Task 6 menunggu PC lab).

Versi: MediaMTX 1.23.0, Google Chrome 159.0.8154.113.

## Cara mengukur

Aliran `marker` berisi kotak merah yang bergerak 200 piksel per detik, 1280×720, 15 FPS. Pada tiap frame yang tampil, posisi kotak merah dibaca dari piksel video lalu dibandingkan dengan kotak yang digambar. Selisih posisi diubah menjadi milidetik. Frame di dekat tepi lintasan diabaikan. Pengukurnya `web/e2e/measure-sync.spec.ts`.

## Hasil 60 detik

Kedua mode diukur bersamaan di dua browser.

| Mode | Sampel | Median | p90 | p95 | Maksimum | Frame tanpa kotak |
|---|---|---|---|---|---|---|
| `exact` (nomor RTP) | 749 | 0 ms | 0 ms | 0 ms | 0 ms | 0% |
| `fixed` (jeda tetap 400 ms) | 751 | 70 ms | 70 ms | 70 ms | 130 ms | 0% |

Target p90 ≤ 300 ms tercapai. Selisih 0 ms berarti kotak yang dipilih untuk sebuah frame berasal dari deteksi pada frame yang sama. Ini **bukan** jeda video dari kamera ke layar, yang belum diukur.

**Batas pengukuran:** yang dibandingkan adalah isi frame dan kotak yang dipilih program, bukan gambar akhir di layar. Pada satu dari empat tangkapan layar tanggal 2026-12-24, kotak terlihat tertinggal satu frame (sekitar 67 ms). Kemungkinan video dan canvas tidak selalu diperbarui browser pada saat yang sama, atau itu akibat proses tangkapan layar. Penyebab dan seringnya belum diukur.

**Pemeriksaan pengukur:** dengan `DEBUG_OFFSET_MS=500`, selisih terbaca 470 ms dan tes gagal, sesuai harapan. Hasilnya bukan tepat 500 ms karena jarak antar frame 67 ms.

## Satu pengukuran yang gagal

Satu pengukuran 60 detik lain gagal: 12,6% frame mode `exact` tidak punya kotak (batasnya 5%), dan mode `fixed` mencapai p90 800 ms dan maksimum 4.900 ms. Kotak `exact` yang tampil tetap benar (p95 0 ms, maksimum 140 ms).

Saat itu Chrome ketiga dibuka di laptop yang sama, dan kamera baru saja diulang. Ketika kondisi itu ditiru, kegagalannya tidak terulang, tetapi membuka Chrome tambahan membuat paket terlambat sampai 501 ms, melebihi penahan video 400 ms. Dugaannya beban laptop, **belum terbukti**. Perlu diperhatikan lagi di PC lab (Task 6 Step 6).

## Perubahan dari rencana

Rencana memakai `abs-capture-time` untuk mengetahui waktu tiap frame di browser. MediaMTX 1.23.0 tidak mendukungnya, jadi `captureTimestamp` tidak pernah tersedia.

Gantinya, kotak dicocokkan lewat **nomor RTP**. MediaMTX memberi nomor yang sama untuk satu frame ke semua pembaca aliran, baik mesin analitik (RTSP) maupun browser (WebRTC). Paket kotak mendapat isian `rtp`. Keuntungannya, kecocokan tidak bergantung pada jam apa pun.

- Ini perilaku MediaMTX, bukan jaminan dari dokumentasinya. Versi MediaMTX harus dikunci, dan pengukuran ini diulang setiap kali versinya naik.
- Browser yang tidak memberikan nomor RTP beralih ke mode `fixed`. Baru Chrome yang diuji.
- `t_ms` tetap dikirim untuk data dan alert. Pada paling lama 10 detik pertama setelah kamera tersambung, waktu dari RTCP pernah meleset sekitar 0,7 detik ke masa depan, jadi nilainya dibatasi ke waktu sekarang.
