# Hasil Fase 3: Zona

Diuji pada 24 Desember 2026 di laptop, dengan backend, database, MediaMTX, dan Chrome yang sebenarnya. Kamera berasal dari video yang diputar ulang, dan kotak orangnya data contoh. Fase ini baru menggambar dan menampilkan zona. Orang di dalam zona belum dihitung.

## Tampilan

| Gambar | Isi |
|---|---|
| ![Menggambar zona](gambar/fase-3-gambar-zona.png) | Admin menggambar area antrean di atas gambar kamera. Zona lain diredupkan |
| ![Zona di Live](gambar/fase-3-live-zona.png) | Zona (biru) dan kotak orang (kuning) di halaman Live |
| ![Zona di HP](gambar/fase-3-live-zona-hp.png) | Halaman yang sama di layar HP |

## Hasil uji

| Yang dicoba | Hasil yang diharapkan | Hasil |
|---|---|---|
| Menggambar meja dengan empat klik | Titik tersimpan meleset paling banyak 1% dari tempat klik, dan zonanya tampil di Live | Sesuai |
| Membalik arah pintu | Urutan titik di database terbalik | Sesuai |
| Menggambar area yang garisnya saling memotong | Ditolak dengan penjelasan, gambarnya tidak hilang, dan bisa dirapikan lalu disimpan | Sesuai |
| Menggeser titik dengan tombol panah | Bergeser 1% tiap tekan | Sesuai |
| Membuka halaman zona saat video tidak bisa diambil | Tidak bisa menggambar, tetapi zona lama bisa diganti namanya dan dihapus | Sesuai |
| Superadmin mengganti toko di halaman zona | Halaman memberi tahu kamera itu bukan milik toko tersebut | Sesuai |
| Menekan Escape saat zona sedang disimpan | Penyimpanan selesai dulu. Jika ditolak, gambarnya masih ada | Sesuai setelah diperbaiki |
| Server gagal memuat ulang daftar zona sesudah menyimpan atau menghapus | Daftar tetap menampilkan keadaan terbaru | Sesuai setelah diperbaiki |
| Mematikan "Zona" di Live, lalu memuat ulang halaman | Zona tetap tersembunyi | Sesuai |
| Mematikan "Kotak" di Live | Kotak hilang, jumlah orang tetap dihitung | Sesuai |
| Gambar video 4:3 di panggung 16:9 | Zona dan kotak menempel pada gambar, selisih paling banyak 2 piksel | Sesuai setelah diperbaiki. Sebelumnya kotak melenceng 95 piksel |
| Admin Toko B membaca, membuat, mengubah, dan menghapus zona Toko A | Ditolak (404) | Sesuai |
| Pegawai membuat, mengubah, dan menghapus zona di tokonya | Ditolak (403) | Sesuai |
| Membuka semua endpoint zona tanpa login | Ditolak (401) | Sesuai |

Tesnya ada di `backend/tests/test_zones.py`, `web/e2e/zones.spec.ts`, `web/e2e/zones-editor.spec.ts`, dan `web/e2e/access.spec.ts`.

## Sinkronisasi setelah ada zona

Pengukuran Fase 1 diulang satu kali selama 60 detik, tanpa tes lain yang berjalan.

| Mode | Sampel | Tanpa kotak | Median | p90 | p95 | Terbesar |
|---|---|---|---|---|---|---|
| Nomor frame (`exact`) | 756 | 0% | 0 ms | 0 ms | 0 ms | 0 ms |
| Jeda tetap (`fixed`) | 755 | 0% | 0 ms | 70 ms | 130 ms | 270 ms |

Targetnya p90 paling banyak 300 ms. Hasil di laptop ini pernah tidak stabil di Fase 2, jadi pengukuran untuk buku tetap diulang di PC lab.

## Batas

- Memulai gambar baru memerlukan mouse atau sentuhan. Keyboard hanya bisa menggeser titik yang sudah ada.
- Zona tidak ikut bergeser jika kameranya digeser.
- Uji 4:3 memakai gambar buatan di browser, belum kamera 4:3 yang sebenarnya.
