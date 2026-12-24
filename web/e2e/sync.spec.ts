import { expect, test } from '@playwright/test'
import { openCamera } from './accounts'
import { hideRtpTimestamp } from './helpers'

const boxShown = () => (window as any).__ivsDebug?.box != null

test('kotak dicocokkan dengan nomor frame', async ({ page }) => {
  await openCamera(page, 'Kamera Uji')
  await page.waitForFunction(boxShown, null, { timeout: 15_000 })
  expect(await page.evaluate(() => (window as any).__ivsDebug.mode)).toBe('exact')
  await expect(page.getByText('Sinkronisasi perkiraan')).toBeHidden()
})

test('browser tanpa nomor frame memakai jeda tetap', async ({ page }) => {
  await page.addInitScript(hideRtpTimestamp)
  await openCamera(page, 'Kamera Uji')
  await expect(page.getByText('Sinkronisasi perkiraan')).toBeVisible({ timeout: 20_000 })
  await page.waitForFunction(boxShown, null, { timeout: 10_000 })

  const video = page.locator('video')
  const time = () => video.evaluate((v: HTMLVideoElement) => v.currentTime)
  const start = await time()
  await expect.poll(time).toBeGreaterThan(start + 1)

  await page.getByRole('slider').fill('700')
  await page.reload()
  await expect(page.getByRole('slider')).toHaveValue('700', { timeout: 20_000 })
})
