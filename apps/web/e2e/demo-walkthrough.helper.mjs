// Read-only real-user walkthrough of the ACME demo tenant on dev.
// Logs in once as the ACME transformation_office admin, visits every
// screen a business-user demo touches, captures a full-page screenshot
// and the visible headline figures for each stop.
// Usage: node scratch/demo-walkthrough/walkthrough.mjs
import { chromium } from '@playwright/test';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { resolve } from 'node:path';

const repo = resolve(import.meta.dirname, '../../..');
const outDir = resolve(repo, 'scratch/demo-walkthrough/shots');
mkdirSync(outDir, { recursive: true });

const credentials = JSON.parse(readFileSync(resolve(repo, 'credentials.json'), 'utf8'));
const fixture = credentials.five_tenant_fixture;
const baseUrl = fixture.base_url;
if (fixture.environment !== 'dev' || new URL(baseUrl).hostname !== 'transmuter-dev.ishirock.tech') {
  throw new Error('Walkthrough is restricted to the approved dev environment.');
}

const STOPS = [
  { slug: '01-operational-dashboard', route: '/dashboard', label: 'Operational Dashboard' },
  { slug: '02-financial-dashboard', route: '/financials', label: 'Financial Dashboard' },
  { slug: '03-initiative-portfolio', route: '/financials/initiative-portfolio', label: 'Initiative Portfolio' },
  { slug: '04-investments-payback', route: '/financials/investments-payback', label: 'Investments & Payback' },
  { slug: '05-bankable-plan', route: '/financials/bankable-plan', label: 'Bankable Plan' },
  { slug: '06-benefits-register', route: '/financials/benefits-register', label: 'Benefits Register' },
  { slug: '07-benefit-tracking', route: '/financials/benefit-tracking', label: 'Benefit Tracking' },
  { slug: '08-waterline', route: '/financials/waterline', label: 'Waterline & Target Locks' },
  { slug: '09-shared-costs', route: '/shared-costs', label: 'Shared Costs' },
  { slug: '10-control-tower', route: '/reports/control-tower', label: 'Executive Control Tower' },
  { slug: '11-initiative-pipeline', route: '/initiatives/pipeline', label: 'Initiative Pipeline' },
  { slug: '12-initiative-matrix', route: '/initiatives/matrix', label: 'Initiative Matrix' },
  { slug: '13-operations-transformation', route: '/operations/transformation', label: 'Operations — Transformation Management' },
  { slug: '14-operations-financial', route: '/operations/financial', label: 'Operations — Financial Operations' },
  { slug: '15-operations-governance', route: '/operations/governance', label: 'Operations — Governance & Cadence' },
  { slug: '16-roadmap', route: '/progress/roadmap', label: 'Roadmap & Milestones' },
  { slug: '17-action-items', route: '/progress/action-items', label: 'Action Items' },
  { slug: '18-status-updates', route: '/progress/status-updates', label: 'Status Updates' },
  { slug: '19-governance-gates', route: '/pmo/governance', label: 'Gate Approvals' },
  { slug: '20-risks', route: '/pmo/risks', label: 'Risk Register' },
  { slug: '21-kpis', route: '/pmo/kpis', label: 'KPI Management' },
  { slug: '22-meetings', route: '/meetings', label: 'Meetings' },
  { slug: '23-people', route: '/people', label: 'People' },
  { slug: '24-admin', route: '/admin', label: 'Admin' },
  { slug: '25-profile', route: '/profile', label: 'Profile' },
];

const manifest = { baseUrl, capturedAt: null, stops: [], initiativeDetail: [] };

async function settle(page) {
  await page.waitForLoadState('domcontentloaded');
  await page.waitForLoadState('networkidle', { timeout: 10_000 }).catch(() => undefined);
  await page
    .locator('div[role="status"].fixed.inset-0')
    .waitFor({ state: 'hidden', timeout: 30_000 })
    .catch(() => undefined);
  await page.waitForTimeout(700);
}

const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
const page = await context.newPage();
const pageErrors = [];
page.on('pageerror', (err) => pageErrors.push(String(err)));

await page.goto(`${baseUrl}/auth/login`, { waitUntil: 'domcontentloaded' });
await page.getByLabel('Email Address').fill(fixture.tenant_admins.acme);
await page.getByLabel('Password').fill(fixture.shared_password);
await page.getByRole('button', { name: 'Sign in to Transmuter' }).click();
await page.waitForURL((url) => url.pathname === '/dashboard', { timeout: 30_000 });
await settle(page);

for (const stop of STOPS) {
  await page.goto(`${baseUrl}${stop.route}`, { waitUntil: 'domcontentloaded' });
  await settle(page);
  const finalPath = new URL(page.url()).pathname;
  const heading = await page
    .locator('h1')
    .first()
    .innerText({ timeout: 5_000 })
    .catch(() => '(no h1)');
  const bodyText = await page.locator('body').innerText();
  const money = [...new Set(bodyText.match(/\$[\d,]+(?:\.\d+)?[MK]?/g) || [])].slice(0, 40);
  await page.screenshot({ path: resolve(outDir, `${stop.slug}.png`), fullPage: true });
  manifest.stops.push({
    ...stop,
    finalPath,
    redirected: finalPath !== stop.route,
    heading: heading.trim(),
    moneyFigures: money,
  });
  console.log(`${stop.slug}: ${finalPath}${finalPath !== stop.route ? ' (REDIRECTED)' : ''} — ${heading.trim().slice(0, 60)}`);
}

// Initiative detail deep-dive: ENT-006 value case
await page.goto(`${baseUrl}/initiatives/pipeline`, { waitUntil: 'domcontentloaded' });
await settle(page);
const ent006 = page.getByText('ENT-006').first();
if (await ent006.isVisible().catch(() => false)) {
  await ent006.click();
  await settle(page);
  await page.screenshot({ path: resolve(outDir, '26-ent-006-detail.png'), fullPage: true });
  const detailText = await page.locator('body').innerText();
  manifest.initiativeDetail.push({
    code: 'ENT-006',
    finalPath: new URL(page.url()).pathname,
    moneyFigures: [...new Set(detailText.match(/\$[\d,]+(?:\.\d+)?[MK]?/g) || [])].slice(0, 30),
  });
  console.log('26-ent-006-detail captured');
}

manifest.capturedAt = new Date().toISOString();
manifest.pageErrors = pageErrors;
writeFileSync(resolve(repo, 'scratch/demo-walkthrough/manifest.json'), JSON.stringify(manifest, null, 2));
console.log(`DONE — ${manifest.stops.length} stops, ${pageErrors.length} page errors`);
await browser.close();
