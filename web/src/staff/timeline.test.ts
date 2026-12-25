import { expect, test } from 'vitest'
import type { AreaPeriod } from '../api/types'
import { hourTicks, segments, shareOccupied } from './timeline'

const at = (hour: number) => new Date(Date.UTC(2026, 11, 24, hour))
const period = (status: AreaPeriod['status'], from: number, to: number): AreaPeriod => ({
  status,
  started_at: at(from).toISOString(),
  ended_at: at(to).toISOString(),
})

test('celah di antara periode menjadi tidak diketahui', () => {
  expect(segments([period('occupied', 0, 2), period('empty', 5, 8)], at(0), at(10))).toEqual([
    { status: 'occupied', left: 0, width: 20 },
    { status: 'unknown', left: 20, width: 30 },
    { status: 'empty', left: 50, width: 30 },
    { status: 'unknown', left: 80, width: 20 },
  ])
})

test('periode dipotong ke awal dan akhir', () => {
  expect(segments([period('occupied', 0, 5), period('empty', 5, 12)], at(2), at(8))).toEqual([
    { status: 'occupied', left: 0, width: 50 },
    { status: 'empty', left: 50, width: 50 },
  ])
})

test('periode di luar rentang diabaikan', () => {
  expect(segments([period('occupied', 0, 1), period('empty', 9, 10)], at(2), at(8))).toEqual([
    { status: 'unknown', left: 0, width: 100 },
  ])
})

test('rentang yang belum mulai tidak punya bagian', () => {
  expect(segments([], at(5), at(5))).toEqual([])
})

test('jumlah lebarnya 100', () => {
  const parts = segments([period('occupied', 1, 2), period('empty', 2, 4), period('occupied', 6, 7)], at(0), at(7))
  expect(parts.reduce((sum, { width }) => sum + width, 0)).toBeCloseTo(100)
})

test('persentase tidak menghitung waktu yang tidak diketahui', () => {
  expect(shareOccupied({ occupied_seconds: 84, empty_seconds: 16 })).toBe(84)
  expect(shareOccupied({ occupied_seconds: 0, empty_seconds: 0 })).toBeNull()
  // 100% hanya jika memang tidak pernah kosong.
  expect(shareOccupied({ occupied_seconds: 9999, empty_seconds: 1 })).toBe(99)
  expect(shareOccupied({ occupied_seconds: 1, empty_seconds: 9999 })).toBe(1)
})

test('jam di sumbu waktu paling banyak enam, di jam bulat', () => {
  expect(hourTicks(at(1), at(10)).map((tick) => tick.getUTCHours())).toEqual([2, 4, 6, 8, 10])
  expect(hourTicks(new Date(at(1).getTime() + 1), at(3)).map((tick) => tick.getUTCHours())).toEqual([2, 3])
  expect(hourTicks(at(0), new Date(at(0).getTime() + 24 * 3_600_000)).length).toBeLessThanOrEqual(6)
})
