import { expect, test, type Page } from '@playwright/test'
import { loginNew } from './accounts'

const hour = (index: number, visitors: number | null, returning = 0) => ({
  starts_at: new Date(Date.UTC(2026, 11, 24, 1 + index)).toISOString(), // mulai 08.00
  visitors,
  returning: visitors === null ? null : returning,
})

const SUMMARY = {
  day: '2026-12-24',
  visitors: 21,
  tables: { occupied: 3, total: 4, unknown: 0 },
  queue: { people: 2, zones: 1, unknown: 0 },
  areas: { empty: 1, total: 1, unknown: 0 },
  hours: [hour(0, 7, 2), hour(1, null), hour(2, 14), hour(3, 0)],
  sample: true,
  missing: [] as string[],
}

const mock = (page: Page, changes: Partial<Record<keyof typeof SUMMARY, unknown>> = {}) =>
  page.route('**/api/stores/*/summary', (route) => route.fulfill({ json: { ...SUMMARY, ...changes } }))
const mockAlerts = (page: Page, alerts: unknown[]) =>
  page.route('**/alerts?open=true', (route) => route.fulfill({ json: alerts }))
const card = (page: Page, name: string) => page.getByRole('group', { name, exact: true })

test('halaman pertama setelah masuk, dengan empat angka', async ({ page }) => {
  await loginNew(page, 'employee')
  await mock(page)
  await mockAlerts(page, [])
  await page.goto('/')
  await expect(page).toHaveURL(/\/ringkasan$/)
  await expect(page.getByRole('main')).toContainText('Kamis, 24 Desember 2026')
  await expect(card(page, 'Pengunjung')).toContainText('21')
  await expect(card(page, 'Meja terisi')).toContainText('3 dari 4')
  await expect(card(page, 'Antrean')).toContainText('2 orang')
  await expect(card(page, 'Area kosong')).toContainText('1 dari 1')
  await expect(page.getByRole('main').getByText('Data contoh')).toBeVisible()
  await expect(page.getByText('Tidak ada yang perlu ditindaklanjuti')).toBeVisible()
})

test('jam tanpa data digambar berbeda dari jam bernilai 0', async ({ page }) => {
  await loginNew(page, 'employee')
  await mock(page)
  await page.goto('/ringkasan')
  await expect(page.getByRole('img', { name: /^Pengunjung per jam/ })).toHaveAccessibleName(
    'Pengunjung per jam: paling ramai pukul 10.00 dengan 14 orang. 1 jam tanpa data.',
  )
  await expect(page.locator('.bar-column').nth(1)).toHaveClass(/unknown/)
  await expect(page.locator('.bar-column').nth(3)).not.toHaveClass(/unknown/)
  await page.locator('.bar-column').first().hover()
  await expect(page.locator('.chart-tip')).toContainText('08.00–09.00')
  await expect(page.locator('.chart-tip')).toContainText('7 pengunjung')
  await expect(page.locator('.chart-tip')).toContainText('2 kembali')
  await page.getByText('Lihat sebagai tabel').click()
  await expect(page.getByRole('row', { name: '09.00 tidak ada data tidak ada data' })).toBeVisible()
  await expect(page.getByRole('row', { name: '11.00 0 0' })).toBeVisible()
})

test('zona yang belum digambar dijelaskan, bukan ditulis 0', async ({ page }) => {
  const missing = { visitors: null, hours: [hour(0, null)], queue: { people: null, zones: 0, unknown: 0 }, missing: ['door', 'queue'] }
  await loginNew(page, 'admin')
  await mock(page, missing)
  await page.goto('/ringkasan')
  await expect(card(page, 'Pengunjung')).toContainText('Belum ada zona pintu')
  await expect(card(page, 'Antrean')).toContainText('Belum ada zona antrean')
  await expect(card(page, 'Pengunjung')).not.toContainText('0')
  await expect(card(page, 'Pengunjung').getByRole('link')).toHaveAttribute('href', '/pengaturan/kamera')

  await loginNew(page, 'employee')
  await page.reload()
  await expect(card(page, 'Pengunjung')).toContainText('Belum ada zona pintu')
  await expect(card(page, 'Pengunjung').getByRole('link')).toHaveCount(0)
})

