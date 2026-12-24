# IVS Restoran dan Kafe

Rancangan: [`docs/rancangan.md`](docs/rancangan.md). Rencana kerja: [`docs/rencana/README.md`](docs/rencana/README.md).

Versi ini belum punya login, jadi hanya boleh dijalankan di komputer sendiri atau jaringan lokal.

## Menjalankan di laptop

Perlu Docker Desktop, Node.js, dan Google Chrome.

1. Salin `.env.example` menjadi `.env`, lalu isi `INGEST_TOKEN` dengan teks acak.
2. Siapkan video uji (tidak masuk git):

   ```
   ffmpeg -i video-asli.mp4 -an -vf scale=1280:720 -r 15 -c:v libx264 -preset veryfast -pix_fmt yuv420p -bf 0 -g 30 -b:v 2M media/resto1.mp4
   ```

3. Jalankan `docker compose up -d`.
4. Buka <http://localhost:5173/?camera=marker> atau <http://localhost:5173/?camera=resto1>.

## Menjalankan tes

```
docker compose run --rm --no-deps engine python3 -m pytest
docker compose run --rm --no-deps backend python -m pytest
cd web
npm ci
npm test            # tes unit
npm run e2e         # tes di Chrome, perlu `docker compose up -d`, sekitar 4 menit
```

Tes `reconnect` mematikan lalu menyalakan lagi layanan `publisher-marker`.
