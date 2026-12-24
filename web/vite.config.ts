import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  server: {
    strictPort: true,
    // Perubahan file dari Windows tidak terdeteksi di dalam container tanpa polling.
    watch: { usePolling: !!process.env.VITE_USE_POLLING },
    // Alamat /internal milik backend sengaja tidak diteruskan.
    proxy: {
      '/api': 'http://backend:8000',
      '/ws': { target: 'ws://backend:8000', ws: true },
    },
  },
  test: { include: ['src/**/*.test.ts'] },
})
