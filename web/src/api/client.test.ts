import { afterEach, expect, test, vi } from 'vitest'
import { api, ApiError, setSessionExpiredHandler } from './client'

const respond = (status: number, body?: unknown) =>
  vi.stubGlobal('fetch', vi.fn(async () => new Response(body === undefined ? null : JSON.stringify(body), { status })))

afterEach(() => {
  vi.unstubAllGlobals()
  setSessionExpiredHandler(null)
})

test('mengirim JSON dan mengembalikan isinya', async () => {
  respond(200, { id: 1 })
  expect(await api('POST', '/stores', { name: 'A' })).toEqual({ id: 1 })
  expect(fetch).toHaveBeenCalledWith('/api/stores', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: '{"name":"A"}',
  })
})

test('jawaban kosong', async () => {
  respond(204)
  expect(await api('POST', '/logout')).toBeUndefined()
})

test('pesan server diteruskan', async () => {
  respond(409, { detail: 'Username sudah dipakai' })
  const error = await api('POST', '/x').catch((e) => e)
  expect(error).toBeInstanceOf(ApiError)
  expect([error.status, error.message]).toEqual([409, 'Username sudah dipakai'])
})

test('jawaban error yang bukan JSON', async () => {
  vi.stubGlobal('fetch', async () => new Response('<html>', { status: 502 }))
  await expect(api('GET', '/x')).rejects.toThrow('Terjadi kesalahan di server')
})

test('jaringan putus', async () => {
  vi.stubGlobal('fetch', async () => {
    throw new TypeError('Failed to fetch')
  })
  await expect(api('GET', '/x')).rejects.toThrow('Tidak bisa terhubung ke server')
})

test('401 memberi tahu bahwa sesi habis', async () => {
  const expired = vi.fn()
  setSessionExpiredHandler(expired)
  respond(401, { detail: 'Silakan masuk dulu' })
  await expect(api('GET', '/x')).rejects.toThrow('Silakan masuk dulu')
  expect(expired).toHaveBeenCalledOnce()
})
