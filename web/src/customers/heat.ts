/** Satu warna, makin lama makin pekat. Sama dengan warna kotak orang di Live. */
const COLOR = [255, 190, 70]
const LIGHTEST = 50
const DARKEST = 235
const PERCENTILE = 0.98

/** Empat angka per kotak: merah, hijau, biru, dan kepekatan. Kotak tanpa orang tembus pandang. */
export function heatColors(seconds: number[]): Uint8ClampedArray<ArrayBuffer> {
  const used = seconds.filter((value) => value > 0).sort((a, b) => a - b)
  // Bukan nilai terbesar, supaya satu titik yang sangat ramai tidak memucatkan lainnya.
  const top = used[Math.max(0, Math.ceil(used.length * PERCENTILE) - 1)] ?? 1
  const pixels = new Uint8ClampedArray(seconds.length * 4)
  seconds.forEach((value, index) => {
    const alpha = value > 0 ? LIGHTEST + (DARKEST - LIGHTEST) * Math.min(1, value / top) : 0
    pixels.set([...COLOR, alpha], index * 4)
  })
  return pixels
}

const COLUMN_NAMES = ['kiri', 'tengah', 'kanan']
const ROW_NAMES = ['atas', 'tengah', 'bawah']

/** Bagian gambar yang paling lama ditempati, untuk yang tidak bisa melihat warnanya. */
export function busiest(seconds: number[], columns: number, rows: number): string | null {
  const parts = Array(9).fill(0)
  seconds.forEach((value, index) => {
    const column = Math.floor(((index % columns) * 3) / columns)
    const row = Math.floor((Math.floor(index / columns) * 3) / rows)
    parts[row * 3 + column] += value
  })
  const most = Math.max(...parts)
  if (most === 0) return null
  const part = parts.indexOf(most)
  const [column, row] = [COLUMN_NAMES[part % 3], ROW_NAMES[Math.floor(part / 3)]]
  return column === row ? column : `${column} ${row}`
}
