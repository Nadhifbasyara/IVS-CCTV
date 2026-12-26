import { expect, test, type Page } from '@playwright/test'
import { loginNew, openCamera } from './accounts'

const canvasIsEmpty = (page: Page) =>
  page.locator('.live-stage canvas').evaluate((canvas: HTMLCanvasElement) => {
    const { data } = canvas.getContext('2d')!.getImageData(0, 0, canvas.width, canvas.height)
    return data.every((value) => value === 0)
  })
const firstPerson = (page: Page) => page.evaluate(() => window.__ivsDebug?.box?.person ?? null)

test('admin bisa menampilkan nomor orang, dan pilihannya diingat', async ({ page }) => {
  await loginNew(page, 'admin')
  await page.goto('/live')
  await expect(page.getByLabel('Nomor')).not.toBeChecked()
  await page.getByRole('link', { name: 'Perbesar Area Makan' }).click()
  await expect.poll(() => firstPerson(page), { timeout: 20_000 }).not.toBeNull()

  // Tanpa kotak, yang tersisa di kanvas hanya nomornya.
  await page.getByLabel('Kotak').uncheck()
  await expect.poll(() => canvasIsEmpty(page)).toBe(true)
  await page.waitForTimeout(1000)
  expect(await canvasIsEmpty(page)).toBe(true)
  await page.getByLabel('Nomor').check()
  // Diperiksa di setiap frame, karena kanvas kosong sesaat ketika deteksi lebih lambat dari video.
  await page.waitForFunction(() => {
    const canvas = document.querySelector<HTMLCanvasElement>('.live-stage canvas')!
    return canvas.getContext('2d')!.getImageData(0, 0, canvas.width, canvas.height).data.some((value) => value !== 0)
  })

  await page.reload()
  await expect(page.getByLabel('Nomor')).toBeChecked()
})

test('pegawai tidak menerima nomor orang', async ({ page }) => {
  await openCamera(page, 'Area Makan')
  await expect.poll(() => page.evaluate(() => window.__ivsDebug?.box?.track_id ?? null), { timeout: 20_000 }).not.toBeNull()
  expect(await firstPerson(page)).toBeNull()
  await expect(page.getByLabel('Nomor')).toHaveCount(0)
})
