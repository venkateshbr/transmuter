// #600/#607: explicitly enabled local sandbox only; not in the core runner.
import { test, expect } from '@playwright/test';
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { loadTestCredentials } from './test-credentials.mjs';

const localOrigin = 'http://localhost:4300';
const evidenceDir = resolve(import.meta.dirname, '../../../scratch/local-signup-sandbox');
const { password } = loadTestCredentials();

async function login(page, email) {
  await page.goto(`${localOrigin}/auth/login`);
  await page.getByLabel('Email Address').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Sign in to Transmuter' }).click();
}

test('local sandbox checkout provisions chosen-password login and exact-slug deletion', async ({ page, browser, baseURL }) => {
  test.skip(process.env.TRANSMUTER_LOCAL_SANDBOX_CLEANUP_ONLY === '1', 'Cleanup-only mode never opens a new provider checkout.');
  test.setTimeout(360_000);
  expect(baseURL).toBe(localOrigin);
  if (process.env.TRANSMUTER_LOCAL_STRIPE_SANDBOX !== '1') {
    throw new Error('Root must configure the isolated sandbox and explicitly enable this local-only suite.');
  }
  mkdirSync(evidenceDir, { recursive: true });
  const suffix = Date.now();
  const tenantName = `Local Sandbox ${suffix}`;
  const tenantSlug = `local-sandbox-${suffix}`;
  const email = `local-sandbox-${suffix}@example.com`;
  const identifiers = { checkout_session_id: null, stripe_subscription_id: null, stripe_customer_id: null };
  // Preserve every owned session across retries, including an earlier paid run.
  const runIdentifiersPath = resolve(evidenceDir, `provider-cleanup-identifiers-${suffix}.json`);
  const saveIdentifiers = () => {
    const encoded = `${JSON.stringify(identifiers, null, 2)}\n`;
    writeFileSync(runIdentifiersPath, encoded, { mode: 0o600 });
    const legacyPath = resolve(evidenceDir, 'provider-cleanup-identifiers.json');
    const previous = existsSync(legacyPath) ? JSON.parse(readFileSync(legacyPath, 'utf8')) : null;
    if (!previous?.checkout_session_id || previous.checkout_session_id === identifiers.checkout_session_id) {
      writeFileSync(legacyPath, encoded, { mode: 0o600 });
    }
  };
  try {
    await page.goto('/get-started');
    await page.getByLabel('Organization name', { exact: true }).fill(tenantName);
    await expect(page.locator('input[name=organizationSlug]')).toHaveValue(tenantSlug);
    await page.getByLabel('Initial admin name', { exact: true }).fill('Synthetic Sandbox Admin');
    await page.getByLabel('Initial admin email', { exact: true }).fill(email);
    await page.getByLabel('Set password', { exact: true }).fill(password);
    await page.getByLabel('Confirm password', { exact: true }).fill(password);
    await page.getByLabel('Planned users', { exact: true }).fill('10');
    await page.locator('select[name=billingInterval]').selectOption('month');
    const checkoutCreated = page.waitForResponse(response => response.url() === `${localOrigin}/api/billing/checkout-session` && response.request().method() === 'POST');
    await page.getByRole('button', { name: 'Continue to Stripe Checkout', exact: true }).click();
    const checkoutResponse = await checkoutCreated;
    expect(checkoutResponse.ok()).toBe(true);
    await page.waitForURL(url => url.protocol === 'https:' && url.hostname === 'checkout.stripe.com', { timeout: 45_000 });
    // Stripe navigation discards the previous document's response body. The
    // hosted checkout URL itself contains the server-issued session identity.
    const sessionId = page.url().match(/cs_test_[A-Za-z0-9]+/)?.[0];
    expect(sessionId).toMatch(/^cs_test_/);
    identifiers.checkout_session_id = sessionId;
    saveIdentifiers();
    // Both API session identity and the hosted badge must prove sandbox mode.
    await expect(page.getByText(/^(test mode|sandbox)$/i).first()).toBeVisible();
    await page.locator('input[name="cardNumber"]').fill('4242424242424242');
    await page.locator('input[name="cardExpiry"]').fill('1230');
    await page.locator('input[name="cardCvc"]').fill('123');
    if (await page.locator('input[name="billingName"]').count()) await page.locator('input[name="billingName"]').fill('Synthetic Sandbox');
    if (await page.locator('input[name="billingPostalCode"]').count()) await page.locator('input[name="billingPostalCode"]').fill('94107');
    const completionReady = page.waitForResponse(response => response.url() === `${localOrigin}/api/billing/checkout-completion` && response.request().method() === 'POST', { timeout: 120_000 });
    await page.getByRole('button', { name: /Subscribe|Pay/i }).click();
    await page.waitForURL(url => url.origin === localOrigin && url.pathname === '/subscription/success', { timeout: 120_000 });
    const completionResponse = await completionReady;
    expect(completionResponse.ok()).toBe(true);
    const completion = await completionResponse.json();
    expect(completion).toMatchObject({ login_ready: true, provisioning_status: 'provisioned', organization_slug: tenantSlug });
    await expect(page.getByRole('link', { name: 'Go to login', exact: true })).toBeVisible();
    await page.screenshot({ path: resolve(evidenceDir, 'workspace-ready.png') });
    await login(page, email);
    await expect(page).toHaveURL(`${localOrigin}/dashboard`);
    await expect(page.getByTestId('dashboard-needs-attention')).toBeVisible();
    await page.screenshot({ path: resolve(evidenceDir, 'chosen-password-dashboard.png') });

    const adminContext = await browser.newContext();
    try {
      const adminPage = await adminContext.newPage();
      const overviewReady = adminPage.waitForResponse(response => response.url() === `${localOrigin}/api/platform/overview` && response.ok());
      await login(adminPage, 'platform-admin@ishirock.dev');
      await expect(adminPage).toHaveURL(`${localOrigin}/platform`);
      const overview = await (await overviewReady).json();
      const tenant = overview.tenants.find(item => item.slug === tenantSlug);
      expect(tenant).toBeTruthy();
      identifiers.stripe_subscription_id = tenant.stripe_subscription_id || null;
      identifiers.stripe_customer_id = tenant.stripe_customer_id || null;
      saveIdentifiers();
      await adminPage.getByRole('button', { name: `Delete tenant ${tenantName}`, exact: true }).click();
      await adminPage.getByLabel('Tenant deletion confirmation slug', { exact: true }).fill(tenantSlug);
      await adminPage.getByRole('dialog').getByRole('button', { name: 'Delete tenant', exact: true }).click();
      await expect(adminPage.getByRole('dialog')).toContainText('Tenant deleted.', { timeout: 60_000 });
      await adminPage.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).click();
      await expect(adminPage.getByRole('button', { name: `Delete tenant ${tenantName}`, exact: true })).toHaveCount(0);
      await adminPage.screenshot({ path: resolve(evidenceDir, 'tenant-deleted.png') });
      // Finish UI cleanup for any earlier owned paid attempt that stopped at a
      // selector assertion. Match provider IDs, never an arbitrary tenant name.
      const priorOwnedSubscriptions = readdirSync(evidenceDir)
        .filter(name => /^provider-cleanup-identifiers-[0-9]+\.json$/.test(name))
        .map(name => JSON.parse(readFileSync(resolve(evidenceDir, name), 'utf8')).stripe_subscription_id)
        .filter(Boolean);
      for (const prior of overview.tenants.filter(item => item.slug !== tenantSlug
        && item.slug?.startsWith('local-sandbox-') && item.name?.startsWith('Local Sandbox ')
        && priorOwnedSubscriptions.includes(item.stripe_subscription_id))) {
        const priorButton = adminPage.getByRole('button', { name: `Delete tenant ${prior.name}`, exact: true });
        if (!(await priorButton.count())) continue;
        await priorButton.click();
        await adminPage.getByLabel('Tenant deletion confirmation slug', { exact: true }).fill(prior.slug);
        await adminPage.getByRole('dialog').getByRole('button', { name: 'Delete tenant', exact: true }).click();
        await expect(adminPage.getByRole('dialog')).toContainText('Tenant deleted.', { timeout: 60_000 });
        await adminPage.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).click();
        await expect(priorButton).toHaveCount(0);
      }
    } finally {
      await adminContext.close();
    }
    // A fresh browser prevents an earlier tenant session from masking deletion.
    const disposedContext = await browser.newContext();
    try {
      const disposedPage = await disposedContext.newPage();
      await login(disposedPage, email);
      await expect(disposedPage.getByRole('alert')).toBeVisible();
      await expect(disposedPage).toHaveURL(`${localOrigin}/auth/login`);
    } finally {
      await disposedContext.close();
    }
  } finally {
    identifiers.checkout_session_id ||= page.url().match(/cs_test_[A-Za-z0-9]+/)?.[0] || null;
    saveIdentifiers();
  }
});


