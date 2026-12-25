import { expect, test } from '@playwright/test'
import { CREATED, unique } from './names'

test('teardown hanya mengenali data buatan tes', () => {
  const created = new RegExp(CREATED)
  for (const prefix of ['Toko', 'Kamera', 'Zona', 'pegawai', 'sari', 'admin']) expect(unique(prefix)).toMatch(created)
  expect(`${unique('Kamera')} baru`).toMatch(created)
  for (const name of ['admin-a', 'admin-yogyakarta', 'pegawai-malioboro', 'Kamera-parkiran1', 'Toko-kemayoran', 'Toko A']) {
    expect(name).not.toMatch(created)
  }
})
