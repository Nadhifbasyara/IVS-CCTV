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
