import { expect, test } from '@playwright/test'
import { loginAs, loginNew } from './accounts'

test('sandi salah, lalu masuk dan melihat video beserta kotaknya', async ({ page, context }) => {
  const { username, password } = await loginNew(page, 'employee')
  await context.clearCookies()
  await page.goto('/')
  await expect(page).toHaveURL(/\/login$/)
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Kata sandi').fill('salah-sekali')
  await page.getByRole('button', { name: 'Masuk' }).click()
  await expect(page.getByRole('alert')).toHaveText('Username atau kata sandi salah')

  await page.getByLabel('Kata sandi').fill(password)
  await page.getByRole('button', { name: 'Masuk' }).click()
  await expect(page).toHaveURL(/\/ringkasan$/)
  await page.getByRole('link', { name: 'Live', exact: true }).click()
  await page.getByRole('link', { name: 'Kamera Uji' }).click()
  await expect(page).toHaveURL(/\/live\/\d+$/)
  // Alamatnya berganti sedikit lebih dulu daripada isi halaman.
  await expect(page.locator('video')).toHaveCount(1)
  await expect.poll(() => page.locator('video').evaluate((v: HTMLVideoElement) => v.videoWidth), { timeout: 15_000 }).toBe(1280)
  await page.waitForFunction(() => (window as any).__ivsDebug?.box != null, null, { timeout: 15_000 })
  await expect(page.getByRole('banner').getByText('Data contoh')).toBeVisible()
})

test('kembali ke halaman semula setelah masuk', async ({ page, context }) => {
  const { username, password } = await loginNew(page, 'admin')
  await context.clearCookies()
  await page.goto('/akun')
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByText('Sesi habis')).toBeHidden()
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Kata sandi').fill(password)
  await page.getByRole('button', { name: 'Masuk' }).click()
  await expect(page).toHaveURL(/\/akun$/)
})

test('sesi habis saat halaman terbuka', async ({ page, context }) => {
  await loginNew(page, 'employee')
  await page.goto('/live')
  await expect(page.getByRole('link', { name: 'Kamera Uji' })).toBeVisible()
  await context.clearCookies()
  await page.getByRole('link', { name: 'Kamera Uji' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByText('Sesi habis, silakan masuk lagi')).toBeVisible()
})

test('gagal keluar diberitahukan, dan sesi habis tetap terdeteksi', async ({ page, context }) => {
  await loginNew(page, 'employee')
  await page.goto('/akun')
  await page.route('**/api/logout', (route) => route.abort())
  await page.getByRole('button', { name: 'Keluar' }).click()
  await expect(page.getByRole('alert')).toHaveText('Belum keluar. Tidak bisa terhubung ke server')
  await context.clearCookies()
  await page.getByRole('link', { name: 'Live' }).click()
  await expect(page.getByText('Sesi habis, silakan masuk lagi')).toBeVisible()
})

test('superadmin memilih toko', async ({ page }) => {
  await loginAs(page, 'super')
  await page.goto('/live')
  await page.getByLabel('Toko').selectOption({ label: 'Toko B' })
  await expect(page.getByRole('link', { name: 'Kasir' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Kamera Uji' })).toBeHidden()
  await page.reload()
  await expect(page.getByRole('link', { name: 'Kasir' })).toBeVisible()
})

test.describe('di HP', () => {
  test.use({ viewport: { width: 390, height: 844 } })

  test('muat di layar dan menu bisa dibuka', async ({ page }) => {
    await loginNew(page, 'admin')
    await page.goto('/live')
    await expect(page.getByRole('link', { name: 'Kamera Uji' })).toBeVisible()
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
    expect(overflow).toBeLessThanOrEqual(0)
    await expect(page.getByRole('link', { name: 'Akun' })).toBeHidden()
    await page.getByRole('button', { name: 'Menu' }).click()
    await page.getByRole('link', { name: 'Akun' }).click()
    await expect(page).toHaveURL(/\/akun$/)
    await expect(page.getByRole('link', { name: 'Akun' })).toBeHidden()
  })
})
