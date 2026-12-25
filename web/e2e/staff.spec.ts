import { expect, test } from '@playwright/test'
import { loginNew } from './accounts'

const HISTORY = {
  starts_at: '2026-12-24T01:00:00Z',
  ends_at: '2026-12-24T10:00:00Z',
  sample: true,
  areas: [
    {
      zone_id: 1,
      name: 'Kasir',
      duty: { starts_at: '2026-12-24T01:00:00Z', ends_at: '2026-12-24T10:00:00Z' },
      occupied_seconds: 8400,
      empty_seconds: 1600,
      periods: [
        { status: 'occupied', started_at: '2026-12-24T01:00:00Z', ended_at: '2026-12-24T03:12:00Z' },
        { status: 'empty', started_at: '2026-12-24T03:12:00Z', ended_at: '2026-12-24T03:21:00Z' },
        { status: 'occupied', started_at: '2026-12-24T03:21:00Z', ended_at: '2026-12-24T04:00:00Z' },
        { status: 'empty', started_at: '2026-12-24T04:00:00Z', ended_at: '2026-12-24T04:00:30Z' },
      ],
    },
  ],
}

test('admin melihat persentase, garis waktu, dan kejadian kosong', async ({ page }) => {
  await loginNew(page, 'admin')
  await page.route('**/work-areas/history?*', (route) => route.fulfill({ json: HISTORY }))
  await page.goto('/live')
  await page.getByRole('link', { name: 'Pegawai' }).click()
  await expect(page).toHaveURL(/\/pegawai/)
  const area = page.getByRole('listitem').filter({ hasText: 'terisi 84%' })
  await expect(area).toContainText('Kasir')
  await expect(area.getByRole('img')).toHaveAccessibleName('Kasir: terisi 2 jam 20 menit, kosong 26 menit, tidak diketahui 6 jam 13 menit')
  const events = page.getByRole('region', { name: 'Kejadian kosong' })
  await expect(events.getByRole('listitem')).toHaveCount(1)
  await expect(events.getByRole('listitem')).toContainText(/Kasir\s*10\.12–10\.21\s*9 menit/)
  await expect(events).toContainText('1 kejadian di bawah 1 menit tidak ditampilkan')
  await expect(page.getByRole('main').getByText('Data contoh')).toBeVisible()
})

test('data asli dari server tampil, dan hari tanpa data bukan 0%', async ({ page }) => {
  await loginNew(page, 'admin')
  await page.goto('/pegawai')
  await expect(page.getByRole('main').getByText('Kasir').first()).toBeVisible()
  await expect(page.getByRole('main')).toContainText(/terisi \d+%/)
  await expect(page.getByRole('button', { name: 'Hari berikutnya' })).toBeDisabled()

  await page.goto('/pegawai?tanggal=2020-01-02')
  await expect(page.getByText('Kamis, 2 Januari 2020')).toBeVisible()
  await expect(page.getByRole('main')).toContainText('Belum ada data')
  await expect(page.getByRole('main')).not.toContainText('%')
  await page.getByRole('button', { name: 'Hari sebelumnya' }).click()
  await expect(page.getByText('Rabu, 1 Januari 2020')).toBeVisible()
})

test('pegawai tidak bisa membuka halaman Pegawai', async ({ page }) => {
  await loginNew(page, 'employee')
  await page.goto('/live')
  await expect(page.getByRole('link', { name: 'Alert' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Pegawai' })).toHaveCount(0)
  await page.goto('/pegawai')
  await expect(page.getByText('Halaman ini tidak tersedia untuk akun Anda.')).toBeVisible()
})

test.describe('di HP', () => {
  test.use({ viewport: { width: 390, height: 844 } })

  test('garis waktu tidak menggeser halaman', async ({ page }) => {
    await loginNew(page, 'admin')
    await page.route('**/work-areas/history?*', (route) => route.fulfill({ json: HISTORY }))
    await page.goto('/pegawai')
    await expect(page.getByRole('img', { name: /^Kasir/ })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  })
})
