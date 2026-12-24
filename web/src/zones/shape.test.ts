import { expect, test } from 'vitest'
import { doorArrow, labelAnchor } from './shape'

test('panah pintu menunjuk ke sisi kanan arah garis', () => {
  // Kiri ke kanan: sisi kanan adalah bawah layar.
  expect(doorArrow([[0, 0.5], [1, 0.5]], 1000, 500, 40)).toEqual({ from: [500, 250], to: [500, 290] })
  expect(doorArrow([[1, 0.5], [0, 0.5]], 1000, 500, 40)).toEqual({ from: [500, 250], to: [500, 210] })
})

test('panah tetap tegak lurus di layar walaupun gambarnya tidak persegi', () => {
  const { from, to } = doorArrow([[0, 0], [1, 1]], 1600, 900, 10)
  expect((to[0] - from[0]) * 1600 + (to[1] - from[1]) * 900).toBeCloseTo(0)
  expect(Math.hypot(to[0] - from[0], to[1] - from[1])).toBeCloseTo(10)
})

test('nama ditempel di titik paling atas, lalu paling kiri', () => {
  expect(labelAnchor([[0.4, 0.5], [0.6, 0.2], [0.3, 0.2]])).toEqual([0.3, 0.2])
})
