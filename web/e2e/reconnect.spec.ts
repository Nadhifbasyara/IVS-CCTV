import { execFileSync } from 'node:child_process'
import '../src/live/overlay'
import { expect, test } from '@playwright/test'

test('kotak kembali pas setelah kamera putus dan tersambung lagi', async ({ page }) => {
  await page.goto('/?camera=marker')
  const boxShown = () => (window as any).__ivsDebug?.box != null
  await page.waitForFunction(boxShown, null, { timeout: 15_000 })

  const compose = (...args: string[]) => execFileSync('docker', ['compose', ...args], { cwd: '..', stdio: 'pipe' })
  compose('stop', '-t', '1', 'publisher-marker')
  try {
    await expect(page.getByText('Video tidak bisa dibuka')).toBeVisible({ timeout: 20_000 })
    const pixels = await page.locator('canvas').evaluate((canvas: HTMLCanvasElement) =>
      canvas.getContext('2d')!.getImageData(0, 0, canvas.width, canvas.height).data.some((value) => value > 0),
    )
    expect(pixels, 'kotak lama tidak boleh tertinggal').toBe(false)
  } finally {
    compose('start', 'publisher-marker')
  }

  await expect(page.getByText('Video tidak bisa dibuka')).toBeHidden({ timeout: 20_000 })
  await page.evaluate(() => (window.__ivsDebug = undefined))
  await page.waitForFunction(boxShown, null, { timeout: 15_000 })
  expect(await page.evaluate(() => window.__ivsDebug?.mode)).toBe('exact')
})
