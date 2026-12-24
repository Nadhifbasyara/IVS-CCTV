import { defineConfig } from '@playwright/test'

// Jalankan `docker compose up -d` lebih dulu.
export default defineConfig({
  testDir: 'e2e',
  workers: 1,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: 'list',
  use: { baseURL: 'http://localhost:5173', channel: 'chrome' },
})
