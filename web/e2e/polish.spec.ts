import { expect, test } from '@playwright/test'
import { loginNew } from './accounts'

test('halaman Kamera tidak menampilkan status lama sebagai status sekarang', async ({ page }) => {
  await loginNew(page, 'admin')
  await page.goto('/pengaturan/kamera')
  const row = page.getByRole('listitem').filter({ hasText: 'Area Makan' })
  await expect(row).toContainText('Tersambung')
  await page.route('**/api/stores/*/cameras', (route) => route.fulfill({ status: 502, body: '' }))
  await expect(row).toContainText('Belum diketahui', { timeout: 15_000 })
  await expect(page.getByText(/^Status kamera tidak bisa diperbarui sejak \d\d\.\d\d$/)).toBeVisible()
})

test('kolom kosong dijelaskan dalam bahasa Indonesia', async ({ page }) => {
  await page.goto('/login')
  const message = () => page.getByLabel('Username').evaluate((input: HTMLInputElement) => input.validationMessage)
  await page.getByRole('button', { name: 'Masuk' }).click()
  expect(await message()).toBe('Username belum diisi')
  await page.getByLabel('Username').fill('a')
  expect(await message()).toBe('')
})

test('judul tab menyebut halamannya, dan pengguna keyboard bisa melewati menu', async ({ page }) => {
  await loginNew(page, 'admin')
  // Alert yang terbuka punya tautan sendiri sebelum isi halaman.
  await page.route('**/alerts?open=true', (route) => route.fulfill({ json: [] }))
  await page.goto('/pengaturan/pengguna')
  await expect(page).toHaveTitle('Pengguna · Toko A')
  await expect(page.getByRole('button', { name: 'Tambah pengguna' })).toBeVisible()
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Langsung ke isi' })).toBeFocused()
  await page.keyboard.press('Enter')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'Tambah pengguna' })).toBeFocused()
})

test('toko tanpa kamera: admin diarahkan, pegawai diberi tahu', async ({ page }) => {
  await page.route('**/api/stores/*/cameras', (route) => route.fulfill({ json: [] }))
  await loginNew(page, 'employee')
  await page.goto('/live')
  await expect(page.getByText('Hubungi admin toko untuk menambahkannya.')).toBeVisible()
  await loginNew(page, 'admin')
  await page.reload()
  await page.getByRole('link', { name: 'Atur kamera' }).click()
  await expect(page).toHaveURL(/pengaturan\/kamera$/)
})

test.describe('di HP', () => {
  test.use({ viewport: { width: 390, height: 844 } })

  test('menu tertutup saat mengetuk di luar atau menekan Escape', async ({ page }) => {
    await loginNew(page, 'admin')
    await page.goto('/live')
    const menu = page.getByRole('button', { name: 'Menu' })
    await menu.click()
    await page.mouse.click(200, 800)
    await expect(page.getByRole('link', { name: 'Akun' })).toBeHidden()
    await expect(page).toHaveURL(/\/live$/)

    await menu.click()
    await page.getByRole('link', { name: 'Akun' }).focus()
    await page.keyboard.press('Escape')
    await expect(menu).toBeFocused()
  })
})
