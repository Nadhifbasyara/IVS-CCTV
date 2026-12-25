import { expect, test, type Page } from '@playwright/test'
import { loginAs, loginNew } from './accounts'
import { compose } from './docker'
import { unique } from './names'

// Sudut kiri atas "Area Makan". Orang buatan tidak pernah berdiri di sana.
const CORNER = [[0.02, 0.05], [0.1, 0.05], [0.1, 0.2], [0.02, 0.2]]

/** Area kerja yang selalu kosong, dengan batas 1 menit. Halaman ini masuk sebagai admin baru. */
async function emptyArea(page: Page) {
  const { store } = await loginNew(page, 'admin')
  const cameras: { id: number; name: string }[] = await (await page.request.get(`/api/stores/${store.id}/cameras`)).json()
  const cameraId = cameras.find(({ name }) => name === 'Area Makan')!.id
  const name = unique('Zona')
  const response = await page.request.post(`/api/cameras/${cameraId}/zones`, {
    data: { name, kind: 'work_area', points: CORNER, alert_after_minutes: 1, empty_after_seconds: 5 },
  })
  expect(response.status()).toBe(201)
  return { id: (await response.json()).id as number, name, cameraId, storeId: store.id }
}

const label = (page: Page, name: string) => page.locator(`[data-zone="${name}"]`)
const bar = (page: Page) => page.getByRole('region', { name: 'Alert terbuka' })

test('area kosong menjadi alert di semua halaman, lalu masuk riwayat setelah zonanya dihapus', async ({ page, browser }) => {
  test.setTimeout(150_000)
  const area = await emptyArea(page)
  await page.goto(`/live/${area.cameraId}`)
  await expect(label(page, area.name)).toContainText(`${area.name}: kosong`, { timeout: 40_000 })
  await expect(bar(page).getByText(`${area.name} kosong 1 menit`)).toBeVisible({ timeout: 80_000 })
  await page.goto('/akun')
  await expect(bar(page).getByText(`${area.name} kosong`)).toBeVisible()
  await expect(bar(page).getByRole('link', { name: 'Lihat kamera' }).first()).toBeVisible()

  const other = await (await browser.newContext()).newPage()
  await loginNew(other, 'employee')
  await other.goto('/alert')
  await expect(other.getByRole('main').getByText(`${area.name} kosong`).first()).toBeVisible()
  await expect(other.getByRole('button', { name: 'Tandai sudah dibaca' })).toHaveCount(0)
  await other.context().close()

  expect((await page.request.delete(`/api/zones/${area.id}`)).status()).toBe(204)
  await page.goto('/alert')
  const row = page.getByRole('region', { name: 'Riwayat' }).getByRole('listitem').filter({ hasText: area.name })
  await expect(row).toContainText('Zona dihapus atau kameranya dinonaktifkan', { timeout: 15_000 })
  await expect(bar(page).getByText(area.name)).toHaveCount(0)
})

test('mesin berhenti berarti tidak diketahui, bukan kosong', async ({ page }) => {
  test.setTimeout(90_000)
  const area = await emptyArea(page)
  await page.goto(`/live/${area.cameraId}`)
  await expect(label(page, area.name)).toContainText('kosong', { timeout: 40_000 })
  compose(['stop', '-t', '1', 'engine'])
  try {
    await expect(label(page, area.name)).toContainText('tidak diketahui', { timeout: 15_000 })
  } finally {
    compose(['start', 'engine'])
  }
})

/** Menjawab daftar alert terbuka dengan data buatan, supaya tidak menunggu satu menit. */
async function fakeOpen(page: Page, count: number) {
  const now = Date.now()
  await page.route('**/api/stores/*/alerts?open=true', (route) =>
    route.fulfill({
      json: Array.from({ length: count }, (_, i) => ({
        id: 900_000 + i, kind: 'area_empty', subject: `Area ${i + 1}`, camera_id: null, sample: true,
        started_at: new Date(now - 6 * 60_000).toISOString(), opened_at: new Date(now - 60_000).toISOString(),
        ended_at: null, end_reason: null, read_at: null, telegram_failed: false,
      })),
    }),
  )
}

test('suara yang diblokir browser menampilkan tombol', async ({ page }) => {
  await page.addInitScript(() => {
    class Blocked {
      state = 'suspended'
      resume() {
        return new Promise(() => {})
      }
    }
    Object.assign(window, { AudioContext: Blocked })
  })
  await loginAs(page, 'super')
  await fakeOpen(page, 1)
  await page.goto('/akun')
  await expect(bar(page).getByText('Area 1 kosong 6 menit')).toBeVisible()
  await expect(bar(page).getByRole('button', { name: 'Nyalakan suara' })).toBeVisible()
})

