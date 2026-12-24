import { expect, test, type Page } from '@playwright/test'
import { fromEnv, loginAs, loginNew } from './accounts'
import { unique } from './names'

type Point = [number, number]
const TABLE: Point[] = [[0.3, 0.4], [0.6, 0.4], [0.6, 0.7], [0.3, 0.7]]

/** Admin baru dengan kamera baru di Toko A. Keduanya, beserta zonanya, dihapus teardown. */
async function newCamera(page: Page) {
  const { store } = await loginNew(page, 'admin')
  const name = unique('Kamera')
  const rtsp_url = `rtsp://publisher:${fromEnv('PUBLISH_PASSWORD')}@mediamtx:8554/test/marker`
  const response = await page.request.post(`/api/stores/${store.id}/cameras`, { data: { name, rtsp_url } })
  expect(response.status()).toBe(201)
  const { id } = await response.json()
  const zones = async () => {
    const all = await (await page.request.get(`/api/stores/${store.id}/zones`)).json()
    return all.filter((zone: { camera_id: number }) => zone.camera_id === id)
  }
  return { id: id as number, name, zones }
}

async function openEditor(page: Page, cameraId: number) {
  await page.goto(`/pengaturan/kamera/${cameraId}/zona`)
  const retry = page.getByRole('button', { name: 'Coba lagi' })
  // Kamera yang baru didaftarkan perlu beberapa detik sampai videonya ada.
  await expect(async () => {
    if (await retry.isVisible()) await retry.click()
    await expect(page.locator('.zone-stage svg')).toBeVisible({ timeout: 4000 })
  }).toPass({ timeout: 40_000 })
}

async function clickPoints(page: Page, points: Point[]) {
  const box = (await page.locator('.zone-stage').boundingBox())!
  for (const [x, y] of points) await page.mouse.click(box.x + x * box.width, box.y + y * box.height)
}

function expectNear(actual: Point[], expected: Point[]) {
  expect(actual).toHaveLength(expected.length)
  actual.forEach(([x, y], i) => {
    expect(Math.abs(x - expected[i][0])).toBeLessThanOrEqual(0.01)
    expect(Math.abs(y - expected[i][1])).toBeLessThanOrEqual(0.01)
  })
}

test('latar menggambar adalah gambar kamera, juga setelah diambil ulang', async ({ page }) => {
  const camera = await newCamera(page)
  await openEditor(page, camera.id)
  // Latar video uji berwarna abu-abu dengan kotak merah di tengah.
  const corner = () =>
    page.locator('.zone-stage canvas').evaluate((canvas: HTMLCanvasElement) => {
      const [red, green, blue] = canvas.getContext('2d')!.getImageData(20, 20, 1, 1).data
      return Math.min(red, green, blue)
    })
  expect(await corner()).toBeGreaterThan(90)
  const retake = page.getByRole('button', { name: 'Ambil ulang gambar' })
  await retake.click()
  await expect(retake).toBeDisabled()
  await expect(retake).toBeEnabled({ timeout: 15_000 })
  await expect(page.getByText('Gambar kamera tidak bisa diambil')).toBeHidden()
  expect(await corner()).toBeGreaterThan(90)
})

test('admin menggambar meja, dan zonanya muncul di Live', async ({ page }) => {
  const camera = await newCamera(page)
  await page.goto('/pengaturan/kamera')
  await page.getByRole('link', { name: `Zona ${camera.name}` }).click()
  await expect(page.getByRole('heading', { name: `Zona ${camera.name}` })).toBeVisible()
  await openEditor(page, camera.id)

  await page.getByRole('button', { name: 'Meja', exact: true }).click()
  await clickPoints(page, [...TABLE, TABLE[0]])
  const name = unique('Zona')
  await page.getByLabel('Nama').fill(name)
  await page.getByRole('button', { name: 'Simpan' }).click()
  await expect(page.getByRole('listitem').filter({ hasText: name })).toContainText('Meja')
  const [saved] = await camera.zones()
  expectNear(saved.points, TABLE)

  await page.goto(`/live/${camera.id}`)
  await expect(page.locator(`[data-zone="${name}"]`)).toBeVisible({ timeout: 20_000 })
})

