import { defineConfig } from '@playwright/test'

// Jalankan `docker compose up -d` dan perintah seed-sample lebih dulu (lihat README).
export default defineConfig({
  testDir: 'e2e',
  globalTeardown: './e2e/teardown.ts',
  workers: 1,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: 'list',
  use: { baseURL: 'http://localhost:5173', channel: 'chrome' },
})
