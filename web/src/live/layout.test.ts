import { expect, test } from 'vitest'
import type { Camera } from '../api/types'
import { cameraHealth, playerNotice } from './health'
import { gridPage } from './layout'

const cameras = (n: number) => Array.from({ length: n }, (_, i) => i + 1)

test('susunan otomatis mengikuti jumlah kamera', () => {
  expect([1, 2, 4, 5, 9, 12].map((n) => gridPage(cameras(n), 0, 0).columns)).toEqual([1, 2, 2, 3, 3, 3])
  expect(gridPage(cameras(5), 0, 0).rows).toBe(2)
})

test('kamera yang tidak muat pindah ke halaman berikutnya', () => {
  expect(gridPage(cameras(12), 0, 1)).toMatchObject({ pages: 2, page: 1, first: 9, shown: [10, 11, 12] })
  expect(gridPage(cameras(5), 2, 1).shown).toEqual([5])
})

test('halaman yang sudah tidak ada kembali ke halaman terakhir', () => {
  expect(gridPage(cameras(3), 2, 4)).toMatchObject({ page: 0, shown: [1, 2, 3] })
})

const camera = (status: Camera['status']): Camera => ({ id: 1, name: 'A', host: 'h', enabled: true, status, modules: [] })

test('status kamera digabung dengan pemutar', () => {
  expect(cameraHealth(camera('online'), 'offline').text).toBe('Video gagal dibuka')
  expect(cameraHealth(camera('offline'), 'live').text).toBe('Terputus')
  expect(cameraHealth(camera('unknown'), 'live').text).toBe('Tersambung')
  expect(cameraHealth(camera('unknown')).text).toBe('Belum diketahui')
  expect(playerNotice(camera('online'), 'live')).toBeNull()
  expect(playerNotice(camera('offline'), 'offline')).toContain('Kamera terputus')
})
