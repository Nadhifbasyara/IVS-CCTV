import { expect, test } from 'vitest'
import type { Hour } from '../api/types'
import { chartText, niceMax, total } from './hours'

const TZ = 'Asia/Jakarta'
const hour = (index: number, visitors: number | null, returning: number | null = visitors === null ? null : 0): Hour => ({
  starts_at: new Date(Date.UTC(2026, 11, 25, 1 + index)).toISOString(), // mulai 08.00
  visitors,
  returning,
})
const now = new Date(Date.UTC(2026, 11, 25, 4, 30)) // 11.30

test('jumlah hanya dari jam yang teramati', () => {
  expect(total([hour(0, 3), hour(1, null), hour(2, 4)], 'visitors')).toBe(7)
  expect(total([hour(0, 0)], 'visitors')).toBe(0)
  expect(total([hour(0, null)], 'visitors')).toBeNull()
})

test('batas atas sumbu bulat dan tidak pernah 0', () => {
  expect([0, 1, 4, 5, 7, 11, 23, 60, 140].map(niceMax)).toEqual([4, 4, 4, 10, 10, 20, 40, 100, 200])
})

test('grafik diceritakan dengan kata, dan jam yang belum terjadi tidak disebut tanpa data', () => {
  const hours = [hour(0, 3), hour(1, null), hour(2, 14), hour(3, 0), hour(4, null), hour(5, null)]
  expect(chartText(hours, now, TZ)).toBe('Pengunjung per jam: paling ramai pukul 10.00 dengan 14 orang. 1 jam tanpa data.')
  expect(chartText([hour(0, 0)], now, TZ)).toBe('Pengunjung per jam: tidak ada pengunjung.')
  expect(chartText([hour(0, null)], now, TZ)).toBe('Pengunjung per jam: belum ada data.')
})
