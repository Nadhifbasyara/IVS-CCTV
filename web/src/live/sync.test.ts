import { expect, test } from 'vitest'
import { BoxBuffer, isSample, rtpDeltaMs, type Box } from './sync'

const box: Box = { x: 0, y: 0, w: 0.1, h: 0.1, conf: 1, track_id: null, zone: null, person: null }
// Waktu dan nomor RTP berjalan bersama: 90 hitungan RTP per milidetik.
const pkt = (tMs: number, boxes: Box[] = [box], rtp = (tMs * 90) >>> 0) => ({ camera: 'a', t_ms: tMs, rtp, boxes, source: 'marker' as const })

function buffer(...packets: ReturnType<typeof pkt>[]) {
  const b = new BoxBuffer()
  packets.forEach((p) => b.push(p))
  return b
}

test('selisih RTP dalam milidetik', () => {
  expect(rtpDeltaMs(9000, 0)).toBe(100)
  expect(rtpDeltaMs(0, 9000)).toBe(-100)
})

test('RTP kembali ke nol tidak membuat waktu melompat', () => {
  expect(rtpDeltaMs(4500, 2 ** 32 - 4500)).toBe(100)
  const b = buffer(pkt(1000, [], 2 ** 32 - 4500), pkt(1100, [box], 4500))
  expect(b.atRtp(4500)?.t_ms).toBe(1100)
  expect(b.atRtp(2 ** 32 - 4500)?.t_ms).toBe(1000)
})

test('memilih paket terdekat, dan null di luar toleransi', () => {
  const b = buffer(pkt(1000), pkt(1100))
  expect(b.atRtp(1080 * 90)?.t_ms).toBe(1100)
  expect(b.atRtp(1300 * 90)).toBeNull()
  expect(b.atTime(1080)?.t_ms).toBe(1100)
  expect(b.atTime(1300)).toBeNull()
})

test('paket kosong menghapus kotak', () => {
  const b = buffer(pkt(1000, [box]), pkt(1066, []))
  expect(b.atRtp(1070 * 90)?.boxes).toEqual([])
})

test('hanya menyimpan 10 detik terakhir', () => {
  const b = buffer(pkt(1000), pkt(11_001))
  expect(b.atTime(1000)).toBeNull()
  expect(b.newest()?.t_ms).toBe(11_001)
})

test('paket sebelum kamera tersambung ulang dibuang', () => {
  const b = buffer(pkt(1000, [box], 5000), pkt(2000, [box], 3_000_000_000))
  expect(b.atRtp(5000)).toBeNull()
  expect(b.atRtp(3_000_000_000)?.t_ms).toBe(2000)
})

test('kosong', () => {
  expect(new BoxBuffer().newest()).toBeNull()
  expect(new BoxBuffer().atRtp(0)).toBeNull()
})

test('hanya orang buatan dan kotak uji yang diberi label contoh', () => {
  expect((['sample', 'marker', 'python', 'deepstream'] as const).map(isSample)).toEqual([true, true, false, false])
})
