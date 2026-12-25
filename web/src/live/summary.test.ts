import { expect, test } from 'vitest'
import type { Camera } from '../api/types'
import { gridPage } from './layout'
import { storeClock, summarize } from './summary'

const camera = (id: number, name: string, status: Camera['status'] = 'online'): Camera => ({ id, name, host: 'h', enabled: true, status, modules: [] })
const [area, kasir, dapur] = [camera(1, 'Area Makan'), camera(2, 'Kasir'), camera(3, 'Dapur')]
const dead = (item: Camera): Camera => ({ ...item, status: 'offline' })

test('judul menyebut keadaan toko', () => {
  expect(summarize([area, kasir], {}, 'live')).toEqual({ title: 'Semua kamera terpantau', problems: [] })
  expect(summarize([kasir], {}, 'live').title).toBe('Kasir terpantau')
  expect(summarize([area, dead(kasir)], {}, 'live').title).toBe('Kasir tidak terpantau')
  expect(summarize([dead(area), dead(kasir)], {}, 'live').title).toBe('Area Makan dan Kasir tidak terpantau')
  expect(summarize([dead(area), dead(kasir), dead(dapur)], {}, 'live').title).toBe('3 kamera tidak terpantau')
})

test('tanpa deteksi orang, kamera tidak disebut terpantau', () => {
  expect(summarize([area, kasir], {}, 'stopped').title).toBe('Semua kamera tersambung')
})

test('video yang gagal di perangkat ini tidak disebut baik, dan bukan kamera mati', () => {
  expect(summarize([area, kasir], { 1: 'offline', 2: 'live' }, 'live')).toEqual({
    title: 'Video Area Makan gagal dibuka di perangkat ini',
    problems: [{ camera: area, text: 'Video gagal dibuka' }],
  })
  expect(summarize([area, kasir], { 1: 'offline', 2: 'offline' }, 'live').title).toBe('2 video gagal dibuka di perangkat ini')
  expect(summarize([area, dead(kasir)], { 1: 'offline', 2: 'offline' }, 'live').problems.map(({ text }) => text)).toEqual([
    'Video gagal dibuka',
    'Terputus',
  ])
})

test('status yang tidak diketahui tidak dianggap baik', () => {
  expect(summarize([area, camera(2, 'Kasir', 'unknown')], {}, 'live').title).toBe('Status kamera belum diketahui')
})

const store = { id: 1, name: 'Toko A', timezone: 'Asia/Jakarta', opens_at: '10:00:00', closes_at: '22:00:00' }
const at = (utc: string) => new Date(`2026-12-24T${utc}Z`)

test('jam mengikuti zona waktu toko', () => {
  expect(storeClock(at('07:02:00'), store)).toBe('Kamis, 24 Desember, 14.02 · Buka sampai 22.00')
  expect(storeClock(at('07:02:00'), { ...store, timezone: 'Asia/Jayapura' })).toContain('16.02')
  expect(storeClock(at('00:30:00'), store)).toContain('Tutup, buka pukul 10.00')
  expect(storeClock(at('15:00:00'), store)).toContain('Tutup')
})

test('jam buka yang melewati tengah malam, dan yang belum diisi', () => {
  const night = { ...store, opens_at: '17:00:00', closes_at: '02:00:00' }
  expect(storeClock(at('18:30:00'), night)).toContain('01.30 · Buka sampai 02.00')
  expect(storeClock(at('05:00:00'), night)).toContain('Tutup, buka pukul 17.00')
  expect(storeClock(at('07:02:00'), { ...store, opens_at: null, closes_at: null })).toBe('Kamis, 24 Desember, 14.02')
})

test('dua atau tiga kamera: kamera pertama ditampilkan besar', () => {
  expect([1, 2, 3, 4].map((n) => gridPage(Array(n).fill(0), 0, 0).featured)).toEqual([false, true, true, false])
  expect(gridPage([1, 2], 2, 0).featured).toBe(false)
})