test('arah pintu bisa dibalik', async ({ page }) => {
  const camera = await newCamera(page)
  await openEditor(page, camera.id)
  const door: Point[] = [[0.2, 0.5], [0.8, 0.5]]
  await page.getByRole('button', { name: 'Pintu', exact: true }).click()
  await clickPoints(page, door)
  await page.getByRole('button', { name: 'Balik arah' }).click()
  await page.getByLabel('Nama').fill(unique('Zona'))
  await page.getByRole('button', { name: 'Simpan' }).click()
  await expect.poll(async () => (await camera.zones()).length).toBe(1)
  expectNear((await camera.zones())[0].points, door.toReversed())
})

test('bentuk yang ditolak tidak hilang dan bisa dirapikan dengan keyboard atau digeser', async ({ page }) => {
  const camera = await newCamera(page)
  await openEditor(page, camera.id)
  await page.getByRole('button', { name: 'Antrean', exact: true }).click()
  // Angka delapan: titik kedua dan ketiga tertukar.
  await clickPoints(page, [TABLE[0], TABLE[2], TABLE[1], TABLE[3]])
  await page.getByRole('button', { name: 'Selesai' }).click()
  await page.getByLabel('Nama').fill(unique('Zona'))
  await page.getByRole('button', { name: 'Simpan' }).click()
  await expect(page.getByRole('alert')).toHaveText('Garis area tidak boleh saling memotong')
  await expect(page.getByLabel(/^Titik \d dari 4$/)).toHaveCount(4)

  const box = (await page.locator('.zone-stage').boundingBox())!
  const drag = async (from: Point, to: Point) => {
    await page.mouse.move(box.x + from[0] * box.width, box.y + from[1] * box.height)
    await page.mouse.down()
    await page.mouse.move(box.x + to[0] * box.width, box.y + to[1] * box.height, { steps: 5 })
    await page.mouse.up()
  }
  await drag(TABLE[2], [0.6, 0.2])
  await drag(TABLE[1], [0.6, 0.7])
  await page.getByLabel('Titik 1 dari 4').focus()
  await page.keyboard.press('ArrowRight')
  await page.getByRole('button', { name: 'Simpan' }).click()
  await expect.poll(async () => (await camera.zones()).length).toBe(1)
  expectNear((await camera.zones())[0].points, [[0.31, 0.4], [0.6, 0.2], [0.6, 0.7], [0.3, 0.7]])
})

test('tanpa gambar kamera, zona lama masih bisa diganti namanya dan dihapus', async ({ page }) => {
  const camera = await newCamera(page)
  const name = unique('Zona')
  await page.request.post(`/api/cameras/${camera.id}/zones`, { data: { name, kind: 'table', points: TABLE } })
  await page.route('**/api/cameras/*/live', (route) => route.fulfill({ status: 502, body: '' }))
  await page.goto(`/pengaturan/kamera/${camera.id}/zona`)
  await expect(page.getByText('Gambar kamera tidak bisa diambil')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Coba lagi' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Meja', exact: true })).toBeDisabled()

  const row = page.getByRole('listitem').filter({ hasText: name })
  await row.getByRole('button', { name: `Ubah ${name}` }).click()
  await page.getByLabel('Nama').fill(`${name} baru`)
  await page.getByRole('button', { name: 'Simpan' }).click()
  await expect(row).toContainText(`${name} baru`)
  expect((await camera.zones())[0].points).toEqual(TABLE)

  await row.getByRole('button', { name: `Hapus ${name} baru` }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Hapus zona' }).click()
  await expect(row).toBeHidden()
  expect(await camera.zones()).toEqual([])
})

