import { readFileSync } from 'node:fs'
import { expect, type Page } from '@playwright/test'
import { unique } from './names'

const env = readFileSync(new URL('../../.env', import.meta.url), 'utf8')
export const fromEnv = (name: string) => env.match(new RegExp(`^${name}=(.+)$`, 'm'))![1].trim()
export const PASSWORD = fromEnv('SEED_PASSWORD')

/** Masuk lewat API, lebih cepat daripada mengisi formulir. Tanpa `password` untuk akun contoh `super`. */
export async function loginAs(page: Page, username: string, password = PASSWORD) {
  const response = await page.request.post('/api/login', { data: { username, password } })
  expect(response.status(), `login ${username}`).toBe(200)
  return response.json()
}

export async function createAccount(page: Page, storeId: number, role: 'admin' | 'employee', password = 'sandi-pegawai') {
  const username = unique(role === 'admin' ? 'admin' : 'pegawai')
  const response = await page.request.post(`/api/stores/${storeId}/users`, {
    data: { name: username, username, password, role },
  })
  expect(response.status()).toBe(201)
  return { id: (await response.json()).id as number, username, password }
}

export const createEmployee = (page: Page, storeId: number) => createAccount(page, storeId, 'employee')

/**
 * Membuat akun lewat `super` lalu masuk sebagai akun itu. Akun contoh selain `super`
 * tidak dipakai, supaya tes tetap berjalan ketika akun itu diubah lewat website.
 */
export async function loginNew(page: Page, role: 'admin' | 'employee', storeName = 'Toko A') {
  await loginAs(page, 'super')
  const stores: { id: number; name: string }[] = await (await page.request.get('/api/stores')).json()
  const storeId = stores.find((store) => store.name === storeName)!.id
  const { username, password } = await createAccount(page, storeId, role)
  const me: { id: number; store: { id: number } } = await loginAs(page, username, password)
  return { id: me.id, store: me.store, username, password }
}

/** Pegawai baru di Toko A membuka satu kamera lewat menu, seperti pengguna. */
export async function openCamera(page: Page, name: string) {
  await loginNew(page, 'employee')
  await page.goto('/live')
  await page.getByRole('link', { name: `Perbesar ${name}` }).click()
  await expect(page).toHaveURL(/\/live\/\d+$/)
  // Alamatnya berganti sedikit lebih dulu daripada isinya.
  await expect(page.locator('.live-single')).toBeVisible()
}
