import { expect, test } from '@playwright/test'
import { createEmployee, loginAs, loginNew } from './accounts'

test('ganti kata sandi, keluar, lalu masuk dengan sandi baru', async ({ page }) => {
  const admin = await loginNew(page, 'admin')
  const { username, password } = await createEmployee(page, admin.store.id)
  await loginAs(page, username, password)

  await page.goto('/akun')
  await page.getByLabel('Kata sandi sekarang').fill(password)
  await page.getByLabel('Kata sandi baru', { exact: true }).fill('sandi-baru-1')
  await page.getByLabel('Ulangi kata sandi baru').fill('berbeda-sekali')
  await page.getByRole('button', { name: 'Ganti kata sandi' }).click()
  await expect(page.getByRole('alert')).toHaveText('Kata sandi baru tidak sama')
  await page.getByLabel('Ulangi kata sandi baru').fill('sandi-baru-1')
  await page.getByRole('button', { name: 'Ganti kata sandi' }).click()
  await expect(page.getByText('Kata sandi sudah diganti')).toBeVisible()

  await page.getByRole('button', { name: 'Keluar' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByText('Sesi habis')).toBeHidden()
  await loginAs(page, username, 'sandi-baru-1')
})
