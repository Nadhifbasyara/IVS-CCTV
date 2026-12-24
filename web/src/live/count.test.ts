import { expect, test } from 'vitest'
import { describeCount, PeopleCounter } from './count'

test('memakai nilai tengah satu detik terakhir, supaya angka tidak berkedip', () => {
  const counter = new PeopleCounter()
  for (const [at, people] of [[0, 9], [1100, 3], [1200, 3], [1300, 0], [1400, 3], [1500, 4]]) counter.add(at, people)
  expect(counter.value(1500)).toBe(3)
})

test('tidak terukur berbeda dari nol orang', () => {
  const counter = new PeopleCounter()
  expect(counter.value(0)).toBeNull()
  counter.add(0, 0)
  expect(counter.value(100)).toBe(0)
  counter.add(1500, null)
  expect(counter.value(1500)).toBeNull()
})

test('frame tanpa paket di sela data tidak dihitung', () => {
  const counter = new PeopleCounter()
  for (const [at, people] of [[0, 2], [60, null], [120, null], [180, 2]] as const) counter.add(at, people)
  expect(counter.value(200)).toBe(2)
})

test('kalimat', () => {
  expect(describeCount({ people: 3, sample: false })).toBe('3 orang terlihat')
  expect(describeCount({ people: 3, sample: true })).toBe('3 orang terlihat (contoh)')
  expect(describeCount({ people: 0, sample: false })).toBe('Tidak ada orang terlihat')
  expect(describeCount(null)).toBe('Jumlah orang tidak diketahui')
})