test('superadmin mengganti toko: zona tidak bisa digambar di kamera toko lain', async ({ page }) => {
  const camera = await newCamera(page)
  await loginAs(page, 'super')
  await page.goto('/live')
  await page.getByLabel('Toko', { exact: true }).selectOption({ label: 'Toko A' })
  await page.goto(`/pengaturan/kamera/${camera.id}/zona`)
  await expect(page.getByRole('heading', { name: `Zona ${camera.name}` })).toBeVisible()
  await page.getByLabel('Toko', { exact: true }).selectOption({ label: 'Toko B' })
  await expect(page.getByText('Kamera ini tidak ada di Toko B')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Meja', exact: true })).toBeHidden()
  await page.getByRole('link', { name: 'Lihat daftar kamera' }).click()
  await expect(page).toHaveURL(/pengaturan\/kamera$/)
})

test('pegawai tidak bisa membuka halaman zona', async ({ page }) => {
  await loginNew(page, 'employee')
  await page.goto('/pengaturan/kamera/1/zona')
  await expect(page.getByText('Halaman ini tidak tersedia untuk akun Anda')).toBeVisible()
})

for (const rejected of [false, true]) {
  test(`Escape selama menyimpan tidak membuang gambar (${rejected ? 'ditolak' : 'diterima'})`, async ({ page }) => {
    const camera = await newCamera(page)
    await openEditor(page, camera.id)
    let answer = () => {}
    const held = new Promise<void>((resolve) => (answer = resolve))
    await page.route('**/api/cameras/*/zones', async (route) => {
      await held
      if (rejected) await route.fulfill({ status: 409, json: { detail: 'Nama zona sudah dipakai di toko ini' } })
      else await route.continue()
    })
    await page.getByRole('button', { name: 'Meja', exact: true }).click()
    await clickPoints(page, [...TABLE, TABLE[0]])
    const name = unique('Zona')
    await page.getByLabel('Nama').fill(name)
    await page.getByRole('button', { name: 'Simpan' }).click()
    await page.keyboard.press('Escape')
    await expect(page.getByRole('button', { name: 'Batal' })).toBeDisabled()
    await expect(page.getByLabel('Nama')).toBeDisabled()
    answer()
    if (rejected) {
      await expect(page.getByRole('alert')).toHaveText('Nama zona sudah dipakai di toko ini')
      await expect(page.getByLabel('Nama')).toHaveValue(name)
      await expect(page.getByLabel(/^Titik \d dari 4$/)).toHaveCount(4)
      await page.keyboard.press('Escape')
      await expect(page.getByLabel('Nama')).toBeHidden()
    } else {
      await expect(page.getByRole('listitem').filter({ hasText: name })).toBeVisible()
    }
  })
}

test('daftar zona tetap benar ketika memuat ulang gagal', async ({ page }) => {
  const camera = await newCamera(page)
  let down = true
  await page.route('**/api/stores/*/zones', (route) => (down ? route.fulfill({ status: 502, body: '' }) : route.continue()))
  await openEditor(page, camera.id)
  await expect(page.getByRole('button', { name: 'Meja', exact: true })).toBeDisabled()
  down = false
  await page.getByRole('button', { name: 'Muat ulang zona' }).click()
  await page.getByRole('button', { name: 'Meja', exact: true }).click()
  down = true
  await clickPoints(page, [...TABLE, TABLE[0]])
  const name = unique('Zona')
  await page.getByLabel('Nama').fill(name)
  await page.getByRole('button', { name: 'Simpan' }).click()
  const row = page.getByRole('listitem').filter({ hasText: name })
  await expect(row).toBeVisible()
  await row.getByRole('button', { name: `Hapus ${name}` }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Hapus zona' }).click()
  await expect(row).toBeHidden()
})

test('area yang sudah tertutup bisa dibuka lagi untuk menambah sudut', async ({ page }) => {
  const camera = await newCamera(page)
  await openEditor(page, camera.id)
  await page.getByRole('button', { name: 'Meja', exact: true }).click()
  await clickPoints(page, [...TABLE.slice(0, 3), TABLE[0]])
  await page.getByRole('button', { name: 'Buka lagi' }).click()
  await clickPoints(page, [TABLE[3], TABLE[0]])
  await expect(page.getByLabel(/^Titik \d dari 4$/)).toHaveCount(4)
  await expect(page.getByRole('button', { name: 'Buka lagi' })).toBeVisible()
})