test('alert baru berbunyi, alert lama tidak', async ({ page }) => {
  await page.addInitScript(() => {
    const start = OscillatorNode.prototype.start
    Object.assign(window, { tones: 0 })
    OscillatorNode.prototype.start = function (...args) {
      ;(window as any).tones++
      return start.apply(this, args)
    }
  })
  const tones = () => page.evaluate(() => (window as any).tones as number)
  await loginAs(page, 'super')
  await fakeOpen(page, 1)
  await page.goto('/akun')
  await expect(bar(page).getByRole('listitem')).toHaveCount(1)
  await page.getByRole('heading', { name: 'Akun' }).click()
  await page.waitForTimeout(1000)
  expect(await tones()).toBe(0)
  await fakeOpen(page, 2)
  await expect(bar(page).getByRole('listitem')).toHaveCount(2)
  await expect.poll(tones).toBe(2)
  await page.waitForTimeout(6000)
  expect(await tones()).toBe(2)
})

test('alert yang tidak bisa diperbarui diberi tahu', async ({ page }) => {
  await loginAs(page, 'super')
  await fakeOpen(page, 1)
  await page.goto('/akun')
  await expect(bar(page)).toBeVisible()
  await page.route('**/alerts?open=true', (route) => route.fulfill({ status: 502, body: '' }))
  await expect(page.getByText(/^Alert tidak bisa diperbarui sejak \d\d\.\d\d/)).toBeVisible({ timeout: 15_000 })
})

test('lebih dari 3 alert diringkas', async ({ page }) => {
  await loginAs(page, 'super')
  await fakeOpen(page, 5)
  await page.goto('/akun')
  await expect(bar(page).getByRole('listitem')).toHaveCount(3)
  await bar(page).getByRole('link', { name: 'dan 2 lainnya' }).click()
  await expect(page).toHaveURL(/\/alert$/)
  await expect(page.getByRole('region', { name: 'Masih berlangsung' }).getByRole('listitem')).toHaveCount(5)
})

test.describe('di HP', () => {
  test.use({ viewport: { width: 390, height: 844 } })

  test('alert tidak menutupi video dan tidak menggeser halaman', async ({ page }) => {
    await loginAs(page, 'super')
    await fakeOpen(page, 5)
    await page.goto('/live')
    const video = page.locator('.live-stage').first()
    await expect(video).toBeVisible()
    await expect(bar(page)).toBeVisible()
    const [alerts, stage] = [(await bar(page).boundingBox())!, (await video.boundingBox())!]
    expect(alerts.y + alerts.height).toBeLessThanOrEqual(stage.y)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  })
})

test('pengaturan area kerja bisa diubah dan diingat', async ({ page }) => {
  const area = await emptyArea(page)
  await page.goto(`/pengaturan/kamera/${area.cameraId}/zona`)
  await page.getByRole('button', { name: `Ubah ${area.name}` }).click()
  await expect(page.getByLabel('Beri tahu setelah kosong (menit)')).toHaveValue('1')
  await page.getByLabel('Beri tahu setelah kosong (menit)').fill('7')
  await page.getByLabel('Waktu tunggu (detik)').fill('20')
  await page.getByLabel('Ikuti jam buka toko').uncheck()
  await page.getByLabel('Jam mulai').fill('08:00')
  await page.getByLabel('Jam selesai').fill('17:00')
  await page.getByRole('button', { name: 'Simpan' }).click()
  await page.getByRole('button', { name: `Ubah ${area.name}` }).click()
  await expect(page.getByLabel('Beri tahu setelah kosong (menit)')).toHaveValue('7')
  await expect(page.getByLabel('Waktu tunggu (detik)')).toHaveValue('20')
  await expect(page.getByLabel('Jam mulai')).toHaveValue('08:00')
  await page.getByLabel('Ikuti jam buka toko').check()
  await page.getByRole('button', { name: 'Simpan' }).click()
  await expect(page.getByRole('button', { name: `Ubah ${area.name}` })).toBeVisible()
  const zones = await (await page.request.get(`/api/stores/${area.storeId}/zones`)).json()
  expect(zones.find(({ id }: { id: number }) => id === area.id)).toMatchObject({
    alert_after_minutes: 7, empty_after_seconds: 20, starts_at: null, ends_at: null,
  })
  await page.getByRole('button', { name: `Hapus ${area.name}` }).click()
  await expect(page.getByRole('dialog')).toContainText('Riwayat statusnya ikut terhapus')
})
