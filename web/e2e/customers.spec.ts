import { expect, test, type Page } from '@playwright/test'
import { loginNew } from './accounts'
import { unique } from './names'

const hour = (index: number, visitors: number | null) => ({
  starts_at: new Date(Date.UTC(2026, 11, 24, 1 + index)).toISOString(),
  visitors,
  returning: visitors === null ? null : 1,
})
const CUSTOMERS = {
  starts_at: '2026-12-24T01:00:00Z',
  ends_at: '2026-12-24T05:00:00Z',
  hours: [hour(0, 7), hour(1, null), hour(2, 14), hour(3, 0)],
  out: 20,
  tables: [
    { zone_id: 1, name: 'Meja 1', observed: true, visits: 6, occupied_seconds: 15_000, median_seconds: 2520, incomplete: 1 },
    { zone_id: 2, name: 'Meja 2', observed: true, visits: 0, occupied_seconds: 0, median_seconds: null, incomplete: 0 },
    { zone_id: 3, name: 'Meja 3', observed: false, visits: 0, occupied_seconds: 0, median_seconds: null, incomplete: 0 },
  ],
  queues: [{ zone_id: 4, name: 'Kasir', observed: true, people: 31, median_seconds: 180, max_seconds: 660, incomplete: 0 }],
  sample: true,
}
const EMPTY = {
  ...CUSTOMERS,
  hours: [hour(0, null)],
  out: null,
  tables: [CUSTOMERS.tables[2]],
  queues: [],
  sample: false,
}
const seconds = Array(576).fill(0)
seconds[17 * 32 + 31] = 720
const HEAT = { columns: 32, rows: 18, seconds, observed_seconds: 7200, sample: true }

const mock = (page: Page, body: unknown = CUSTOMERS) =>
  page.route('**/api/stores/*/customers?*', (route) => route.fulfill({ json: body }))
const mockHeat = (page: Page, body: unknown = HEAT) =>
  page.route('**/api/cameras/*/heatmap?*', (route) => route.fulfill({ json: body }))
const noVideo = (page: Page) => page.route('**/api/cameras/*/live', (route) => route.fulfill({ status: 502, body: '' }))

test('nilai tengah, yang tidak lengkap, dan yang tidak teramati', async ({ page }) => {
  await loginNew(page, 'admin')
  await mock(page)
  await mockHeat(page)
  await page.goto('/ringkasan')
  await page.getByRole('link', { name: 'Pelanggan' }).click()
  await expect(page).toHaveURL(/\/pelanggan$/)
  const row = (name: string) => page.getByRole('row').filter({ has: page.getByRole('rowheader', { name }) })
  await expect(row('Meja 1')).toContainText('42 menit')
  await expect(row('Meja 1')).toContainText('4 jam 10 menit')
  await expect(row('Meja 1')).toContainText('1 tidak lengkap')
  await expect(row('Meja 2').getByRole('cell').first()).toHaveText('0')
  await expect(row('Meja 3')).toContainText('Tidak ada data')
  await expect(row('Meja 3')).not.toContainText('0')
  await expect(row('Kasir')).toContainText('31')
  await expect(row('Kasir')).toContainText('3 menit')
  await expect(row('Kasir')).toContainText('11 menit')
  await expect(page.getByRole('main')).toContainText('21 pengunjung, 3 kembali, 20 keluar')
  await expect(page.getByText('Pegawai yang lewat pintu atau meja ikut terhitung')).toBeVisible()
  await expect(page.getByRole('main').getByText('Data contoh')).toBeVisible()
})

test('hari tanpa data tidak menampilkan angka', async ({ page }) => {
  await loginNew(page, 'admin')
  await mock(page, EMPTY)
  await mockHeat(page, { ...HEAT, seconds: Array(576).fill(0), observed_seconds: 0, sample: false })
  await page.goto('/pelanggan?tanggal=2020-01-02')
  await expect(page.getByText('Kamis, 2 Januari 2020')).toBeVisible()
  await expect(page.getByText('Belum ada data')).toBeVisible()
  await expect(page.getByRole('table')).toHaveCount(0)
})

