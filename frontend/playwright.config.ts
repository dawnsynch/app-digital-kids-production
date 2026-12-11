import { defineConfig, devices } from '@playwright/test'
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const e2eDirectory = mkdtempSync(join(tmpdir(), 'digital-kids-playwright-'))
const databasePath = join(e2eDirectory, 'e2e.db')
const requestedDatabaseUrl = process.env.PLAYWRIGHT_DATABASE_URL
let databaseUrl = `sqlite:///${databasePath}`
if (requestedDatabaseUrl) {
  const parsed = new URL(requestedDatabaseUrl.replace('postgresql+psycopg://', 'postgresql://'))
  if (parsed.protocol !== 'postgresql:') throw new Error('PLAYWRIGHT_DATABASE_URL must use PostgreSQL')
  if (!['127.0.0.1', 'localhost', 'postgres'].includes(parsed.hostname)) {
    throw new Error('Playwright PostgreSQL is restricted to an approved local host')
  }
  if (!parsed.pathname.slice(1).startsWith('digital_kids_test_')) {
    throw new Error('Playwright PostgreSQL database names must start with digital_kids_test_')
  }
  databaseUrl = requestedDatabaseUrl
}
const python = process.env.PYTHON_EXECUTABLE || 'python'
const apiPort = Number(process.env.PLAYWRIGHT_API_PORT || 8010)
const webPort = Number(process.env.PLAYWRIGHT_WEB_PORT || 5174)

for (const [name, port] of [['PLAYWRIGHT_API_PORT', apiPort], ['PLAYWRIGHT_WEB_PORT', webPort]] as const) {
  if (!Number.isInteger(port) || port < 1024 || port > 65535) {
    throw new Error(`${name} must be an integer between 1024 and 65535`)
  }
}
if (apiPort === webPort) {
  throw new Error('Playwright API and web ports must be different')
}
const activeDatabaseDirectory = resolve(fileURLToPath(new URL('../data/', import.meta.url)))
if (!requestedDatabaseUrl && resolve(databasePath).startsWith(`${activeDatabaseDirectory}/`)) {
  throw new Error('Playwright must not use the active application database')
}

export default defineConfig({
  testDir: './tests',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: 'list',
  use: {
    baseURL: `http://127.0.0.1:${webPort}`,
    trace: 'on-first-retry',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
    {
      name: 'mobile-chrome',
      use: { ...devices['Pixel 5'] },
    },
  ],
  webServer: [
    {
      command: `cd .. && ${python} scripts/seed_test_admin.py && ${python} -m uvicorn backend.app.main:app --host 127.0.0.1 --port ${apiPort}`,
      url: `http://127.0.0.1:${apiPort}/health`,
      reuseExistingServer: false,
      timeout: 120000,
      env: {
        APP_ENV: 'test',
        DATABASE_URL: databaseUrl,
        JWT_SECRET_KEY: 'playwright-only-secret-not-for-production',
        MOCK_AI_MODE: 'true',
        LIVE_AI_PROCESSING_ENABLED: 'false',
        GUARDIAN_CONSENT_ENFORCEMENT: 'false',
        SECURITY_EMAIL_DELIVERY_MODE: 'fake',
        AUTH_RATE_LIMIT_MAX_ATTEMPTS: '1000',
        ADMIN_ACCESS_ENABLED: 'true',
      },
    },
    {
      command: `npm run dev -- --host 127.0.0.1 --port ${webPort} --strictPort`,
      url: `http://127.0.0.1:${webPort}/parent/sign-in`,
      reuseExistingServer: false,
      timeout: 120000,
      env: { VITE_API_PROXY_TARGET: `http://127.0.0.1:${apiPort}` },
    },
  ],
})
