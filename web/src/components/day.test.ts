import { expect, test } from 'vitest'
import { businessDay, isDay, shiftDay } from './day'

const store = (opens_at: string | null, closes_at: string | null, timezone = 'Asia/Jakarta') => ({ opens_at, closes_at, timezone })
const at = (iso: string) => new Date(`${iso}+07:00`)

test.each([
  ['tanpa jam buka', store(null, null), '2026-12-25T00:30', '2026-12-25'],
  ['sebelum tutup lewat tengah malam', store('17:00:00', '02:00:00'), '2026-12-25T01:59', '2026-12-24'],
  ['sesudah tutup', store('17:00:00', '02:00:00'), '2026-12-25T02:00', '2026-12-25'],
  ['malam hari', store('17:00:00', '02:00:00'), '2026-12-24T23:00', '2026-12-24'],
  ['buka siang saja', store('08:00:00', '22:00:00'), '2026-12-25T01:00', '2026-12-25'],
  ['zona waktu lain', store(null, null, 'Asia/Jayapura'), '2026-12-24T22:30', '2026-12-25'],
])('hari buka: %s', (_, hours, now, expected) => expect(businessDay(hours, at(now))).toBe(expected))

test('geser hari melewati pergantian tahun', () => {
  expect(shiftDay('2026-12-31', 1)).toBe('2027-01-01')
  expect(shiftDay('2027-01-01', -1)).toBe('2026-12-31')
})

test('tanggal dari alamat halaman diperiksa', () => {
  expect(isDay('2026-12-25')).toBe(true)
  for (const bad of [null, '', 'besok', '2026-13-45']) expect(isDay(bad)).toBe(false)
})
