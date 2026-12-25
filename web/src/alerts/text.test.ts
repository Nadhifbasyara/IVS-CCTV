import { expect, test } from 'vitest'
import type { Alert } from '../api/types'
import { alertText, areaText, duration, endText, fullDate, newAlerts } from './text'

const TZ = 'Asia/Jakarta'
const START = '2026-12-24T07:02:00Z' // 14.02
const at = (minutes: number) => new Date(Date.parse(START) + minutes * 60_000)

const alert = (fields: Partial<Alert> = {}): Alert => ({
  id: 1,
  kind: 'area_empty',
  subject: 'Kasir',
  camera_id: 5,
  sample: false,
  people: null,
  started_at: START,
  opened_at: at(5).toISOString(),
  ended_at: null,
  end_reason: null,
  read_at: null,
  telegram_failed: false,
  ...fields,
})
const queue = (fields: Partial<Alert> = {}) => alert({ kind: 'queue_long', people: 6, ...fields })
const camera = (fields: Partial<Alert> = {}) => alert({ kind: 'camera_offline', subject: 'Area Makan', ...fields })

test.each([
  [59_000, 'kurang dari 1 menit'],
  [60_000, '1 menit'],
  [9 * 60_000 + 59_000, '9 menit'],
  [60 * 60_000, '1 jam'],
  [65 * 60_000, '1 jam 5 menit'],
  [-5_000, 'kurang dari 1 menit'],
])('lama %i ms ditulis %s', (ms, expected) => expect(duration(ms)).toBe(expected))

test('tanggal lengkap memakai zona waktu toko', () => {
  expect(fullDate(new Date('2020-01-01T17:00:00Z'), TZ)).toBe('Kamis, 2 Januari 2020')
})

test('alert terbuka menyebut lamanya sampai sekarang', () => {
  expect(alertText(alert(), at(6), TZ)).toBe('Kasir kosong 6 menit, sejak 14.02')
  expect(alertText(camera(), at(3), TZ)).toBe('Kamera Area Makan terputus 3 menit, sejak 14.02')
  expect(alertText(camera({ subject: 'Kamera Uji' }), at(3), TZ)).toBe('Kamera Uji terputus 3 menit, sejak 14.02')
})

test('alert antrean menyebut lamanya, bukan jumlah orang yang bisa sudah berubah', () => {
  expect(alertText(queue(), at(7), TZ)).toBe('Antrean Kasir panjang 7 menit, sejak 14.02')
  expect(alertText(queue({ subject: 'Antrean depan' }), at(7), TZ)).toBe('Antrean depan panjang 7 menit, sejak 14.02')
})

test('alert selesai menyebut lama kejadiannya, bukan sampai sekarang', () => {
  expect(alertText(alert({ ended_at: at(9).toISOString(), end_reason: 'filled' }), at(500), TZ)).toBe(
    'Kasir kosong 9 menit, sejak 14.02',
  )
})

test.each([
  [alert(), 'Masih berlangsung'],
  [alert({ end_reason: 'filled' }), 'Terisi kembali pukul 14.11'],
  [alert({ end_reason: 'unknown' }), 'Status tidak diketahui sejak 14.11'],
  [alert({ end_reason: 'off_duty' }), 'Jam kerja selesai pukul 14.11'],
  [alert({ end_reason: 'removed' }), 'Zona dihapus atau kameranya dinonaktifkan pukul 14.11'],
  [queue({ end_reason: 'normal' }), 'Kembali normal pukul 14.11'],
  [queue({ end_reason: 'off_duty' }), 'Toko tutup pukul 14.11'],
  [queue({ end_reason: 'removed' }), 'Zona dihapus atau kameranya dinonaktifkan pukul 14.11'],
  [camera({ end_reason: 'online' }), 'Tersambung lagi pukul 14.11'],
  [camera({ end_reason: 'off_duty' }), 'Toko tutup pukul 14.11'],
  [camera({ end_reason: 'removed' }), 'Kamera dihapus atau dinonaktifkan pukul 14.11'],
])('akhir alert %#', (item, expected) => {
  const ended = item.end_reason ? { ...item, ended_at: at(9).toISOString() } : item
  expect(endText(ended, TZ)).toBe(expected)
})

test('hanya alert yang belum pernah terlihat yang berbunyi', () => {
  const open = [alert({ id: 3 }), alert({ id: 2 })]
  expect(newAlerts(null, open)).toEqual([])
  expect(newAlerts(new Set([2]), open).map(({ id }) => id)).toEqual([3])
  expect(newAlerts(new Set([2, 3]), open)).toEqual([])
})

test('status area ditulis dengan kata', () => {
  const area = { zone_id: 1, camera_id: 5, name: 'Kasir', since: START, on_duty: true }
  expect(areaText({ ...area, status: 'empty' }, at(3))).toBe('Kasir: kosong 3 menit')
  expect(areaText({ ...area, status: 'occupied' }, at(3))).toBe('Kasir: terisi')
  expect(areaText({ ...area, status: 'unknown', since: null }, at(3))).toBe('Kasir: tidak diketahui')
})
