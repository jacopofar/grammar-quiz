import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

const backend = 'http://localhost:8000'
const proxiedPaths = [
  '/languages',
  '/draw_cards',
  '/register_answer',
  '/report_issue',
  '/register_user',
  '/login',
  '/take_note',
  '/my_revision_stats',
  '/download',
]

export default defineConfig(({ command }) => ({
  // Production builds use relative asset URLs so the app can be served from
  // any reverse-proxy prefix without knowing that prefix at build time.
  base: command === 'build' ? './' : '/app/',
  plugins: [react()],
  server: {
    port: 3000,
    proxy: Object.fromEntries(proxiedPaths.map(path => [path, backend])),
  },
  build: {
    outDir: 'build',
  },
  css: {
    lightningcss: {
      errorRecovery: true,
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: './src/setupTests.ts',
  },
}))
