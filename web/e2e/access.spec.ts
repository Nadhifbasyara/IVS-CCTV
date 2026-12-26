import { expect, test, type Page } from '@playwright/test'
import { createEmployee, loginAs, loginNew } from './accounts'

const ZONE = { name: 'X', kind: 'table', points: [[0.1, 0.1], [0.4, 0.1], [0.4, 0.4]] }

type Item = { id: number; name: string; username?: string; role?: string }
const list = async (page: Page, path: string): Promise<Item[]> => (await page.request.get(path)).json()

/** Hasil membuka WebSocket kotak: diterima, atau ditolak server. */
const openBoxes = (page: Page, cameraId: number) =>
  page.evaluate(
    (id) =>
      new Promise<string>((resolve) => {
        const ws = new WebSocket(`/ws/boxes/${id}`)
        ws.onopen = () => resolve('diterima')
        ws.onerror = () => resolve('ditolak')
      }),
    cameraId,
  )

test('admin toko lain tidak bisa menyentuh Toko A', async ({ page }) => {
  const { store } = await loginNew(page, 'admin')
  const [camera] = await list(page, `/api/stores/${store.id}/cameras`)
  const [zone] = await list(page, `/api/stores/${store.id}/zones`)
  const employee = (await list(page, `/api/stores/${store.id}/users`)).find((user) => user.role === 'employee')!
  await page.goto('/akun')
  expect(await openBoxes(page, camera.id)).toBe('diterima')

  await loginNew(page, 'admin', 'Toko B')
  const attempts: [string, string, object?][] = [
    ['GET', `/api/stores/${store.id}/cameras`],
    ['POST', `/api/stores/${store.id}/cameras`, { name: 'X', rtsp_url: 'rtsp://10.0.0.1/1' }],
    ['PATCH', `/api/cameras/${camera.id}`, { name: 'X' }],
    ['DELETE', `/api/cameras/${camera.id}`],
    ['POST', `/api/cameras/${camera.id}/live`],
    ['GET', `/api/stores/${store.id}/zones`],
    ['POST', `/api/cameras/${camera.id}/zones`, ZONE],
    ['PATCH', `/api/zones/${zone.id}`, { name: 'X' }],
    ['DELETE', `/api/zones/${zone.id}`],
    ['GET', `/api/stores/${store.id}/users`],
    ['POST', `/api/stores/${store.id}/users`, { name: 'X', username: 'xxxx', password: 'sandi-xxxx', role: 'employee' }],
    ['PATCH', `/api/users/${employee.id}`, { active: false }],
    ['POST', `/api/users/${employee.id}/password`, { new: 'sandi-xxxx' }],
    ['GET', `/api/stores/${store.id}/work-areas`],
    ['GET', `/api/stores/${store.id}/work-areas/history?day=2026-12-24`],
    ['GET', `/api/stores/${store.id}/alerts`],
    ['GET', `/api/stores/${store.id}/alerts?open=true`],
    ['GET', `/api/stores/${store.id}/alerts/unread`],
    ['POST', `/api/stores/${store.id}/alerts/read`, { up_to: 1 }],
    ['GET', `/api/stores/${store.id}/summary`],
    ['GET', `/api/stores/${store.id}/customers?day=2026-12-24`],
    ['GET', `/api/cameras/${camera.id}/heatmap?day=2026-12-24`],
  ]
  for (const [method, url, data] of attempts) {
    expect((await page.request.fetch(url, { method, data })).status(), `${method} ${url}`).toBe(404)
  }
  expect(await openBoxes(page, camera.id)).toBe('ditolak')
})

