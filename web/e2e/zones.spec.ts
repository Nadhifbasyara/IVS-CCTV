import { expect, test, type Page } from '@playwright/test'
import { openCamera } from './accounts'

const zone = (page: Page, name: string) => page.locator(`[data-zone="${name}"]`)

const canvasIsEmpty = (page: Page) =>
  page.locator('.live-stage canvas').evaluate((canvas: HTMLCanvasElement) => {
    const { data } = canvas.getContext('2d')!.getImageData(0, 0, canvas.width, canvas.height)
    return data.every((value) => value === 0)
  })

test('zona tampil beserta namanya, dan bisa dimatikan', async ({ page }) => {
  await openCamera(page, 'Area Makan')
  await expect(zone(page, 'Meja 1')).toBeVisible({ timeout: 20_000 })
  await expect(zone(page, 'Meja 1')).toContainText('Meja 1')
  await page.getByLabel('Zona').uncheck()
  await expect(zone(page, 'Meja 1')).toBeHidden()

  await page.reload()
  await expect(page.locator('.live-count')).toBeVisible({ timeout: 20_000 })
  await expect(page.getByLabel('Zona')).not.toBeChecked()
  await expect(zone(page, 'Meja 1')).toBeHidden()
})

test('kotak dimatikan, orang tetap dihitung', async ({ page }) => {
  await openCamera(page, 'Area Makan')
  await expect.poll(() => canvasIsEmpty(page), { timeout: 20_000 }).toBe(false)
  await page.getByLabel('Kotak').uncheck()
  await expect.poll(() => canvasIsEmpty(page)).toBe(true)
  await page.waitForTimeout(3000)
  await expect(page.locator('.live-count')).toContainText(/[23]/)
  expect(await canvasIsEmpty(page)).toBe(true)
})

test('di kamera 4:3 zona dan kotak menempel pada gambar', async ({ page }) => {
  await openCamera(page, 'Area Makan')
  await expect(zone(page, 'Meja 1')).toBeVisible({ timeout: 20_000 })
  await page.locator('video').evaluate((video: HTMLVideoElement) => {
    const picture = document.createElement('canvas')
    picture.width = 640
    picture.height = 480
    const ctx = picture.getContext('2d')!
    video.srcObject = picture.captureStream()
    // Digambar sebentar, lalu berhenti supaya overlay tidak menggambar ulang.
    let left = 20
    const timer = setInterval(() => {
      ctx.fillStyle = left % 2 ? 'blue' : 'navy'
      ctx.fillRect(0, 0, 640, 480)
      if (--left === 0) clearInterval(timer)
    }, 100)
  })
  const svg = page.locator('.live-stage svg.zones')
  await expect(svg).toHaveAttribute('viewBox', '0 0 640 480')
  await page.waitForTimeout(2500)

  const stage = (await page.locator('.live-stage').boundingBox())!
  const pictureLeft = (stage.width - (stage.height * 4) / 3) / 2
  const zoneLeft = await svg.evaluate((element) => (element as unknown as SVGSVGElement).getScreenCTM()!.e)
  expect(Math.abs(zoneLeft - stage.x - pictureLeft)).toBeLessThanOrEqual(2)

  await page.locator('.live-stage canvas').evaluate((canvas: HTMLCanvasElement) => {
    const ctx = canvas.getContext('2d')!
    ctx.fillStyle = 'red'
    ctx.fillRect(0, 0, canvas.width, canvas.height)
  })
  const shot = (await page.locator('.live-stage').screenshot()).toString('base64')
  const firstRed = await page.evaluate(async (png) => {
    const image = new Image()
    image.src = `data:image/png;base64,${png}`
    await image.decode()
    const canvas = document.createElement('canvas')
    canvas.width = image.width
    canvas.height = image.height
    const ctx = canvas.getContext('2d')!
    ctx.drawImage(image, 0, 0)
    const row = ctx.getImageData(0, Math.round(image.height / 2), image.width, 1).data
    for (let x = 0; x < image.width; x++) if (row[x * 4] > 200 && row[x * 4 + 1] < 60) return x
    return -1
  }, shot)
  expect(Math.abs(firstRed - pictureLeft)).toBeLessThanOrEqual(2)
})

test.describe('di HP', () => {
  test.use({ viewport: { width: 390, height: 844 } })

  test('tombol Kotak dan Zona ada di grid, tanpa geseran ke samping', async ({ page }) => {
    await openCamera(page, 'Area Makan')
    await page.goto('/live')
    await expect(page.getByLabel('Kotak')).toBeVisible()
    await expect(page.getByLabel('Zona')).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  })
})