test('kamera yang tidak diamati tidak terlihat seperti toko kosong', async ({ page }) => {
  await loginNew(page, 'employee')
  await mock(page, {
    visitors: null,
    hours: [hour(0, null)],
    tables: { occupied: 1, total: 4, unknown: 1 },
    queue: { people: null, zones: 1, unknown: 1 },
    areas: { empty: 0, total: 2, unknown: 2 },
  })
  await page.goto('/ringkasan')
  for (const name of ['Pengunjung', 'Antrean', 'Area kosong']) await expect(card(page, name)).toContainText('Tidak ada data')
  await expect(card(page, 'Meja terisi')).toContainText('1 dari 4')
  await expect(card(page, 'Meja terisi')).toContainText('1 tidak diketahui')
})

test('alert terbuka tampil satu kali, di bagian yang perlu ditindaklanjuti', async ({ page }) => {
  await loginNew(page, 'employee')
  await mock(page)
  const started = new Date(Date.now() - 6.5 * 60_000).toISOString()
  await mockAlerts(page, [
    { id: 1, kind: 'queue_long', subject: 'Kasir', camera_id: 5, sample: true, people: 6, started_at: started, opened_at: started, ended_at: null, end_reason: null, read_at: null, telegram_failed: false },
  ])
  await page.goto('/ringkasan')
  const todo = page.getByRole('region', { name: 'Perlu ditindaklanjuti' })
  await expect(todo.getByRole('listitem')).toContainText('Antrean Kasir panjang 6 menit')
  await expect(todo.getByRole('link', { name: 'Lihat kamera' })).toHaveAttribute('href', '/live/5')
  await expect(page.getByText('Antrean Kasir panjang 6 menit')).toHaveCount(1)
})

test('antrean yang sebagian kameranya mati menyebut yang tidak diketahui', async ({ page }) => {
  await loginNew(page, 'employee')
  await mock(page, { queue: { people: 0, zones: 2, unknown: 1 } })
  await page.goto('/ringkasan')
  await expect(card(page, 'Antrean')).toContainText('1 antrean tidak diketahui')
})

test('alert yang gagal dimuat tidak disebut aman', async ({ page }) => {
  await loginNew(page, 'employee')
  await mock(page)
  await page.route('**/alerts?open=true', (route) => route.fulfill({ status: 500, body: '' }))
  await page.goto('/ringkasan')
  await expect(page.getByText('Alert tidak bisa dimuat.')).toBeVisible()
  await expect(page.getByText('Belum diketahui, karena alert belum dimuat.')).toBeVisible()
  await expect(page.getByText('Tidak ada yang perlu ditindaklanjuti')).toHaveCount(0)
})

test('data asli dari server tampil, dan kegagalan diberitahukan', async ({ page }) => {
  await loginNew(page, 'employee')
  await page.goto('/ringkasan')
  await expect(card(page, 'Meja terisi')).toContainText(/\d dari \d/)
  await page.route('**/api/stores/*/summary', (route) => route.fulfill({ status: 500, body: '' }))
  await expect(page.getByRole('alert').filter({ hasText: 'Data tidak bisa diperbarui' })).toBeVisible({ timeout: 15_000 })
})

test.describe('di HP', () => {
  test.use({ viewport: { width: 390, height: 844 } })

  test('ringkasan tidak menggeser halaman', async ({ page }) => {
    await loginNew(page, 'employee')
    await mock(page, { hours: Array.from({ length: 24 }, (_, index) => hour(index, index)) })
    await page.goto('/ringkasan')
    await expect(card(page, 'Pengunjung')).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  })
})
