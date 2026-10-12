// #607: normal login and visible interactions on local or isolated development fixtures.
import { test, expect } from '@playwright/test';
import { loadTestCredentials } from './test-credentials.mjs';

const uiBaseUrl = process.env.TRANSMUTER_UI_BASE_URL || 'http://localhost:4300';
const isLocal = uiBaseUrl === 'http://localhost:4300';
if (!isLocal && uiBaseUrl !== 'https://transmuter-dev.ishirock.tech') {
  throw new Error('Native journeys permit only localhost:4300 or the fixed development hostname.');
}
const apiBaseUrl = process.env.TRANSMUTER_API_BASE_URL || `${uiBaseUrl}/api`;
const allowedApiUrls = isLocal
  ? ['http://localhost:8000', 'http://localhost:4300/api']
  : ['https://transmuter-dev.ishirock.tech/api'];
if (!allowedApiUrls.includes(apiBaseUrl)) {
  throw new Error('Native API monitoring must match the permitted local/development application.');
}
if (!isLocal && (!process.env.TRANSMUTER_E2E_EMAIL || !process.env.TRANSMUTER_E2E_PASSWORD)) {
  throw new Error('Development native journeys require an explicit isolated tenant email/password fixture.');
}
const credentials = loadTestCredentials();
const password = credentials.password;
const email = process.env.TRANSMUTER_E2E_EMAIL ? credentials.email : 'rbac-transformation-office@ishirock.dev';
const platformEmail = process.env.TRANSMUTER_PLATFORM_E2E_EMAIL || (isLocal ? 'platform-admin@ishirock.dev' : null);
const platformPassword = process.env.TRANSMUTER_PLATFORM_E2E_PASSWORD || (isLocal ? password : null);

