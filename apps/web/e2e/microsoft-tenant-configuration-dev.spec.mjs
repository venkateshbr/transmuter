import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const repo = resolve(import.meta.dirname, '../../..');
const credentials = JSON.parse(readFileSync(resolve(repo, 'credentials.json'), 'utf8'));
const baseUrl = process.env.TRANSMUTER_UI_BASE_URL ?? 'https://transmuter-dev.ishirock.tech';
const directoryId = process.env.TRANSMUTER_MICROSOFT_DIRECTORY_ID;
const administrator = credentials.runbook_e2e.users.acme_tenant_admin;
const deniedUser = credentials.runbook_e2e.users.acme_pmo_lead;
const isolatedAdministrator = {
  email: credentials.five_tenant_fixture.tenant_admins.northstar,
  password: credentials.five_tenant_fixture.shared_password,
};
const requiredScopes = [
  'Calendars.ReadWrite',
  'offline_access',
  'OnlineMeetings.Read',
  'OnlineMeetingTranscript.Read.All',
  'openid',
  'profile',
  'User.Read',
];

const target = new URL(baseUrl);
if (target.protocol !== 'https:' || target.hostname !== 'transmuter-dev.ishirock.tech') {
  throw new Error(
    'Microsoft tenant acceptance is restricted to the approved development environment.',
  );
}
if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(directoryId ?? '')) {
  throw new Error(
    'Set TRANSMUTER_MICROSOFT_DIRECTORY_ID to the canonical development Entra directory ID.',
  );
}

async function login(user) {
  const response = await fetch(`${baseUrl}/api/auth/login`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ email: user.email, password: user.password }),
  });
  expect(response.status).toBe(200);
  return response.json();
}

async function api(path, session, init = {}) {
  return fetch(`${baseUrl}/api${path}`, {
    ...init,
    headers: {
      authorization: `Bearer ${session.access_token}`,
      ...(init.body ? { 'content-type': 'application/json' } : {}),
      ...init.headers,
    },
  });
}

test('tenant administrator configures a tenant-bound Microsoft organizer consent', async ({
  browser,
}) => {
  test.setTimeout(120_000);
  const session = await login(administrator);

  const deniedSession = await login(deniedUser);
  const deniedReadiness = await api('/meeting-integrations/microsoft/readiness', deniedSession);
  expect(deniedReadiness.status).toBe(403);
  const deniedWrite = await api('/meeting-integrations/microsoft/configuration', deniedSession, {
    method: 'PUT',
    body: JSON.stringify({ directory_tenant_id: directoryId }),
  });
  expect(deniedWrite.status).toBe(403);

  const isolatedSession = await login(isolatedAdministrator);
  const isolatedReadinessResponse = await api(
    '/meeting-integrations/microsoft/readiness',
    isolatedSession,
  );
  expect(isolatedReadinessResponse.status).toBe(200);
  expect(await isolatedReadinessResponse.json()).toMatchObject({
    tenant_directory_configured: false,
    tenant_directory_id: null,
    next_action: 'configure_tenant_directory',
  });

  const invalid = await api('/meeting-integrations/microsoft/configuration', session, {
    method: 'PUT',
    body: JSON.stringify({ directory_tenant_id: 'organizations'.padEnd(36, 'x') }),
  });
  expect(invalid.status).toBe(422);

  const configured = await api('/meeting-integrations/microsoft/configuration', session, {
    method: 'PUT',
    body: JSON.stringify({ directory_tenant_id: directoryId }),
  });
  expect(configured.status).toBe(200);
  const readiness = await configured.json();
  expect(readiness).toMatchObject({
    configured: true,
    platform_configured: true,
    tenant_directory_configured: true,
    tenant_directory_id: directoryId,
    environment: 'development',
    deployment_schema: 'transmuter_dev',
    expected_redirect_uri: `${baseUrl}/api/meeting-integrations/microsoft/oauth/callback`,
    required_scopes: requiredScopes,
    next_action: 'authorize_organizer',
  });
  expect(JSON.stringify(readiness)).not.toContain('client_secret');

  const oauthStart = await api('/meeting-integrations/microsoft/oauth/start', session, {
    method: 'POST',
    body: JSON.stringify({}),
  });
  expect(oauthStart.status).toBe(200);
  const authorizationUrl = new URL((await oauthStart.json()).authorization_url);
  expect(authorizationUrl.hostname).toBe('login.microsoftonline.com');
  expect(authorizationUrl.pathname).toContain(`/${directoryId}/oauth2/v2.0/authorize`);
  expect(authorizationUrl.searchParams.get('response_mode')).toBe('form_post');
  expect(authorizationUrl.searchParams.get('code_challenge_method')).toBe('S256');
  expect(authorizationUrl.searchParams.get('scope')?.split(' ').sort()).toEqual(
    [...requiredScopes].sort(),
  );

  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  await context.addInitScript(
    ({ accessToken, refreshToken }) => {
      localStorage.setItem('access_token', accessToken);
      if (refreshToken) localStorage.setItem('refresh_token', refreshToken);
    },
    { accessToken: session.access_token, refreshToken: session.refresh_token },
  );
  const page = await context.newPage();
  const serverErrors = [];
  page.on('response', (response) => {
    if (response.status() >= 500) serverErrors.push(`${response.status()} ${response.url()}`);
  });
  await page.goto(`${baseUrl}/admin`, { waitUntil: 'domcontentloaded' });
  await page.getByRole('button', { name: 'Open Microsoft 365 admin tab' }).click();
  await expect(page.getByTestId('microsoft-readiness')).toContainText('Platform application');
  await expect(page.getByTestId('microsoft-readiness')).toContainText('Managed and ready');
  await expect(page.getByLabel('Directory (tenant) ID')).toHaveValue(directoryId);
  await expect(page.getByRole('button', { name: 'Connect Microsoft 365 organizer' })).toBeEnabled();
  const accessibility = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(accessibility.violations).toEqual([]);
  expect(serverErrors).toEqual([]);
  await context.close();
});
