import { readFileSync } from 'node:fs'
import { expect, type Page } from '@playwright/test'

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

export const unique = (prefix: string) => `${prefix}-${Date.now().toString(36)}${Math.floor(Math.random() * 1000)}`

export async function createEmployee(page: Page, storeId: number, password = 'sandi-pegawai') {
  const username = unique('pegawai')
  const response = await page.request.post(`/api/stores/${storeId}/users`, {
    data: { name: username, username, password, role: 'employee' },
  })
  expect(response.status()).toBe(201)
  return { id: (await response.json()).id as number, username, password }
}

/** Masuk lalu membuka satu kamera lewat menu, seperti pengguna. */
export async function openCamera(page: Page, name: string, username: Account = 'pegawai-a') {
  await loginAs(page, username)
  await page.goto('/live')
  await page.getByRole('link', { name }).click()
}
