# Hasil Fase 5A: Pelacakan dan Re-ID (sementara)

Diukur 26 Desember 2026 di laptop dengan `media/resto1.mp4` (157 detik, 5 frame per detik, YOLO11n, OSNet x0_25 MSMT17). Videonya pendek, orangnya sama sepanjang video, dan tidak ada catatan manual. Jadi semua angka di sini **sementara** dan diukur ulang di PC lab (Task 8).

## Pelacakan: syarat tumpang tindih

Dengan setelan bawaan pustaka (IoU 0,1), nomor orang yang tertutup pindah ke orang di sebelahnya. Satu nomor menempel pada enam orang berbeda dalam 75 detik.

"Tampak tertukar" berarti dua potongan dari pelacakan yang sama, berjarak minimal 10 detik, dengan kemiripan di bawah 0,6. "Pejalan" adalah kotak buatan selebar 56 piksel yang melintang; angkanya bagian waktu ia punya nomor.

| Syarat | Tampak tertukar, detik 0-75 | detik 75-157 | Jumlah pelacakan | Pejalan 1,4 m/detik | 1,6 m/detik |
|---|---|---|---|---|---|
| 0,1 (bawaan) | 66,1% | 16,1% | 36 dan 35 | 95% | 95% |
| 0,3 | 36,8% | 12,0% | 51 dan 56 | 95% | 90% |
| 0,4 | 2,1% | 6,3% | 69 dan 72 | 50% | 0% |
| **0,2 jika sendirian, 0,4 jika berdekatan** | 4,5% | 6,5% | 66 dan 69 | 95% | 95% |

Yang dipakai baris terakhir. Pelacakan lebih sering terputus, tetapi itu disambung lagi oleh Re-ID, sedangkan nomor yang tertukar tidak bisa diperbaiki.

## Re-ID: kemiripan

Dihitung dengan `python3 -m ivs_engine.similarity`, setelah pelacakan diperbaiki.

| | Pasangan | 5% terendah | Nilai tengah | 5% tertinggi |
|---|---|---|---|---|
| Orang yang sama | 2.346 | 0,58 | 0,86 | 0,94 |
| Orang berbeda | 48.895 | 0,41 | 0,52 | 0,70 |

| Ambang | Orang yang sama lolos | Orang berbeda lolos |
|---|---|---|
| 0,65 | 90,6% | 10,4% |
| 0,70 | 85,1% | 4,7% |
| **0,75** | 79,7% | 1,9% |
| 0,80 | 70,5% | 1,0% |

## Jumlah nomor orang dalam 75 detik

Orang yang sebenarnya terlihat sekitar 13, dihitung sekilas dari potongan gambar.

| Aturan | Nomor |
|---|---|
| Sesuai rencana awal, ambang 0,75 | 40 |
| Ditambah dua aturan di bawah, ambang 0,75 | 24, sekitar 3 di antaranya mencampur dua orang |
| Sama, ambang 0,70 | 21, sekitar 4 di antaranya mencampur dua orang |

1. Kotak yang hampir seluruhnya tertutup kotak lain tidak dipakai mengenali, dan tidak dianggap bukti bahwa keduanya orang berbeda.
2. Dua calon yang sama miripnya tidak dianggap saingan, jika keduanya juga mirip satu sama lain dan belum pernah terlihat bersamaan. Mereka mungkin satu orang yang terlanjur punya dua nomor.

## Nomor saat video diputar berulang

Orangnya sama di setiap putaran (157 detik). Diukur setelah tiga perbaikan: nomor ganda digabung, pelacakan yang pindah orang diperiksa ulang, dan orang yang tidak pernah masuk lewat pintu dilupakan setelah 10 menit tidak terlihat.

| Putaran | Nomor yang pernah dipakai | Orang yang diingat |
|---|---|---|
| 1 | 39 | 33 |
| 2 | 64 | 46 |
| 3 | 76 | 44 |
| 4 | 87 | 43 |

Yang diingat berhenti bertambah, jadi memori dan ukuran simpanan terbatas. Nomor baru tetap muncul untuk orang yang sama. Untuk hitungan pengunjung, ini hanya berpengaruh pada orang yang melewati pintu.

## Batas

- **Jumlah pengunjung dan yang kembali adalah perkiraan, dan bisa salah ke dua arah.** Orang yang mendapat nomor baru setelah masuk akan terhitung sebagai pengunjung baru saat kembali. Sebaliknya, 1,9% pasangan orang berbeda lolos ambang, dan peluang itu berlaku untuk setiap orang yang diingat. Jadi makin ramai harinya, makin besar kemungkinan pengunjung baru dianggap kembali. Besarnya belum diukur.
- Task 8 perlu video panjang dengan banyak orang berbeda yang lewat pintu, lalu melaporkan berapa yang salah dianggap kembali dan berapa yang salah dianggap baru, dibandingkan dengan jumlah orang yang diingat.
- Satu orang masih bisa mendapat beberapa nomor, terutama saat berganti posisi dari duduk ke berdiri. Pengunjung yang kembali lalu bisa terhitung sebagai pengunjung baru.
- Dua orang yang saling menutupi masih bisa tertukar.
- Batas aturan disetel pada video yang sama dengan yang dinilai, jadi hasil di video lain bisa lebih buruk.
