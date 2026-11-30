import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './src/test',
  use: { baseURL: process.env.VISITECHO_TEST_URL || 'http://127.0.0.1:8000' },
  workers: 1,
})