test('data asli dari server tampil', async ({ page }) => {
  await loginNew(page, 'admin')
  await page.goto('/pelanggan')
  await expect(page.getByRole('rowheader', { name: 'Meja 1' })).toBeVisible()
  await expect(page.getByText('Belum ada zona antrean')).toBeVisible()
  await page.goto('/pelanggan?tanggal=2020-01-02')
  await expect(page.getByText('Belum ada data')).toBeVisible()
})

test('heatmap tampil di atas gambar kamera', async ({ page }) => {
  await loginNew(page, 'admin')
  await mock(page)
  await mockHeat(page)
  await page.goto('/pelanggan')
  await page.getByLabel('Kamera').selectOption({ label: 'Area Makan' })
  const heat = page.getByRole('img', { name: /^Heatmap Area Makan/ })
  await expect(heat).toHaveAccessibleName('Heatmap Area Makan: paling lama ditempati di kanan bawah')
  await expect(page.locator('.heat-stage canvas')).toHaveCount(2, { timeout: 15_000 })
  await heat.hover({ position: { x: 3, y: 3 } })
  await expect(page.locator('.heat-readout')).toContainText('tidak ada orang')
})

test('kamera mati: heatmap tetap tampil di latar polos', async ({ page }) => {
  await loginNew(page, 'admin')
  await mock(page)
  await mockHeat(page)
  await noVideo(page)
  await page.goto('/pelanggan')
  await expect(page.getByRole('img', { name: /^Heatmap/ })).toBeVisible()
  await expect(page.getByText('Gambar kamera tidak bisa diambil, jadi heatmap tampil di latar polos.')).toBeVisible()
  await expect(page.locator('.heat-stage canvas')).toHaveCount(1)
})

test('pegawai tidak bisa membuka halaman Pelanggan', async ({ page }) => {
  await loginNew(page, 'employee')
  await page.goto('/ringkasan')
  await expect(page.getByRole('link', { name: 'Live' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Pelanggan' })).toHaveCount(0)
  await page.goto('/pelanggan')
  await expect(page.getByText('Halaman ini tidak tersedia untuk akun Anda.')).toBeVisible()
})

test('batas antrean dan modul kamera bisa diatur', async ({ page }) => {
  const { store } = await loginNew(page, 'admin')
  const camera = { name: unique('Kamera'), rtsp_url: 'rtsp://10.255.255.1/1' }
  const { id } = await (await page.request.post(`/api/stores/${store.id}/cameras`, { data: camera })).json()
  const name = unique('Zona')
  const points = [[0.1, 0.1], [0.3, 0.1], [0.3, 0.3], [0.1, 0.3]]
  await page.request.post(`/api/cameras/${id}/zones`, { data: { name, kind: 'queue', points } })

  await page.goto(`/pengaturan/kamera/${id}/zona`)
  await page.getByRole('button', { name: `Ubah ${name}` }).click()
  const limit = page.getByLabel('Beri tahu mulai (orang)')
  await expect(limit).toHaveValue('5')
  await limit.fill('8')
  await page.getByRole('button', { name: 'Simpan' }).click()
  await page.getByRole('button', { name: `Ubah ${name}` }).click()
  await expect(limit).toHaveValue('8')

  await page.goto('/pengaturan/kamera')
  await page.getByRole('button', { name: `Ubah ${camera.name}` }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByLabel('Analitik pelanggan')).toBeChecked()
  await dialog.getByLabel('Analitik pelanggan').uncheck()
  await expect(dialog).toContainText('Pengunjung, meja, antrean, dan heatmap di kamera ini tidak dicatat lagi')
  await dialog.getByRole('button', { name: 'Simpan' }).click()
  await expect(dialog).toBeHidden()
  const cameras = await (await page.request.get(`/api/stores/${store.id}/cameras`)).json()
  expect(cameras.find((item: { id: number }) => item.id === id).modules).toEqual(['pegawai'])
  await page.request.delete(`/api/cameras/${id}`)
})

test.describe('di HP', () => {
  test.use({ viewport: { width: 390, height: 844 } })

  test('tabel dan heatmap tidak menggeser halaman', async ({ page }) => {
    await loginNew(page, 'admin')
    await mock(page)
    await mockHeat(page)
    await noVideo(page)
    await page.goto('/pelanggan')
    await expect(page.getByRole('img', { name: /^Heatmap/ })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  })
})
