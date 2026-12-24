import { expect, test } from '@playwright/test'
import { createEmployee, fromEnv, loginAs, loginNew } from './accounts'
import { unique } from './names'

const MARKER_URL = `rtsp://publisher:${fromEnv('PUBLISH_PASSWORD')}@mediamtx:8554/test/marker`

test('admin menambah, mengubah, menonton, dan menghapus kamera', async ({ page }) => {
  const name = unique('Kamera')
  await loginNew(page, 'admin')
  await page.goto('/pengaturan/kamera')
  await page.getByRole('button', { name: 'Tambah kamera' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Nama').fill(name)
  await dialog.getByLabel('Alamat kamera').fill('http://10.0.0.1')
  await dialog.getByRole('button', { name: 'Simpan' }).click()
  await expect(dialog.getByRole('alert')).toContainText('rtsp://')
  await dialog.getByLabel('Alamat kamera').fill(MARKER_URL)
  await dialog.getByRole('button', { name: 'Simpan' }).click()
  await expect(dialog).toBeHidden()

  const row = page.getByRole('listitem').filter({ hasText: name })
  await expect(row.getByText('Tersambung')).toBeVisible({ timeout: 20_000 })
  await expect(row).toContainText('mediamtx')
  await expect(page.locator('body')).not.toContainText(fromEnv('PUBLISH_PASSWORD'))

  const renamed = `${name} baru`
  await row.getByRole('button', { name: 'Ubah' }).click()
  await expect(dialog.getByLabel('Alamat kamera')).toHaveValue('')
  await expect(dialog.getByText('Kosongkan jika tidak diganti')).toBeVisible()
  await dialog.getByLabel('Nama').fill(renamed)
  await dialog.getByRole('button', { name: 'Simpan' }).click()
  const renamedRow = page.getByRole('listitem').filter({ hasText: renamed })
  await expect(renamedRow.getByText('Tersambung')).toBeVisible({ timeout: 1000 })

  await page.getByRole('link', { name: 'Live', exact: true }).click()
  await page.getByRole('link', { name: `Perbesar ${renamed}` }).click()
  await expect(page.locator('video')).toHaveCount(1)
  await expect
    .poll(() => page.locator('video').evaluate((v: HTMLVideoElement) => v.videoWidth), { timeout: 15_000 })
    .toBe(1280)

  await page.goto('/pengaturan/kamera')
  await renamedRow.getByRole('button', { name: 'Hapus' }).click()
  await expect(dialog).toContainText(renamed)
  await dialog.getByRole('button', { name: 'Hapus kamera' }).click()
  await expect(renamedRow).toBeHidden()
})

test('admin menambah pegawai, mengganti sandinya, lalu menonaktifkannya', async ({ page, browser }) => {
  const username = unique('sari')
  await loginNew(page, 'admin')
  await page.goto('/pengaturan/pengguna')
  await page.getByRole('button', { name: 'Tambah pengguna' }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByLabel('Peran')).toBeHidden()
  await dialog.getByLabel('Nama').fill('Sari')
  await dialog.getByLabel('Username').fill(username)
  await dialog.getByLabel('Kata sandi').fill('sandi-sari')
  await dialog.getByRole('button', { name: 'Simpan' }).click()
  await expect(dialog).toBeHidden()

  const row = page.getByRole('listitem').filter({ hasText: username })
  await row.getByRole('button', { name: 'Ganti sandi' }).click()
  await dialog.getByLabel('Kata sandi baru').fill('sandi-sari-2')
  await dialog.getByRole('button', { name: 'Simpan' }).click()
  await expect(dialog).toBeHidden()

  const other = await (await browser.newContext()).newPage()
  await loginAs(other, username, 'sandi-sari-2')
  await row.getByRole('button', { name: 'Nonaktifkan' }).click()
  await dialog.getByRole('button', { name: 'Nonaktifkan' }).click()
  await expect(row.getByText('Nonaktif', { exact: true })).toBeVisible()
  const denied = await other.request.post('/api/login', { data: { username, password: 'sandi-sari-2' } })
  expect(denied.status()).toBe(401)
  await other.context().close()
})

test('superadmin menambah toko beserta adminnya', async ({ page }) => {
  const storeName = unique('Toko')
  const username = unique('admin')
  await loginAs(page, 'super')
  await page.goto('/toko')
  await page.getByRole('button', { name: 'Tambah toko' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Nama').fill(storeName)
  await dialog.getByLabel('Alamat').fill('Jl. Mawar 1')
  await dialog.getByLabel('Jam buka').fill('08:00')
  await dialog.getByLabel('Jam tutup').fill('22:00')
  await dialog.getByRole('button', { name: 'Simpan' }).click()
  const row = page.getByRole('listitem').filter({ hasText: storeName })
  await expect(row).toContainText('08.00–22.00')

  await page.getByLabel('Toko', { exact: true }).selectOption({ label: storeName })
  await page.getByRole('link', { name: 'Pengguna' }).click()
  await page.getByRole('button', { name: 'Tambah pengguna' }).first().click()
  await dialog.getByLabel('Nama').fill('Admin baru')
  await dialog.getByLabel('Username').fill(username)
  await dialog.getByLabel('Kata sandi').fill('sandi-admin')
  await dialog.getByLabel('Peran').selectOption('admin')
  await dialog.getByRole('button', { name: 'Simpan' }).click()
  await expect(page.getByRole('listitem').filter({ hasText: username })).toContainText('Admin toko')

  await loginAs(page, username, 'sandi-admin')
  await page.goto('/live')
  await expect(page.getByText(`Belum ada kamera yang aktif di ${storeName}`)).toBeVisible()
  const stores = await (await page.request.get('/api/stores')).json()
  expect(stores.map((store: { name: string }) => store.name)).toEqual([storeName])

  await loginAs(page, 'super')
  await page.goto('/toko')
  await row.getByRole('button', { name: 'Nonaktifkan' }).click()
  await dialog.getByRole('button', { name: 'Nonaktifkan' }).click()
  await expect(row.getByText('Nonaktif', { exact: true })).toBeVisible()
})

test('pegawai tidak bisa membuka pengaturan', async ({ page }) => {
  const admin = await loginNew(page, 'admin')
  const employee = await createEmployee(page, admin.store.id)
  await loginAs(page, employee.username, employee.password)
  await page.goto('/live')
  await expect(page.getByRole('link', { name: 'Akun' })).toBeVisible()
  for (const name of ['Kamera', 'Pengguna', 'Semua toko']) {
    await expect(page.getByRole('link', { name, exact: true })).toBeHidden()
  }
  for (const path of ['/pengaturan/kamera', '/pengaturan/pengguna', '/toko']) {
    await page.goto(path)
    await expect(page.getByText('Halaman ini tidak tersedia untuk akun Anda')).toBeVisible()
  }
})
