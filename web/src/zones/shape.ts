import type { Point, ZoneKind } from '../api/types'

export const KIND_LABEL: Record<ZoneKind, string> = {
  door: 'Pintu',
  table: 'Meja',
  queue: 'Antrean',
  work_area: 'Area kerja',
}

/** Panah dari tengah garis pintu ke sisi masuk, yaitu sisi kanan arah garis. Hasilnya dalam piksel. */
export function doorArrow([a, b]: Point[], width: number, height: number, length: number): { from: Point; to: Point } {
  const dx = (b[0] - a[0]) * width
  const dy = (b[1] - a[1]) * height
  const scale = length / (Math.hypot(dx, dy) || 1)
  const from: Point = [((a[0] + b[0]) / 2) * width, ((a[1] + b[1]) / 2) * height]
  return { from, to: [from[0] - dy * scale, from[1] + dx * scale] }
}

/** Titik paling atas. Jika ada beberapa, yang paling kiri. */
export const labelAnchor = (points: Point[]): Point =>
  points.reduce((best, point) => (point[1] < best[1] || (point[1] === best[1] && point[0] < best[0]) ? point : best))
