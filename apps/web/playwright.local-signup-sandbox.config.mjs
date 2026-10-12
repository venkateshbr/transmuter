import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  testMatch: 'local-signup-sandbox.spec.mjs',
  workers: 1,
  retries: 0,
  timeout: 240_000,
  expect: { timeout: 30_000 },
  outputDir: '../../scratch/local-signup-sandbox/results',
  reporter: [['line'], ['html', { outputFolder: '../../scratch/local-signup-sandbox/report', open: 'never' }]],
  use: {
    channel: 'chrome',
    headless: false,
    baseURL: 'http://localhost:4300',
    viewport: { width: 1440, height: 1000 },
    actionTimeout: 30_000,
    // Avoid recording password-entry actions or checkout/card screenshots.
    trace: 'off',
    screenshot: 'off',
    video: 'off',
  },
});
