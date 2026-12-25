import { expect, test, type Page } from '@playwright/test'
import '../src/live/overlay'
import { loginAs, loginNew, openCamera } from './accounts'
import { hideRtpTimestamp } from './helpers'

const row = (page: Page, name: string) => page.getByRole('navigation', { name: 'Kamera' }).getByRole('link', { name })
const player = (page: Page, name: string) => page.getByRole('figure', { name })

test('jumlah orang tampil di atas video', async ({ page }) => {
  await openCamera(page, 'Area Makan')
  await expect(player(page, 'Area Makan').getByText(/^(\d+ orang|Tidak ada orang) terlihat \(contoh\)$/)).toBeVisible({ timeout: 15_000 })
})

test('video gagal tidak disebut tersambung', async ({ page }) => {
  await page.route('http://localhost:8889/**', (route) => route.abort())
  await openCamera(page, 'Area Makan')
  await expect(page.getByText('Kamera menyala, tetapi video tidak sampai ke perangkat ini')).toBeVisible()
  await expect(row(page, 'Area Makan')).toContainText('Video gagal dibuka')
  await expect(row(page, 'Area Makan')).not.toContainText('Tersambung')
  await expect(row(page, 'Kamera Uji')).toContainText('Tersambung')
  await expect(player(page, 'Area Makan').getByText('orang')).toBeHidden()

  await page.unroute('http://localhost:8889/**')
  await expect(row(page, 'Area Makan')).toContainText('Tersambung', { timeout: 20_000 })
})

test('status lama tidak ditampilkan sebagai status sekarang', async ({ page }) => {
  await openCamera(page, 'Area Makan')
  await expect(row(page, 'Kamera Uji')).toContainText('Tersambung')
  await page.route('**/api/stores/*/cameras', (route) => route.fulfill({ status: 502, body: '' }))
  await expect(page.getByText(/^Status kamera tidak bisa diperbarui sejak \d\d\.\d\d$/)).toBeVisible({ timeout: 15_000 })
  await expect(row(page, 'Kamera Uji')).toContainText('Belum diketahui')

  await page.unroute('**/api/stores/*/cameras')
  await expect(row(page, 'Kamera Uji')).toContainText('Tersambung', { timeout: 15_000 })
  await expect(page.getByText('Status kamera tidak bisa diperbarui')).toBeHidden()
})

test('analitik berhenti tidak terlihat seperti ruangan kosong', async ({ page }) => {
  await page.route('**/api/status', (route) => route.fulfill({ json: { analytics: 'stopped' } }))
  await page.routeWebSocket('**/ws/boxes/*', () => {})
  await openCamera(page, 'Area Makan')
  await expect(page.getByText('Deteksi orang berhenti. Video tetap berjalan, tetapi orang tidak dihitung.')).toBeVisible()
  await expect(player(page, 'Area Makan').getByText('Jumlah orang tidak diketahui')).toBeVisible({ timeout: 15_000 })
})

for (const exact of [true, false]) {
  test(`kotak berhenti datang di mode ${exact ? 'exact' : 'fixed'}: angka dan kotak lama hilang`, async ({ page }) => {
    let muted = false
    if (!exact) await page.addInitScript(hideRtpTimestamp)
    await page.routeWebSocket('**/ws/boxes/*', (ws) => {
      const server = ws.connectToServer()
      server.onMessage((message) => muted || ws.send(message))
    })
    await openCamera(page, 'Area Makan')
    await expect(player(page, 'Area Makan')).toContainText('terlihat', { timeout: 25_000 })
    muted = true
    await expect(player(page, 'Area Makan')).toContainText('Jumlah orang tidak diketahui')
    expect(await page.evaluate(() => window.__ivsDebug?.box)).toBeNull()
  })
}

test('ganti toko langsung membuka kamera toko itu', async ({ page }) => {
  await loginAs(page, 'super')
  await page.goto('/live')
  await page.getByLabel('Toko').selectOption({ label: 'Toko A' })
  await page.getByRole('link', { name: 'Kamera Uji' }).click()
  await expect(player(page, 'Kamera Uji')).toBeVisible()
  await page.getByLabel('Toko').selectOption({ label: 'Toko B' })
  await expect(player(page, 'Kasir')).toBeVisible()
  await expect(page).toHaveURL(/\/live$/)
})

