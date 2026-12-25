import { expect, test } from 'vitest'
import { busiest, heatColors } from './heat'

const alpha = (pixels: Uint8ClampedArray) => [...pixels].filter((_, index) => index % 4 === 3)

test('kotak tanpa orang tembus pandang, dan makin lama makin pekat', () => {
  const [none, some, most] = alpha(heatColors([0, 30, 60]))
  expect(none).toBe(0)
  expect(some).toBeGreaterThan(0)
  expect(most).toBeGreaterThan(some)
})

test('satu titik yang sangat ramai tidak menutupi lainnya', () => {
  const seconds = [...Array(99).fill(10), 100_000]
  const pixels = alpha(heatColors(seconds))
  expect(pixels[0]).toBe(pixels[99])
})

test('sedikit kotak berisi di gambar yang hampir kosong tetap terlihat', () => {
  const seconds = Array(576).fill(0)
  seconds[5] = 3
  expect(alpha(heatColors(seconds))[5]).toBeGreaterThan(200)
})

test('tanpa orang sama sekali tidak ada warna', () => {
  expect(alpha(heatColors([0, 0, 0, 0]))).toEqual([0, 0, 0, 0])
})

test('bagian gambar yang paling lama ditempati disebut dengan kata', () => {
  const at = (column: number, row: number) => {
    const seconds = Array(32 * 18).fill(0)
    seconds[row * 32 + column] = 60
    return busiest(seconds, 32, 18)
  }
  expect(at(0, 0)).toBe('kiri atas')
  expect(at(31, 17)).toBe('kanan bawah')
  expect(at(16, 9)).toBe('tengah')
  expect(at(16, 0)).toBe('tengah atas')
  expect(at(0, 9)).toBe('kiri tengah')
  expect(busiest(Array(576).fill(0), 32, 18)).toBeNull()
})
