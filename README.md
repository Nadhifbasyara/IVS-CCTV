# IVS Restoran dan Kafe

Rancangan: [`docs/rancangan.md`](docs/rancangan.md). Rencana kerja: [`docs/rencana/README.md`](docs/rencana/README.md).

Versi ini belum memakai HTTPS, jadi hanya boleh dijalankan di komputer sendiri atau jaringan lokal.

## Menjalankan di laptop

Perlu Docker Desktop, Node.js, dan Google Chrome.

1. Salin `.env.example` menjadi `.env`, lalu isi setiap baris dengan teks acak yang berbeda.
2. Siapkan video uji (tidak masuk git):

   ```
   ffmpeg -i video-asli.mp4 -an -vf scale=1280:720 -r 15 -c:v libx264 -preset veryfast -pix_fmt yuv420p -bf 0 -g 30 -b:v 2M media/resto1.mp4
   ```

3. Jalankan `docker compose up -d`.
4. Isi data contoh: `docker compose exec backend python -m app.cli seed-sample`.
5. Buka <http://localhost:5173>, lalu masuk dengan salah satu akun di bawah. Kata sandinya adalah `SEED_PASSWORD` di `.env`.

| Username | Peran |
|---|---|
| `super` | Superadmin |
| `admin-a` | Admin Toko A |
| `pegawai-a` | Pegawai Toko A |
| `admin-b` | Admin Toko B |

Selama label "Data contoh" tampil, kotak di video adalah orang buatan, bukan hasil deteksi.

Tanpa data contoh, buat superadmin pertama dengan perintah berikut. Perintah yang sama mengganti kata sandinya jika lupa.

```
docker compose exec backend python -m app.cli create-superadmin USERNAME "Nama Lengkap"
```

## Deteksi orang sungguhan di laptop

Hanya satu kamera, paling banyak 5 frame per detik, memakai CPU.

1. Siapkan model sekali saja, lihat [`tools/models/README.md`](tools/models/README.md).
2. Di `.env`, isi `ENGINE_MODE=detect` dan `DETECT_CAMERA=cam-<nomor kamera>`. Nomor kamera sama dengan `id` di database.
3. Jalankan `docker compose up -d --build engine`.

Kembalikan `ENGINE_MODE=sample` untuk memakai data contoh lagi. Data asli dan data contoh pada hari yang sama tidak dicampur: begitu ada data asli, data contoh hari itu tidak ditampilkan.

Untuk mengukur ketepatan dari file video, tanpa layanan lain:

```
docker compose run --rm --no-deps -v ./media:/media:ro engine python3 -m ivs_engine.replay /media/resto1.mp4 --zones /media/zones.json
```

`zones.json` berisi daftar `{"id", "kind", "points", "empty_after_seconds"}`, dengan titik bernilai 0-1.

## Menyiapkan Telegram

Tanpa langkah ini, alert hanya tampil di website.

1. Di Telegram, buka [@BotFather](https://t.me/BotFather), kirim `/newbot`, lalu ikuti petunjuknya.
2. Salin token yang diberikan ke `TELEGRAM_BOT_TOKEN` di `.env`. Jangan kirim token lewat chat, karena siapa pun yang memilikinya bisa memakai bot itu.
3. Jalankan `docker compose up -d backend`.
4. Di website, buka **Akun**, tekan **Hubungkan Telegram**, lalu tekan **Start** di Telegram.

Admin langsung menerima alert tokonya. Superadmin dan pegawai perlu menyalakan "Kirim alert ke Telegram" lebih dulu.

## Menjalankan tes

```
docker compose run --rm --no-deps -v ./media:/media:ro -v ./docs:/docs:ro engine python3 -m pytest
docker compose run --rm backend python -m pytest
cd web
npm ci
npm test            # tes unit
npm run e2e         # tes di Chrome, perlu data contoh, sekitar 7 menit
```

Tes di Chrome memakai layanan yang sedang berjalan, dan membuat akunnya sendiri lewat `super`. `reconnect` mematikan sebentar layanan `publisher-marker`, sedangkan `measure-sync` dan satu tes di `alerts` memulai ulang `engine`, jadi jangan jalankan tesnya secara paralel. Data yang dibuat tes dihapus di akhir.
