import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  // Perubahan file dari Windows tidak terdeteksi di dalam container tanpa polling.
  server: { strictPort: true, watch: { usePolling: !!process.env.VITE_USE_POLLING } },
  test: { include: ['src/**/*.test.ts'] },
})
