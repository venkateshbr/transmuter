// One-off drift cleanup for the canonical ACME dev tenant, performed
// entirely through the real admin browser workflow (mirrors the
// 'Deterministic temporary initiative cleanup' scenario in
// acme-guide-full.spec.mjs).
//   1. Delete leftover initiative TRN-011 "Autmation of Accounts Payable"
//      via Admin > Data Cleanup with its confirmation code.
//   2. Delete the leftover "Workstream Zori" via Admin > Strategic Parameters.
//   3. Verify the pipeline returns to 10 initiatives and 5 workstreams.
// Usage: node e2e/acme-drift-cleanup.helper.mjs  (from apps/web)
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

const LEFTOVER_NAME = 'Autmation of Accounts Payable';
const LEFTOVER_CODE = 'TRN-011';
const LEFTOVER_WORKSTREAM = 'Workstream Zori';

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

// 1. Delete TRN-011 through Admin > Data Cleanup
await page.goto(`${baseUrl}/admin`, { waitUntil: 'domcontentloaded' });
await settle(page);
await page.getByRole('button', { name: 'Open Data Cleanup admin tab' }).click();
await settle(page);
const selectButton = page.getByRole('button', {
  name: `Select ${LEFTOVER_NAME} for deletion`,
});
const present = await selectButton
  .waitFor({ state: 'visible', timeout: 20_000 })
  .then(() => true)
  .catch(() => false);
if (present) {
  await selectButton.click();
  await page.getByLabel('Initiative delete confirmation code').fill(LEFTOVER_CODE);
  await page
    .locator('div[role="status"].fixed.inset-0')
    .waitFor({ state: 'hidden', timeout: 30_000 })
    .catch(() => undefined);
  await page.getByRole('button', { name: 'Delete selected initiative' }).click();
  await page.getByText(`Deleted ${LEFTOVER_CODE}.`).waitFor({ timeout: 30_000 });
  console.log(`deleted initiative ${LEFTOVER_CODE} (${LEFTOVER_NAME})`);
} else {
  console.log(`initiative ${LEFTOVER_CODE} not present in Data Cleanup — skipping`);
}

// 2. Delete "Workstream Zori" through Admin > Strategic Parameters
await page.goto(`${baseUrl}/admin`, { waitUntil: 'domcontentloaded' });
await settle(page);
await page.getByRole('button', { name: 'Open Strategic Parameters admin tab' }).click();
await settle(page);
const wsInputs = page.getByLabel('Workstream name', { exact: true });
const wsDeletes = page.getByLabel('Delete workstream', { exact: true });
const count = await wsInputs.count();
let removed = false;
for (let index = 0; index < count; index += 1) {
  const value = await wsInputs.nth(index).inputValue();
  if (value.trim() === LEFTOVER_WORKSTREAM) {
    await wsDeletes.nth(index).click();
    await settle(page);
    removed = true;
    console.log(`deleted workstream "${LEFTOVER_WORKSTREAM}"`);
    break;
  }
}
if (!removed) console.log(`workstream "${LEFTOVER_WORKSTREAM}" not found — skipping`);

// 3. Verify canonical state
await settle(page);
const remaining = await page.getByLabel('Workstream name', { exact: true }).count();
console.log(`workstreams now: ${remaining}`);
await page.goto(`${baseUrl}/initiatives/pipeline`, { waitUntil: 'domcontentloaded' });
await settle(page);
const pipelineText = await page.locator('body').innerText();
const match = pipelineText.match(/(\d+) initiatives across/);
console.log(`pipeline: ${match ? match[1] : '?'} initiatives`);
await page.goto(`${baseUrl}/financials`, { waitUntil: 'domcontentloaded' });
await settle(page);
const finText = await page.locator('body').innerText();
for (const expected of ['$9,182,000', '$800,000', '$8,382,000']) {
  console.log(`financials contains ${expected}: ${finText.includes(expected)}`);
}
await browser.close();
console.log('CLEANUP COMPLETE');
