import { expect, test } from '@playwright/test'
import { openCamera } from './accounts'

for (const camera of ['Kamera Uji', 'Area Makan']) {
  test(`video ${camera} berjalan`, async ({ page }) => {
    await openCamera(page, camera)
    const video = page.locator('video')
    const read = (key: 'videoWidth' | 'currentTime') =>
      video.evaluate((v: HTMLVideoElement, k) => v[k], key)

    await expect.poll(() => read('videoWidth'), { timeout: 10_000 }).toBe(1280)
    const start = await read('currentTime')
    await expect.poll(() => read('currentTime'), { timeout: 10_000 }).toBeGreaterThan(start + 1)
  })
}

test.describe('lewat 127.0.0.1', () => {
  test.use({ baseURL: 'http://127.0.0.1:5173' })

  test('video tetap bisa dibuka', async ({ page }) => {
    await openCamera(page, 'Area Makan')
    await expect
      .poll(() => page.locator('video').evaluate((v: HTMLVideoElement) => v.videoWidth), { timeout: 15_000 })
      .toBe(1280)
  })
})
