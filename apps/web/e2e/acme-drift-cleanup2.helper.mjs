// Second-pass ACME dev drift cleanup (user-approved restoration of the
// canonical fixture), all through the real admin browser workflow:
//   1. Remove any Market beyond the canonical pair (Group, Regional).
//   2. Reset the admin's personal Operational Dashboard layout so the
//      required decision widgets (workstream targets, stage-gate waterline,
//      value matrix) are visible again.
// Usage: node e2e/acme-drift-cleanup2.helper.mjs  (from apps/web)
import { chromium } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const repo = resolve(import.meta.dirname, '../../..');
const credentials = JSON.parse(readFileSync(resolve(repo, 'credentials.json'), 'utf8'));
const fixture = credentials.five_tenant_fixture;
const baseUrl = fixture.base_url;
if (fixture.environment !== 'dev' || new URL(baseUrl).hostname !== 'transmuter-dev.ishirock.tech') {
  throw new Error('Cleanup is restricted to the approved dev environment.');
}

const CANONICAL_MARKETS = new Set(['Group', 'Regional']);

async function settle(page) {
  await page.waitForLoadState('domcontentloaded');
  await page.waitForLoadState('networkidle', { timeout: 10_000 }).catch(() => undefined);
  await page
    .locator('div[role="status"].fixed.inset-0')
    .waitFor({ state: 'hidden', timeout: 30_000 })
    .catch(() => undefined);
  await page.waitForTimeout(500);
}

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });

await page.goto(`${baseUrl}/auth/login`, { waitUntil: 'domcontentloaded' });
await page.getByLabel('Email Address').fill(fixture.tenant_admins.acme);
await page.getByLabel('Password').fill(fixture.shared_password);
await page.getByRole('button', { name: 'Sign in to Transmuter' }).click();
await page.waitForURL((url) => url.pathname === '/dashboard', { timeout: 30_000 });
await settle(page);

// 1. Markets
await page.goto(`${baseUrl}/admin`, { waitUntil: 'domcontentloaded' });
await settle(page);
await page.getByRole('button', { name: 'Open Strategic Parameters admin tab' }).click();
await settle(page);
const marketInputs = page.getByLabel('Market name', { exact: true });
await marketInputs.first().waitFor({ timeout: 20_000 });
const marketDeletes = page.getByLabel('Delete market', { exact: true });
const count = await marketInputs.count();
console.log(`markets before: ${count}`);
for (let index = count - 1; index >= 0; index -= 1) {
  const value = (await marketInputs.nth(index).inputValue()).trim();
  if (!CANONICAL_MARKETS.has(value)) {
    console.log(`deleting non-canonical market "${value}"`);
    await marketDeletes.nth(index).click();
    await settle(page);
  }
}
console.log(`markets after: ${await marketInputs.count()}`);

// 2. Reset personal dashboard layout
await page.goto(`${baseUrl}/dashboard`, { waitUntil: 'domcontentloaded' });
await settle(page);
await page.getByRole('button', { name: 'Customize dashboard layout' }).click();
await page.getByRole('button', { name: 'Reset dashboard layout' }).click();
await page.getByText('Personal layout reset.').waitFor({ timeout: 20_000 });
console.log('personal dashboard layout reset');
await page.reload({ waitUntil: 'domcontentloaded' });
await settle(page);
for (const id of ['dashboard-workstream-targets', 'dashboard-stage-gate-waterline', 'dashboard-value-matrix']) {
  const visible = await page
    .getByTestId(id)
    .isVisible()
    .catch(() => false);
  console.log(`${id} visible: ${visible}`);
}
await browser.close();
console.log('CLEANUP2 COMPLETE');
