import type { Point, ZoneKind } from '../api/types'

/** Zona yang sedang digambar. Setelah `closed`, titiknya hanya bisa digeser. */
export type Draft = { kind: ZoneKind; points: Point[]; closed: boolean }

// Sama dengan backend/app/zones.py.
const MIN_POINTS = 3
const MAX_POINTS = 20

const tidy = (value: number) => Math.round(Math.min(1, Math.max(0, value)) * 10_000) / 10_000
const isNear = (a: Point, b: Point, radius: Point) => Math.hypot((a[0] - b[0]) / radius[0], (a[1] - b[1]) / radius[1]) <= 1

/** `radius` adalah jarak klik terhadap lebar dan tinggi gambar. */
export function click(draft: Draft, point: Point, radius: Point): Draft {
  const { kind, points, closed } = draft
  if (closed) return draft
  if (points.length > 0 && isNear(points.at(-1)!, point, radius)) return draft
  const isArea = kind !== 'door'
  if (isArea && points.length >= MIN_POINTS && isNear(points[0], point, radius)) return { ...draft, closed: true }
  if (points.length >= MAX_POINTS) return { ...draft, closed: true }
  const next: Point[] = [...points, [tidy(point[0]), tidy(point[1])]]
  return { kind, points: next, closed: next.length === (isArea ? MAX_POINTS : 2) }
}

export const canFinish = ({ kind, points, closed }: Draft) => !closed && kind !== 'door' && points.length >= MIN_POINTS

export const finish = (draft: Draft): Draft => (canFinish(draft) ? { ...draft, closed: true } : draft)

export function move(draft: Draft, index: number, [x, y]: Point): Draft {
  return { ...draft, points: draft.points.with(index, [tidy(x), tidy(y)]) }
}

export const flip = (draft: Draft): Draft => ({ ...draft, points: draft.points.toReversed() })

export function undo({ kind, points, closed }: Draft): Draft {
  if (closed && kind !== 'door') return { kind, points, closed: false }
  return { kind, points: points.slice(0, -1), closed: false }
}