test('pegawai hanya bisa melihat', async ({ page }) => {
  const { store, id } = await loginNew(page, 'employee')
  const [camera] = await list(page, `/api/stores/${store.id}/cameras`)
  const [zone] = await list(page, `/api/stores/${store.id}/zones`)
  expect((await page.request.post(`/api/cameras/${camera.id}/live`)).status()).toBe(200)
  const attempts: [string, string, object?][] = [
    ['POST', '/api/stores', { name: 'X' }],
    ['PATCH', `/api/stores/${store.id}`, { name: 'X' }],
    ['POST', `/api/stores/${store.id}/cameras`, { name: 'X', rtsp_url: 'rtsp://10.0.0.1/1' }],
    ['PATCH', `/api/cameras/${camera.id}`, { name: 'X' }],
    ['DELETE', `/api/cameras/${camera.id}`],
    ['GET', `/api/stores/${store.id}/users`],
    ['POST', `/api/stores/${store.id}/users`, { name: 'X', username: 'xxxx', password: 'sandi-xxxx', role: 'employee' }],
    ['POST', `/api/cameras/${camera.id}/zones`, ZONE],
    ['PATCH', `/api/zones/${zone.id}`, { name: 'X' }],
    ['DELETE', `/api/zones/${zone.id}`],
    ['PATCH', `/api/users/${id}`, { name: 'X' }],
    ['POST', `/api/users/${id}/password`, { new: 'sandi-xxxx' }],
    ['GET', `/api/stores/${store.id}/work-areas/history?day=2026-12-24`],
    ['POST', `/api/stores/${store.id}/alerts/read`, { up_to: 1 }],
    ['GET', `/api/stores/${store.id}/customers?day=2026-12-24`],
    ['GET', `/api/cameras/${camera.id}/heatmap?day=2026-12-24`],
  ]
  for (const [method, url, data] of attempts) {
    expect((await page.request.fetch(url, { method, data })).status(), `${method} ${url}`).toBe(403)
  }
})

test('alamat internal tidak bisa dibuka dari browser', async ({ page }) => {
  // Server web membalas halaman biasa, bukan jawaban backend.
  const response = await page.request.get('/internal/cameras')
  expect(response.headers()['content-type']).toContain('text/html')

  const { store } = await loginNew(page, 'admin')
  const [camera] = await list(page, `/api/stores/${store.id}/cameras`)
  const stolen = await page.request.post(`http://localhost:8889/cam-${camera.id}/whep`, {
    headers: { 'Content-Type': 'application/sdp' },
    data: 'v=0',
  })
  expect(stolen.status()).toBe(401)
})

test('pegawai yang dinonaktifkan terputus dari video dan kotak dalam 5 detik', async ({ page, browser }) => {
  const admin = await (await browser.newContext()).newPage()
  const { store } = await loginNew(admin, 'admin')
  const employee = await createEmployee(admin, store.id)
  await loginAs(page, employee.username, employee.password)
  const camera = (await list(page, `/api/stores/${store.id}/cameras`)).find(({ name }) => name === 'Kamera Uji')!
  await page.goto('/akun')

  // Sambungan dibuat langsung, supaya yang diuji adalah pemutusan oleh server, bukan oleh halaman.
  await page.evaluate(async (id) => {
    const state = { bytesAt: 0, bytes: 0, boxesOpen: true, boxesAt: 0 }
    Object.assign(window, { watching: state })
    const { whep_url, token } = await (await fetch(`/api/cameras/${id}/live`, { method: 'POST' })).json()
    const pc = new RTCPeerConnection()
    pc.addTransceiver('video', { direction: 'recvonly' })
    await pc.setLocalDescription()
    await new Promise((resolve) => setTimeout(resolve, 500))
    const answer = await fetch(whep_url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/sdp', Authorization: `Bearer ${token}` },
      body: pc.localDescription!.sdp,
    })
    await pc.setRemoteDescription({ type: 'answer', sdp: await answer.text() })
    const ws = new WebSocket(`/ws/boxes/${id}`)
    ws.onmessage = () => (state.boxesAt = Date.now())
    ws.onclose = () => (state.boxesOpen = false)
    setInterval(async () => {
      for (const report of (await pc.getStats()).values()) {
        if (report.type === 'inbound-rtp' && report.bytesReceived > state.bytes) {
          state.bytes = report.bytesReceived
          state.bytesAt = Date.now()
        }
      }
    }, 100)
  }, camera.id)
  const watching = () => page.evaluate(() => (window as any).watching)
  await expect.poll(async () => (await watching()).bytes, { timeout: 15_000 }).toBeGreaterThan(5_000)
  await expect.poll(async () => (await watching()).boxesAt).toBeGreaterThan(0)

  const cutAt = Date.now()
  await admin.request.patch(`/api/users/${employee.id}`, { data: { active: false } })
  await page.waitForTimeout(7000)
  const after = await watching()
  console.log(`HASIL video berhenti ${after.bytesAt - cutAt} ms, kotak berhenti ${after.boxesAt - cutAt} ms`)
  expect(after.boxesOpen).toBe(false)
  expect(after.bytesAt - cutAt).toBeLessThan(5000)
  expect(after.boxesAt - cutAt).toBeLessThan(5000)
  await admin.context().close()
})
