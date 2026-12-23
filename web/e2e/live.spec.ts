import { expect, test } from '@playwright/test'

for (const camera of ['marker', 'resto1']) {
  test(`video ${camera} berjalan`, async ({ page }) => {
    await page.goto(`/?camera=${camera}`)
    const video = page.locator('video')
    const read = (key: 'videoWidth' | 'currentTime') =>
      video.evaluate((v: HTMLVideoElement, k) => v[k], key)

    await expect.poll(() => read('videoWidth'), { timeout: 10_000 }).toBe(1280)
    const start = await read('currentTime')
    await expect.poll(() => read('currentTime'), { timeout: 10_000 }).toBeGreaterThan(start + 1)
  })
}
