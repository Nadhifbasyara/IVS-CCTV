# Model

Tidak ada model yang dilatih di proyek ini. Alat ini mengunduh bobot yang sudah dilatih dan mengekspornya ke ONNX di `models/` (tidak masuk git). Perlu unduhan sekitar 1 GB, sekali saja.

```
docker build -t ivs-models tools/models
docker run --rm -v ./models:/models ivs-models
```

Tambahkan `python export.py yolo11n` di akhir perintah untuk mengekspor satu model saja.

| Berkas | Masukan | Keluaran | Asal | Lisensi |
|---|---|---|---|---|
| `yolo11n.onnx` | 1 x 3 x 640 x 640 | 1 x 84 x 8400 | Ultralytics 8.4.258, dilatih pada COCO | AGPL-3.0 |
| `yolo11m.onnx` | 1 x 3 x 640 x 640 | 1 x 84 x 8400 | Ultralytics 8.4.258, dilatih pada COCO | AGPL-3.0 |
| `osnet_x0_25.onnx` | n x 3 x 256 x 128 | n x 512 | [kaiyangzhou/osnet](https://huggingface.co/kaiyangzhou/osnet) revisi `a5c5cc0`, dilatih pada MSMT17 (`combineall`) | MIT |

Keluaran YOLO masih mentah: 4 angka kotak dan keyakinan 80 kelas untuk 8400 calon, belum disaring. Panjang ciri OSNet adalah 512.

SHA-256 bobot asal:

```
0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1  yolo11n.pt
d5ffc1a674953a08e11a8d21e022781b1b23a19b730afc309290bd9fb5305b95  yolo11m.pt
cf55163d78fc44c62c82f85ab62d39f10438679b5abe8c698ae08cfa84aa6e18  osnet_x0_25_msmt17_combineall_..._flip_jitter.pth
```