test('platform administrator reads every published guide and uses browser history', async ({ page }) => {
  test.skip(!isLocal && (!platformEmail || !platformPassword), 'Development platform-admin fixture is absent; mandatory local guide journey remains enabled.');
  await page.goto('/auth/login');
  await page.getByLabel('Email Address').fill(platformEmail);
  await page.getByLabel('Password', { exact: true }).fill(platformPassword);
  await page.getByRole('button', { name: 'Sign in to Transmuter' }).click();
  await expect(page).toHaveURL(/\/platform$/);
  await page.goto('/platform/guides');
  for (const slug of ['administration', 'user-operations', 'dashboards-reporting', 'platform-design']) {
    await page.getByTestId(`guide-index-${slug}`).click();
    await expect(page).toHaveURL(new RegExp(`/platform/guides/${slug}$`));
    await expect(page.getByTestId(`guide-index-${slug}`)).toHaveAttribute('aria-current', 'page');
    await expect(page.locator('article')).toBeVisible();
    await expect(page.locator('.guide-content h2').first()).toBeVisible();
    await page.screenshot({ path: `../../scratch/local-user-browser/guide-${slug}.png`, fullPage: true });
  }
  await page.goBack();
  await expect(page).toHaveURL(/\/dashboards-reporting$/);
  await expect(page.locator('article header h2')).toContainText(/Dashboard/i);
  await page.goForward();
  await expect(page).toHaveURL(/\/platform-design$/);
  await expect(page.locator('article header h2')).toContainText(/Platform/i);
  await page.getByLabel('Toggle theme', { exact: true }).click();
  await expect(page.locator('html')).toHaveClass(/dark/);
  await page.screenshot({ path: '../../scratch/local-user-browser/guide-dark.png', fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByTestId('platform-guide-library')).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
  await page.screenshot({ path: '../../scratch/local-user-browser/guide-mobile-dark.png', fullPage: true });
  await page.getByLabel('Toggle theme', { exact: true }).click();
  await expect(page.locator('html')).not.toHaveClass(/dark/);
  await page.screenshot({ path: '../../scratch/local-user-browser/guide-mobile-light.png', fullPage: true });
});

test('a transformation-office user follows the initiative and reporting workflows', async ({ page }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('response', response => {
    if ((response.url().startsWith(`${apiBaseUrl}/`) || response.url().startsWith(`${uiBaseUrl}/api/`)) && response.status() >= 500) {
      errors.push(`${response.status()} ${new URL(response.url()).pathname}`);
    }
  });
  await page.goto('/auth/login');
  await page.getByLabel('Email Address').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Sign in to Transmuter' }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByRole('heading', { name: 'Operational Dashboard.', exact: true })).toBeVisible();
  await expect(page.getByText('Needs attention', { exact: true }).first()).toBeVisible();
  await expect(page.getByTestId('dashboard-load-error')).toHaveCount(0);
  await page.screenshot({ path: '../../scratch/local-user-browser/dashboard.png', fullPage: true });

  // Follow the administration guide to complete strategic setup through the UI.
  await page.goto('/admin');
  await page.getByRole('button', { name: 'Open Strategic Parameters admin tab', exact: true }).click();
  for (const [kind, value] of [['market', 'Singapore'], ['theme', 'Automation'], ['tag', 'automation']]) {
    const names = page.getByRole('textbox', { name: `${kind[0].toUpperCase()}${kind.slice(1)} name`, exact: true });
    if (!(await names.count())) {
      await page.getByRole('textbox', { name: `New ${kind} name`, exact: true }).fill(value);
      const saved = page.waitForResponse(response => response.url().includes('/api/admin/') && response.request().method() === 'PUT' && response.ok());
      await page.getByRole('button', { name: `Create ${kind}`, exact: true }).click();
      await saved;
      await expect(names.first()).toBeVisible();
    }
  }

  await page.goto('/initiatives/pipeline');
  await page.getByRole('button', { name: /New Initiative/i }).click();
  await page.getByText('Create with Transmuter', { exact: true }).click();
  const name = `Browser release acceptance ${Date.now()}`;
  await page.locator('#init-name').fill(name);
  await page.locator('#init-country').selectOption({ index: 1 });
  const theme = page.locator('#init-theme');
  await expect(theme.locator('option')).not.toHaveCount(1);
  await theme.selectOption({ index: 1 });
  await page.locator('#init-type').selectOption('cost_reduction');
  await page.locator('#init-impact').selectOption('recurring');
  await page.locator('#init-tag').selectOption({ index: 1 });
  await page.getByRole('button', { name: 'Go to next step', exact: true }).click();
  await page.locator('#init-summary').fill('Release acceptance entered by a real browser user.');
  await page.locator('#init-value-logic').fill('Reduce recurring processing costs.');
  await page.locator('#init-deps').fill('Seeded workstreams and users.');
  await page.getByRole('button', { name: 'Go to next step', exact: true }).click();
  await page.locator('#init-start').fill('2026-10-01');
  await page.locator('#init-end').fill('2026-12-31');
  await page.getByRole('button', { name: 'Generate initiative suggestions', exact: true }).click();
  await expect(page.getByText('HITL Review', { exact: false }).first()).toBeVisible({ timeout: 60_000 });
  await page.getByRole('button', { name: 'Create initiative', exact: true }).click();
  await expect(page).toHaveURL(/\/initiatives\/[0-9a-f-]+$/);
  await expect(page.locator('body')).toContainText(name);
  await page.reload();
  await expect(page.locator('body')).toContainText(name);
  await page.screenshot({ path: '../../scratch/local-user-browser/created-initiative.png', fullPage: true });

  await page.getByRole('button', { name: 'Financials', exact: true }).click();
  await page.getByRole('link', { name: 'Configure initiative financial metrics and cost categories', exact: true }).click();
  await expect(page.getByLabel('Toggle cost category').first()).toBeVisible();
  await page.getByLabel('Toggle cost category').first().check();
  const scopeSaved = page.waitForResponse(response => response.url().endsWith('/financials/selections') && response.request().method() === 'PUT');
  await page.getByRole('button', { name: 'Save financial scope', exact: true }).click();
  expect((await scopeSaved).ok()).toBe(true);
  await expect(page).toHaveURL(/\/initiatives\/[0-9a-f-]+$/);
  await page.getByRole('button', { name: 'Financials', exact: true }).click();
  await page.getByRole('button', { name: /Edit Details/i }).click();
  const costName = `Browser cost ${Date.now()}`;
  await page.getByLabel('Cost line category', { exact: true }).selectOption({ index: 1 });
  await page.getByLabel('Cost line name', { exact: true }).fill(costName);
  await page.getByLabel('Cost line phasing mode', { exact: true }).selectOption('one_off');
  await page.getByLabel('Cost line amount', { exact: true }).fill('1234.5678');
  await page.getByLabel('Cost line start month', { exact: true }).fill('2026-10');
  const costSaved = page.waitForResponse(response => response.url().endsWith('/financials') && response.request().method() === 'PUT');
  await page.getByRole('button', { name: 'Generate cost line', exact: true }).click();
  const costResponse = await costSaved;
  expect(costResponse.ok()).toBe(true);
  const savedGrid = await costResponse.json();
  expect(savedGrid.cost_lines.find(line => line.name === costName).amount_plan).toBe('1234.5678');
  await page.reload();
  await page.getByRole('button', { name: 'Financials', exact: true }).click();
  await expect(page.locator('body')).toContainText(costName);
  const downloadReady = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Export financial workbook', exact: true }).click();
  const workbook = await downloadReady;
  expect(await workbook.failure()).toBeNull();
  await workbook.saveAs('../../scratch/local-user-browser/financial-workbook.xlsx');
  await page.screenshot({ path: '../../scratch/local-user-browser/financial-entry.png', fullPage: true });

  for (const route of ['/people', '/meetings', '/progress/roadmap', '/progress/action-items', '/financials', '/shared-costs', '/reports/control-tower', '/admin']) {
    // Register before navigation so the screenshot certifies loaded real figures,
    // rather than the page shell that renders before HttpClient completes.
    const financialResponse = route === '/financials'
      ? page.waitForResponse(response => new URL(response.url()).pathname.endsWith('/portfolio/financials') && response.request().method() === 'GET')
      : null;
    await page.goto(route);
    await expect(page).toHaveURL(new RegExp(`${route.replaceAll('/', '\\/')}$`));
    await expect(page.locator('main').first()).toBeVisible();
    await expect(page.locator('body')).not.toContainText('Cannot GET');
    if (financialResponse) {
      const response = await financialResponse;
      expect(response.ok()).toBe(true);
      const financials = await response.json();
      expect(financials.periods.length).toBeGreaterThan(0);
      const totalCosts = financials.summary.find(card => card.key === 'total_costs');
      expect(totalCosts).toBeTruthy();
      const displayedTotal = new Intl.NumberFormat('en-US', {
        style: 'currency', currency: financials.reporting_currency, maximumFractionDigits: 0,
      }).format(Number(totalCosts.plan));
      await expect(page.getByTestId('portfolio-financials-load-error')).toHaveCount(0);
      await expect(page.getByTestId('financial-position-widget')).toContainText(displayedTotal);
      await expect(page.getByRole('button', { name: `Show initiatives for ${financials.periods[0].period}`, exact: true })).toBeVisible();
    }
    await page.screenshot({ path: `../../scratch/local-user-browser/${route.slice(1).replaceAll('/', '-')}.png`, fullPage: true });
  }
  expect(errors, 'browser exceptions and API server errors').toEqual([]);
});

test('a cadence user creates a meeting, persists session notes and completes an action', async ({ page }) => {
  await page.goto('/auth/login');
  await page.getByLabel('Email Address').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Sign in to Transmuter' }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.goto('/meetings');
  await page.getByRole('button', { name: 'Create meeting series', exact: true }).click();
  const suffix = Date.now();
  const meetingName = `Browser cadence ${suffix}`;
  const agenda = `Release readiness ${suffix}`;
  const action = `Confirm baseline evidence ${suffix}`;
  await page.getByLabel('Meeting name', { exact: true }).fill(meetingName);
  await page.getByLabel('Meeting scope', { exact: true }).selectOption('all');
  const owner = page.getByLabel('Meeting owner', { exact: true });
  await expect(owner.locator('option').first()).toBeAttached();
  await owner.selectOption({ index: 0 });
  await page.locator('fieldset').filter({ hasText: 'Participants' }).locator('input[type=checkbox]').first().check();
  await page.getByLabel('Meeting description', { exact: true }).fill('Local browser acceptance only.');
  await page.getByRole('button', { name: 'Create series', exact: true }).click();
  await expect(page).toHaveURL(/\/meetings\/[0-9a-f-]+$/);
  const meetingUrl = page.url();
  await page.getByRole('button', { name: 'Add agenda item', exact: true }).click();
  await page.getByLabel('Agenda topic', { exact: true }).fill(agenda);
  await page.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(page.getByText(agenda, { exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByText(agenda, { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Start next scheduled session', exact: true }).click();
  await page.getByRole('button', { name: 'Start', exact: true }).click();
  await expect(page).toHaveURL(/\/meetings\/sessions\/[0-9a-f-]+$/);
  const notes = `Reviewed baseline evidence ${suffix}.`;
  await page.getByPlaceholder('Capture meeting minutes, decisions, and key discussion points...').fill(notes);
  await expect(page.getByText('All changes saved', { exact: false })).toBeVisible();
  await page.getByLabel('Artifact type', { exact: true }).selectOption('action');
  await page.getByPlaceholder('Capture a new action item...').fill(action);
  await page.getByRole('button', { name: 'Add action', exact: true }).click();
  await expect(page.getByText(action, { exact: true }).first()).toBeVisible();
  await page.reload();
  await expect(page.getByPlaceholder('Capture meeting minutes, decisions, and key discussion points...')).toHaveValue(notes);
  await expect(page.getByText(action, { exact: true }).first()).toBeVisible();
  await page.getByRole('button', { name: 'Toggle action item status', exact: true }).click();
  await expect(page.getByLabel('Artifact status', { exact: true }).first()).toHaveValue('completed');
  await page.screenshot({ path: '../../scratch/local-user-browser/meeting-session.png', fullPage: true });
  await page.getByRole('button', { name: 'Complete Session', exact: true }).click();
  await expect(page).toHaveURL(meetingUrl);
  await page.goto('/progress/action-items');
  await expect(page.getByText(action, { exact: true }).first()).toBeVisible();
  await page.screenshot({ path: '../../scratch/local-user-browser/completed-action.png', fullPage: true });
});
