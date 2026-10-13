import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import { loadTestCredentials } from './test-credentials.mjs';

const baseUrl = process.env.TRANSMUTER_UI_BASE_URL ?? 'https://transmuter-dev.ishirock.tech';
const { email, password } = loadTestCredentials({ tenant: 'acme' });
const target = new URL(baseUrl);

if (target.protocol !== 'https:' || target.hostname !== 'transmuter-dev.ishirock.tech') {
  throw new Error('Accessibility acceptance is restricted to the approved development environment.');
}

async function settle(page) {
  await page.waitForLoadState('domcontentloaded');
  await page.waitForLoadState('networkidle', { timeout: 10_000 }).catch(() => undefined);
  await page.locator('div[role="status"].fixed.inset-0').waitFor({ state: 'hidden', timeout: 30_000 }).catch(() => undefined);
}

async function openRoute(page, path) {
  await page.goto(`${baseUrl}${path}`, { waitUntil: 'domcontentloaded' });
  await settle(page);
  expect(new URL(page.url()).pathname).toBe(path);
}

async function scan(page, path) {
  const results = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(results.violations, `${path} WCAG violations:\n${results.violations.map(
    violation => `${violation.id}: ${violation.nodes.map(node => node.target.join(' ')).join(', ')}`,
  ).join('\n')}`).toEqual([]);
}

test('real development dashboards and critical keyboard paths meet the automated WCAG gate', async ({ page }) => {
  test.setTimeout(180_000);
  const pageErrors = [];
  const serverErrors = [];
  page.on('pageerror', error => pageErrors.push(error.message));
  page.on('response', response => {
    if (response.status() >= 500) serverErrors.push(`${response.status()} ${new URL(response.url()).pathname}`);
  });

  // Isolate first-login state only for the generated acceptance tenant. The
  // browser still signs in normally; no tokens are injected into its storage.
  if (email.split('@')[1]?.startsWith('qa-baseline-')) {
    const setupLogin = await page.request.post(`${baseUrl}/api/auth/login`, { data: { email, password } });
    expect(setupLogin.ok()).toBe(true);
    const token = (await setupLogin.json()).access_token;
    const reset = await page.request.patch(`${baseUrl}/api/auth/me`, {
      headers: { Authorization: `Bearer ${token}` }, data: { onboarding_completed: false },
    });
    expect(reset.ok()).toBe(true);
  }
  await page.goto(`${baseUrl}/auth/login`, { waitUntil: 'domcontentloaded' });
  await page.getByLabel('Email Address').fill(email);
  await page.getByLabel('Password').fill(password);
  const profileReady = page.waitForResponse(response => response.url() === `${baseUrl}/api/auth/me`
    && response.request().method() === 'GET' && response.ok());
  await page.getByRole('button', { name: 'Sign in to Transmuter' }).click();
  await page.waitForURL(url => url.pathname === '/dashboard', { timeout: 30_000 });
  await settle(page);
  const profile = await (await profileReady).json();
  if (!profile.onboarding_completed) {
    const enter = page.getByRole('button', { name: 'Enter Command Center', exact: true });
    await expect(enter).toBeVisible();
    await expect(page.getByRole('dialog', { name: /Welcome to.*Transmuter Platform/ })).toBeVisible();
    await scan(page, '/dashboard:first-login');
    const saved = page.waitForResponse(response => response.url() === `${baseUrl}/api/auth/me`
      && response.request().method() === 'PATCH' && response.ok());
    await enter.focus();
    await page.keyboard.press('Enter');
    await saved;
    await expect(enter).toHaveCount(0);
  }

  await expect(page.getByRole('heading', { name: 'Operational Dashboard.' })).toBeVisible();
  await page.getByRole('button', { name: 'Customize dashboard layout' }).focus();
  await page.keyboard.press('Enter');
  const resizedWidget = page.locator('article.dashboard-widget').first();
  const resize = resizedWidget.getByRole('button', { name: /^Resize / });
  await expect(resize).toBeVisible();
  const originalSizeClass = await resizedWidget.getAttribute('class');
  await resize.focus();
  await page.keyboard.press('Enter');
  await expect(resizedWidget).not.toHaveClass(originalSizeClass);
  await page.getByRole('button', { name: 'Cancel dashboard layout changes' }).click();
  await scan(page, '/dashboard');

  await openRoute(page, '/progress/roadmap');
  const milestone = page.locator('[data-roadmap-milestone]').first();
  await expect(milestone).toBeVisible();
  await milestone.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('roadmap-milestone-modal')).toBeVisible();
  await page.getByRole('button', { name: 'Close milestone detail' }).click();
  await scan(page, '/progress/roadmap');

  await openRoute(page, '/initiatives/pipeline');
  const pipelineRow = page.locator('[role="button"][aria-expanded]').first();
  await expect(pipelineRow).toBeVisible();
  await pipelineRow.focus();
  await page.keyboard.press('Space');
  await expect(pipelineRow).toHaveAttribute('aria-expanded', 'true');
  await scan(page, '/initiatives/pipeline');

  await openRoute(page, '/admin');
  await page.getByRole('button', { name: 'Open Microsoft 365 admin tab' }).click();
  await expect(page.getByTestId('microsoft-readiness')).toBeVisible({ timeout: 30_000 });
  await expect(page.getByLabel('Directory (tenant) ID')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Save Microsoft Entra directory ID' })).toBeVisible();
  await scan(page, '/admin?tab=Microsoft%20365');

  await openRoute(page, '/financials/investments-payback');
  await expect(page.getByTestId('payback-context')).toBeVisible({ timeout: 30_000 });
  await scan(page, '/financials/investments-payback');

  expect(pageErrors, 'Uncaught browser errors').toEqual([]);
  expect(serverErrors, 'Server errors').toEqual([]);
});