test('finish owned sandbox tenant cleanup through platform UI and verify disposed logins', async ({ page, browser, baseURL }) => {
  test.skip(process.env.TRANSMUTER_LOCAL_SANDBOX_CLEANUP_ONLY !== '1', 'Explicit cleanup-only mode is separate from checkout.');
  test.setTimeout(240_000);
  expect(baseURL).toBe(localOrigin);
  expect(process.env.TRANSMUTER_LOCAL_STRIPE_SANDBOX).toBe('1');
  const owned = readdirSync(evidenceDir)
    .filter(name => /^provider-cleanup-identifiers-[0-9]+\.json$/.test(name))
    .map(name => ({ suffix: name.match(/[0-9]+/)[0], ...JSON.parse(readFileSync(resolve(evidenceDir, name), 'utf8')) }))
    .filter(item => typeof item.checkout_session_id === 'string' && item.checkout_session_id.startsWith('cs_test_'));
  expect(owned.length).toBeGreaterThan(0);
  const overviewReady = page.waitForResponse(response => response.url() === `${localOrigin}/api/platform/overview` && response.ok());
  await login(page, 'platform-admin@ishirock.dev');
  await expect(page).toHaveURL(`${localOrigin}/platform`);
  const overview = await (await overviewReady).json();
  for (const item of owned) {
    const expectedSlug = `local-sandbox-${item.suffix}`;
    const tenant = overview.tenants.find(row => row.slug === expectedSlug
      && (!item.stripe_subscription_id || row.stripe_subscription_id === item.stripe_subscription_id));
    if (tenant) {
      expect(tenant.slug).toBe(`local-sandbox-${item.suffix}`);
      const row = page.getByRole('row').filter({ has: page.getByText(expectedSlug, { exact: true }) });
      await expect(row).toHaveCount(1);
      const button = row.getByRole('button', { name: `Delete tenant ${tenant.name}`, exact: true });
      await button.click();
      const dialog = page.getByRole('dialog');
      await dialog.getByLabel('Tenant deletion confirmation slug', { exact: true }).fill(tenant.slug);
      await dialog.getByRole('button', { name: 'Delete tenant', exact: true }).click();
      await expect(dialog).toContainText('Tenant deleted.', { timeout: 60_000 });
      await dialog.getByRole('button', { name: 'Close', exact: true }).click();
      await expect(button).toHaveCount(0);
    }
    const context = await browser.newContext();
    try {
      const disposedPage = await context.newPage();
      await login(disposedPage, `local-sandbox-${item.suffix}@example.com`);
      await expect(disposedPage.getByRole('alert')).toBeVisible();
      await expect(disposedPage).toHaveURL(`${localOrigin}/auth/login`);
    } finally {
      await context.close();
    }
  }
  await page.screenshot({ path: resolve(evidenceDir, 'tenant-deleted.png') });
});
