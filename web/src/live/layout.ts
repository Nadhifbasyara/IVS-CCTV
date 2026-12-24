/** Susunan grid: 0 berarti otomatis, selain itu jumlah kolom dan baris. */
export type GridSize = 0 | 1 | 2 | 3

export const GRID_SIZES: { value: GridSize; label: string }[] = [
  { value: 0, label: 'Otomatis' },
  { value: 1, label: '1×1' },
  { value: 2, label: '2×2' },
  { value: 3, label: '3×3' },
]

/** Membagi kamera ke halaman grid. Paling banyak 9 video terbuka sekaligus. */
export function gridPage<T>(cameras: T[], size: GridSize, page: number) {
  const columns = size || Math.min(3, Math.ceil(Math.sqrt(cameras.length)) || 1)
  const perPage = columns * columns
  const pages = Math.max(1, Math.ceil(cameras.length / perPage))
  const current = Math.min(page, pages - 1)
  const first = current * perPage
  const shown = cameras.slice(first, first + perPage)
  // Dua atau tiga kamera: yang pertama besar, sisanya di sampingnya.
  const featured = size === 0 && (cameras.length === 2 || cameras.length === 3)
  return { featured, columns, rows: Math.ceil(shown.length / columns), pages, page: current, first, shown }
}
