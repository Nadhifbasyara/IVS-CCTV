import { expect, test, type Page } from '@playwright/test'
import { loginAs } from './accounts'

type Status = { available: boolean; linked: boolean; enabled: boolean }

/** Backend palsu untuk Telegram. Isinya bisa diubah di tengah tes. */
async function fakeTelegram(page: Page, status: Status) {
  await page.route('**/api/me/telegram', (route) => {
    const method = route.request().method()
    if (method === 'PATCH') Object.assign(status, route.request().postDataJSON())
    if (method === 'DELETE') {
      status.linked = false
      return route.fulfill({ status: 204, body: '' })
    }
    return route.fulfill({ json: status })
  })
  await page.context().route('https://t.me/**', (route) => route.fulfill({ body: 'Telegram' }))
  await page.route('**/api/me/telegram/link', (route) => route.fulfill({ json: { url: 'https://t.me/ivs_uji_bot?start=abc' } }))
  await loginAs(page, 'super')
  await page.goto('/akun')
  return page.getByRole('region', { name: 'Telegram' })
}

test('belum disiapkan di server', async ({ page }) => {
  const panel = await fakeTelegram(page, { available: false, linked: false, enabled: false })
  await expect(panel).toContainText('Telegram belum disiapkan di server')
  await expect(panel.getByRole('button')).toHaveCount(0)
})

test('menghubungkan akun, lalu mengatur notifikasi dan memutuskan', async ({ page }) => {
  const status = { available: true, linked: false, enabled: false }
  const panel = await fakeTelegram(page, status)
  const popup = page.waitForEvent('popup')
  await panel.getByRole('button', { name: 'Hubungkan Telegram' }).click()
  await (await popup).waitForURL('https://t.me/ivs_uji_bot?start=abc')
  await expect(panel).toContainText('Menunggu')
  status.linked = true
  const toggle = panel.getByLabel('Kirim alert ke Telegram')
  await expect(toggle).not.toBeChecked()
  await toggle.click()
  await expect(toggle).toBeChecked()
  expect(status.enabled).toBe(true)
  await panel.getByRole('button', { name: 'Putuskan' }).click()
  await expect(panel.getByRole('button', { name: 'Hubungkan Telegram' })).toBeVisible()
})

test('terputus karena bot diblokir', async ({ page }) => {
  const status = { available: true, linked: true, enabled: true }
  const panel = await fakeTelegram(page, status)
  await expect(panel.getByRole('button', { name: 'Putuskan' })).toBeVisible()
  status.linked = false
  await page.reload()
  await expect(panel).toContainText('Belum terhubung')
  await expect(panel).toContainText('Memblokir bot juga memutus sambungan')
  await expect(panel.getByRole('button', { name: 'Hubungkan Telegram' })).toBeVisible()
})
