import { expect, test } from 'vitest'
import type { Point, ZoneKind } from '../api/types'
import { click, finish, flip, move, undo, type Draft } from './draft'

const RADIUS: Point = [0.01, 0.02]
const draft = (points: Point[], kind: ZoneKind = 'table', closed = false): Draft => ({ kind, points, closed })
const CORNERS: Point[] = [[0.1, 0.1], [0.4, 0.1], [0.4, 0.4]]

test('klik menambah titik, dan klik ganda diabaikan', () => {
  const one = click(draft([]), [0.123456, 0.5], RADIUS)
  expect(one).toEqual(draft([[0.1235, 0.5]]))
  expect(click(one, [0.13, 0.51], RADIUS)).toBe(one)
  expect(click(one, [0.13, 0.53], RADIUS).points).toHaveLength(2)
})

test('klik titik pertama menutup area setelah ada 3 titik', () => {
  expect(click(draft(CORNERS), [0.105, 0.105], RADIUS)).toEqual(draft(CORNERS, 'table', true))
  expect(click(draft(CORNERS.slice(0, 2)), [0.105, 0.105], RADIUS)).toEqual(
    draft([...CORNERS.slice(0, 2), [0.105, 0.105]]),
  )
})

test('gambar yang sudah tertutup tidak bertambah', () => {
  const closed = draft(CORNERS, 'table', true)
  expect(click(closed, [0.9, 0.9], RADIUS)).toBe(closed)
})

test('pintu tertutup pada titik kedua', () => {
  const one = click(draft([], 'door'), [0.1, 0.5], RADIUS)
  expect(one.closed).toBe(false)
  expect(click(one, [0.9, 0.5], RADIUS)).toEqual(draft([[0.1, 0.5], [0.9, 0.5]], 'door', true))
})

test('area tertutup pada titik ke-20, juga setelah dibuka lagi', () => {
  let current = draft([])
  for (let i = 0; i < 20; i++) current = click(current, [i / 20, (i / 20) ** 2], RADIUS)
  expect(current.closed).toBe(true)
  const reopened = click(undo(current), [0.5, 0.9], RADIUS)
  expect(reopened.points).toHaveLength(20)
  expect(reopened.closed).toBe(true)
})

test('Selesai menutup area hanya jika sudah ada 3 titik', () => {
  expect(finish(draft(CORNERS)).closed).toBe(true)
  expect(finish(draft(CORNERS.slice(0, 2))).closed).toBe(false)
})

test('titik yang digeser tetap di dalam gambar', () => {
  expect(move(draft(CORNERS), 1, [1.2, -0.3]).points[1]).toEqual([1, 0])
  expect(move(draft(CORNERS), 1, [0.33333, 0.2]).points[1]).toEqual([0.3333, 0.2])
})

test('balik arah menukar kedua ujung pintu', () => {
  expect(flip(draft([[0.1, 0.5], [0.9, 0.5]], 'door', true)).points).toEqual([[0.9, 0.5], [0.1, 0.5]])
})

test('undo membuka area, lalu menghapus titik terakhir', () => {
  const opened = undo(draft(CORNERS, 'table', true))
  expect(opened).toEqual(draft(CORNERS))
  expect(undo(opened)).toEqual(draft(CORNERS.slice(0, 2)))
  expect(undo(draft([]))).toEqual(draft([]))
  expect(undo(draft([[0.1, 0.5], [0.9, 0.5]], 'door', true))).toEqual(draft([[0.1, 0.5]], 'door'))
})
