import { defineConfig } from '@playwright/test';

// Deliberately exclude production and arbitrary hosts from mutable journeys.
const baseURL = process.env.TRANSMUTER_UI_BASE_URL || 'http://localhost:4300';
if (!['http://localhost:4300', 'https://transmuter-dev.ishirock.tech'].includes(baseURL)) {
  throw new Error('Native acceptance permits only local port 4300 or the fixed development hostname.');
}
const headless = process.env.TRANSMUTER_E2E_HEADLESS === '1';
const chromeBin = process.env.CHROME_BIN;

export default defineConfig({
  testDir: './e2e',
  testMatch: 'local-user-browser.spec.mjs',
  workers: 1,
  timeout: 180_000,
  expect: { timeout: 20_000 },
  outputDir: '../../scratch/local-user-browser/results',
  reporter: [['line'], ['html', { outputFolder: '../../scratch/local-user-browser/report', open: 'never' }]],
  use: {
    ...(chromeBin ? { launchOptions: { executablePath: chromeBin } } : { channel: 'chrome' }),
    headless,
    actionTimeout: 20_000,
    baseURL,
    viewport: { width: 1440, height: 1000 },
    trace: 'on',
    screenshot: 'on',
    video: 'on',
  },
});