test('tautan ke kamera yang tidak ada memberi jalan keluar', async ({ page }) => {
  await loginNew(page, 'employee')
  await page.goto('/live/999999')
  await expect(page.getByText('Kamera ini tidak ada di Toko A.')).toBeVisible()
  await page.getByRole('link', { name: 'Buka Area Makan' }).click()
  await expect(player(page, 'Area Makan')).toBeVisible()
})

test('grid menampilkan semua kamera, dan susunannya diingat', async ({ page }) => {
  await loginNew(page, 'employee')
  // Bilah alert juga memuat jam.
  await page.route('**/alerts?open=true', (route) => route.fulfill({ json: [] }))
  await page.goto('/live')
  await expect(page.locator('.live-stage video')).toHaveCount(2)
  await expect
    .poll(() => page.locator('video').evaluateAll((all) => all.map((v) => (v as HTMLVideoElement).videoWidth)), { timeout: 15_000 })
    .toEqual([1280, 1280])
  await expect(page.getByRole('heading', { name: 'Semua kamera terpantau' })).toBeVisible()
  await expect(page.getByText(/\d\d\.\d\d/)).toBeVisible()
  await expect(page.getByText('FPS')).toHaveCount(0)

  await page.getByLabel('Susunan').selectOption({ label: '1×1' })
  await expect(page.locator('video')).toHaveCount(1)
  await page.getByRole('button', { name: 'Berikutnya' }).click()
  await expect(player(page, 'Kamera Uji')).toBeVisible()
  await page.reload()
  await expect(page.locator('video')).toHaveCount(1)
})

test('kamera mati disebut di judul', async ({ page }) => {
  await page.route('**/api/stores/*/cameras', async (route) => {
    const response = await route.fetch()
    const cameras = await response.json()
    await route.fulfill({ json: cameras.map((c: { name: string }) => (c.name === 'Kamera Uji' ? { ...c, status: 'offline' } : c)) })
  })
  await loginNew(page, 'employee')
  await page.goto('/live')
  await expect(page.getByRole('heading', { name: 'Kamera Uji tidak terpantau' })).toBeInViewport()
  await expect(page).toHaveTitle('(1 bermasalah) Toko A')
  await expect(player(page, 'Kamera Uji')).toContainText('Terputus')
  await page.getByRole('link', { name: 'Kamera Uji: Terputus' }).click()
  await expect(page).toHaveTitle('(1 bermasalah) Kamera Uji · Toko A')
})

test('semua video gagal: judul tidak bilang semuanya baik', async ({ page }) => {
  await page.route('http://localhost:8889/**', (route) => route.abort())
  await loginNew(page, 'employee')
  await page.goto('/live')
  await expect(page.getByRole('heading', { name: '2 video gagal dibuka di perangkat ini' })).toBeVisible()
})

test('video yang belum muncul tidak tampak seperti ruangan kosong', async ({ page }) => {
  // Tersambung, tetapi tidak ada gambar yang datang.
  await page.addInitScript(() => {
    Object.defineProperty(HTMLMediaElement.prototype, 'srcObject', { set() {}, get: () => null })
  })
  await openCamera(page, 'Area Makan')
  await page.waitForTimeout(4000)
  await expect(player(page, 'Area Makan')).toContainText('Menghubungkan ke kamera…')
})

test('daftar kamera menyebut jumlah orang di kamera lain', async ({ page }) => {
  await openCamera(page, 'Area Makan')
  await expect(row(page, 'Kamera Uji')).toContainText(/\d+ orang/)
})

test('resolusi dan FPS hanya untuk admin', async ({ page }) => {
  await openCamera(page, 'Area Makan')
  await expect(player(page, 'Area Makan')).toContainText('terlihat', { timeout: 15_000 })
  await expect(page.getByText('FPS')).toHaveCount(0)
  await loginNew(page, 'admin')
  await page.reload()
  await expect(page.getByText(/^1280×720 · \d+ FPS$/)).toBeVisible({ timeout: 15_000 })
})
