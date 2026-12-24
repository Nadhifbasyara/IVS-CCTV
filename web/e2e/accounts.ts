import { readFileSync } from 'node:fs'
import { expect, type Page } from '@playwright/test'
import { unique } from './names'

// Akun dari `python -m app.cli seed-sample`.
export type Account = 'super' | 'admin-a' | 'pegawai-a' | 'admin-b'

const env = readFileSync(new URL('../../.env', import.meta.url), 'utf8')
export const fromEnv = (name: string) => env.match(new RegExp(`^${name}=(.+)$`, 'm'))![1].trim()
export const PASSWORD = fromEnv('SEED_PASSWORD')

/** Masuk lewat API, lebih cepat daripada mengisi formulir. */
export async function loginAs(page: Page, username: Account | (string & {}), password = PASSWORD) {
  const response = await page.request.post('/api/login', { data: { username, password } })
  expect(response.status(), `login ${username}`).toBe(200)
  return response.json()
}

export async function createEmployee(page: Page, storeId: number, password = 'sandi-pegawai') {
  const username = unique('pegawai')
  const response = await page.request.post(`/api/stores/${storeId}/users`, {
    data: { name: username, username, password, role: 'employee' },
  })
  expect(response.status()).toBe(201)
  return { id: (await response.json()).id as number, username, password }
}

/** Pegawai baru di Toko A membuka satu kamera lewat menu, seperti pengguna. */
export async function openCamera(page: Page, name: string) {
  await loginAs(page, 'super')
  const stores: { id: number; name: string }[] = await (await page.request.get('/api/stores')).json()
  const employee = await createEmployee(page, stores.find((store) => store.name === 'Toko A')!.id)
  await loginAs(page, employee.username, employee.password)
  await page.goto('/live')
  await page.getByRole('link', { name: `Perbesar ${name}` }).click()
  await expect(page).toHaveURL(/\/live\/\d+$/)
}
