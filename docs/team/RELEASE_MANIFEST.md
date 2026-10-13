# Release Manifest

This file is the durable audit trail for Hostinger dev-to-production promotion.
GitHub remains the workflow system of record: every release entry should link the
issue, PR, commit, dev validation evidence, schema SQL, and production promotion
status.

## Baseline remediation — 2026-10-13

- Governing [#600](https://github.com/venkateshbr/transmuter/issues/600); remediation PRs #606/#612/#613/#614/#616. [Baseline release record](https://github.com/venkateshbr/transmuter/releases/tag/v1.4.2) is authoritative for the final exact source SHA, successful workflow links and published image digests.
- [Review evidence](RELEASE_BASELINE_REVIEW_2026_10_12.md) and [native browser coverage](../user-guides/local-release-guide-browser-validation.md).
- Latest fresh local acceptance:84 tables/zero drift,747 Python,18 real HTTP,31 additional signed billing HTTP cases, broad UI,nine roles and 3 headed native Chrome journeys in 19.6 seconds. Configured mypy for 135 files passed. Actual Stripe checkout/login, native scheduled portal cancellation, signed lifecycle updates and exact-slug cleanup were separately verified.
- Initial final-application rollout `8d1915c2fa714597608100ee5c6f7548f9ede9fa` verified API image `sha256:4acb5e1c017d9a7a1f4d0d11d89535d2def98ab716c894c1aa952adf638e8f9b` and web image `sha256:db5469e6d8aa20f1c341576c3186b6b1ebc626c03f71a1dfc6bd81fa4016a325`, matching OCI revision and healthy state. Final documentation/workflow commit deployment and acceptance are recorded in #600 before publication.
- Applied once to `transmuter_dev`: `20260825000001_financial_cost_lines_month.sql`, `20261012000001_reconcile_workflow_and_rag_tables.sql`, `20261012000002_enforce_operating_model_writes.sql`. Executed combined SQL SHA256 `0d539c29732dc933a4016963e9f21a619b51ff57de6b97e8fe49fb8eb7c4e9e5`.
- Private VPS backup `/docker/transmuter-dev/baseline-backups/transmuter-dev-6f14572755d8-0d539c29732d-99143070.dump`,1,477,563 bytes, SHA256 `90f487e7c067cfad52be9699482b54ae5c52c1a7af45d1f8cff1a47880eb807a`; pg_restore catalogue and checksum verified. This is not an off-VPS backup or a tested production restore.
- Development has 84 tables, all with RLS, match local canonical names. Money precision 15,4 and restrictive operating-model policies/functions verified. Hermes container recreation preserved its image, effective configuration and `transmuter-dev-hostinger_hermes-data` volume; the helper checks fingerprints.
- Synthetic acceptance tenant has 19 users,5 initiatives,15 milestones,2 meetings,7 attendees,5 agenda items,2 sessions,2 actions,18 financial values and3 cost lines. Ordinary transformation-office login and protected environment secrets were verified; no existing account was reactivated or reset.
- Production remains stopped; no promotion is authorized by this entry. Microsoft connected-provider acceptance and Resend delivery are not claimed. Shared merchant branding/unbound legacy billing reconciliation remain #617, before any production promotion.

Development callback configuration was verified after #615 deployed: the fixed
`https://transmuter-dev.ishirock.tech/api/billing/webhook` test endpoint handles
checkout completion and subscription updated/deleted. A real owned Stripe event
was resent specifically to it; public Nginx recorded HTTP200, billing/intent
hashes and organization inventory remained unchanged. Other app endpoints were
verified unchanged. Endpoint credentials remain private. Evidence:
`scratch/dev-stripe-public-delivery-evidence.json`,
`scratch/dev-stripe-webhook-setup.log`; governing #600/#615.


## Process

1. During feature work, deploy to Hostinger dev with:
   `infra/hostinger/deploy-change-to-dev.sh`
2. If SQL is required, apply it to dev with:
   `infra/hostinger/deploy-change-to-dev.sh --schema path/to/change.sql`
3. Before promotion, add or update the release entry below with:
   - issue and PR links,
   - commit SHA,
   - schema files applied to `transmuter_dev`,
   - validation evidence,
   - production schema files that must be applied.
4. Promote only after review/merge and explicit approval:
   `CONFIRM_PROMOTE=1 infra/hostinger/promote-dev-to-prod.sh`
5. If production SQL is required, pass every required SQL file in order:
   `CONFIRM_PROMOTE=1 infra/hostinger/promote-dev-to-prod.sh --schema path/to/change.sql`
6. After production validation, update the entry with promotion time, validation
   result, and any operational notes.

Deployment note:
- Hostinger deploy commands use the remote VPS Docker project API. The API
  fetches the pushed GitHub commit and `docker-compose.hostinger.yml`, then
  builds/recreates the selected Docker project on the VPS.
- Keep `HOSTINGER_API_KEY` or `HOSTINGER_API_TOKEN` and `HOSTINGER_VPS_ID` in an
  ignored local `.env`, `infra/hostinger/.env`, `infra/hostinger/.env.dev`, or
  the operator shell.
- Dev and production remain separate Docker Compose projects on the same
  Hostinger VPS. `infra/hostinger/deploy.sh` is legacy VPS-local fallback only.

## Current Release Entries

### 2026-08-10 - Tenant-native Microsoft 365 Consent

Status: deployed and accepted in development; production excluded

GitHub tracking:

- Parent `#536`; requirements `#537`; architecture `#538`; design `#539`;
  backend `#540`; frontend `#541`; Prahari `#542`; Aksha `#543`; Sthira `#544`.
- Branch `feat/536-tenant-native-microsoft-consent`.
- Clean pre-change release tag `v1.4.0` at `32a123a`.

Scope:

- Replace the environment-wide Entra Directory ID with a tenant-admin-managed,
  tenant-scoped Directory ID.
- Keep the multitenant SaaS application ID/credential environment-scoped, derive
  the callback from `APP_PUBLIC_URL`, and own the exact permission set in code.
- Add tenant-scoped configuration storage/RLS, safe backfill from verified
  existing connections, locked/audited mutation, Admin configuration UX, and
  real cross-tenant acceptance.
- Apply `supabase/migrations/20260810000001_tenant_native_microsoft_graph.sql`
  only to `transmuter_dev` during this release. Production requires a separate
  explicit founder instruction.

Development deployment:

- Functional head `f2ce537` is running as uniquely tagged API/web images
  `transmuter-api:hostinger-dev-f2ce537` and
  `transmuter-web:hostinger-dev-f2ce537`; both containers and public
  `/health`/`/api/health` checks passed.
- Hostinger action `108598339` completed but retained stale source-built images.
  The documented VPS-local fallback rebuilt the exact pushed source while
  preserving `/docker/transmuter-dev/.env`, database/volumes, and the existing
  Hermes container.
- Schema job `transmuter-schema-dev-20260810101223` applied
  `supabase/migrations/20260810000001_tenant_native_microsoft_graph.sql` to
  `transmuter_dev`. The schema payload transport now uses gzip plus base64 so a
  migration cannot exceed Hostinger's 8192-byte environment-value limit; the
  remote job verifies the decompressed SHA-256 before applying SQL.

Development acceptance:

- Public dev validation and source SHA-256 checks passed for the API service,
  Admin UI, consolidated administration guide, and schema-apply helper.
- PostgreSQL catalog inspection confirmed RLS on
  `microsoft_graph_tenant_configs`, tenant-scoped selection, no direct
  `authenticated` table grant, and a security-definer mutation function with a
  pinned `pg_catalog, transmuter_dev` search path executable only by
  `service_role`.
- Real browser/API acceptance in
  `apps/web/e2e/microsoft-tenant-configuration-dev.spec.mjs` passed: canonical
  Directory ID validation, tenant-admin save/read, PMO denial, second-tenant
  isolation, secret-free readiness, tenant-specific OAuth authority, PKCE,
  `form_post`, exact seven delegated scopes, Admin rendering, and zero automated
  WCAG violations or HTTP 5xx.
- The configuration table contains one canonical tenant-owned development row;
  the configuration mutation produced matching audited create/update events.
  No Microsoft organizer consent or Graph call was performed, so live organizer
  consent/invite/transcript acceptance remains external follow-up.
- Canonical administration, design, onboarding and environment references now
  distinguish the shared environment application credential from tenant-owned
  directory/service-principal/consent/token state, include the founder testing
  checklist, and identify customer-managed applications (BYOA) as deferred
  issue `#546` rather than a currently available Admin setting.
- Documentation reconciliation was merged in PR `#547` at `74bc297`. Hostinger
  action `108606517` accepted the commit but retained the prior image, so the
  VPS-local fallback rebuilt only the development API as
  `transmuter-api:hostinger-dev-74bc297`; web, Hermes, database, volumes and
  environment were preserved. Public health, deployed guide SHA-256 equality,
  all four Platform Admin guide pages, search/filter/deep links, dark/mobile
  rendering and normal-tenant guide denial passed against the real dev app.
  The ignored platform-admin password fixture was stale; the acceptance run used
  a five-minute test token generated inside the running API without changing an
  account or exposing the signing secret.
- Angular `46/46` tests, production build, TypeScript, Prettier, focused backend
  Microsoft integration tests, Ruff, mypy, migration drift/spec validation, and
  all GitHub PR checks passed. The broad backend suite still has known
  credential/rate-limit-dependent failures outside this feature and is not used
  as evidence of a fully green offline suite.

Production status:

- Not deployed and not migrated. Promotion remains prohibited until the founder
  gives an explicit production instruction.

### 2026-08-10 - Residual Functional and Accessibility Hardening

Status: deployed to development; API, security, keyboard, accessibility, and
browser acceptance complete; production excluded pending explicit founder
instruction

GitHub tracking:

- Parent `#526`; requirements `#527`; architecture `#528`; design `#529`;
  backend `#530`; frontend `#531`; Prahari `#532`; Aksha `#533`; Sthira `#534`.
- PR `#535` from `feat/526-residual-functional-hardening`.
- Functional and accepted development head before this release-record update:
  `cdca2da` (`aa30b30` backend/readiness, followed by accessibility corrections).

Delivered scope:

- Added tenant-admin-only `GET /meeting-integrations/microsoft/readiness` and an
  Admin readiness panel showing only safe environment/schema, exact callback,
  seven required scopes, connection state, safe error/reconnect reason, and next
  action. It exposes no client/tenant IDs, secrets, tokens, OAuth state, PII, or
  internal fingerprints.
- Investments & Payback now separates loading, API failure/retry, successful
  empty, and populated states and shows governed source, scenario, value year,
  reporting currency, and load time.
- Added official axe/Playwright WCAG automation and keyboard journeys for the
  Operational Dashboard layout, Roadmap milestones, initiative pipeline,
  payback, and Microsoft readiness. Corrected global secondary contrast,
  dashboard/admin/payback status contrast, and pipeline nested-interactive and
  priority contrast defects found by the real scan.
- Added a protected manual `development-acceptance` workflow that fails closed
  when exact-commit or real credentials are absent. Automated checks supplement
  manual screen-reader, zoom/reflow, and usability review.

Validation:

- Focused Microsoft integration suite passed `62/62`; Ruff, format, and mypy
  passed. Real API verified 7 exact scopes, 11 governed payback rows, and
  tenant viewer denial (`403`).
- Angular production build, TypeScript, `46/46` frontend tests, schema-spec, and
  migration-drift checks passed. The representative real Playwright WCAG and
  keyboard suite passed with zero violations, page exceptions, or HTTP 5xx.
- A broad local backend run reached 629 passes but cannot be considered complete
  because credential-dependent Supabase tests were unavailable and shared-test
  login attempts rate-limited; real development checks above are the acceptance
  authority for the touched journeys.

Development deployment:

- Hostinger action `108592691` accepted the pushed source but retained the old
  `c2f54e9` images. The documented VPS-local fallback staged the pushed branch,
  preserved `/docker/transmuter-dev/.env`, volumes, Hermes, and the external
  `transmuter_dev` schema, then rebuilt uniquely tagged API/web images.
- No SQL migration or tenant data mutation was required. Public development
  health and exact source hashes passed. Microsoft is correctly reported as
  disconnected until the external Entra registration/consent is completed.
- Production code, schema, credentials, and consent were not touched.

### 2026-08-09 - Functional Platform Remediation

Status: deployed to development; source, schema, security, API, browser, and CI
acceptance complete; production excluded pending explicit founder instruction

GitHub tracking:

- Parent issue `#516`; requirements `#520`; architecture `#518`; design `#517`;
  backend `#519`; frontend `#523`; Prahari `#522`; Aksha `#524`; Sthira `#521`.
- PR `#525` from `feat/516-functional-remediation`.
- Clean pre-change release baseline `v1.3.0` at `66232af`.
- Functional implementation `7776af4`; deployment corrections `e9ae42a`,
  `b2fd3f4`, and `c2f54e9`.

Delivered scope:

- Added atomic exactly-once AI proposal confirmation, cancellation, durable
  failure evidence, cross-tenant isolation, expiry, and UI Confirm/Reject
  controls; grounded generated minutes at claim level against safe transcript
  segments.
- Retired active `financial_entries` probes, resolved reporting through unique
  tenant semantic roles, projected compatibility output from clean metric
  values, surfaced missing required roles, and moved authoritative Control Tower
  variance/status calculations to backend Decimal strings.
- Completed stable pipeline sorting/pagination/archive states, dashboard layout
  announcements, and Roadmap scheduled/unscheduled/invalid/dependency/cycle
  states without changing Initiative Portfolio behavior.
- Updated the consolidated platform-admin guides and architecture/audit records.

Validation:

- Focused backend suite passed `166` tests; the final changed-file slice passed
  `76` tests and the complete meeting-integration file passed `59` tests.
  Ruff lint/format and mypy passed.
- Frontend passed `45` tests across 12 files and its production build passed.
- GitHub Actions run `31305731883` passed backend, frontend, secret scan,
  workflow-spec, and agent-evaluation gates.
- The wider local backend run passed `622` tests with `33` skips; remaining
  errors/failures require unavailable external credentials or are unrelated
  pre-existing harness failures, so it is not represented as a full-suite pass.
- Real deployed API checks returned 11 dashboard initiatives, eight operational
  widgets, 33 milestones, two disjoint stable pipeline pages, and 25 clean-model
  export rows. AI cancel/confirm conflict and Northstar-to-ACME isolation passed;
  exact disposable ledger rows were removed.
- Real Playwright checks passed Operational/Financial dashboards, all four
  operating navigation groups, dashboard resize announcement with cancelled
  unsaved state, 33 Roadmap milestone controls and dependency detail panels,
  pipeline keyboard expansion, and normal-user guide denial. Zero browser page
  errors were observed. The ACME tenant's missing semantic-role warning was
  correctly explicit.

Development deployment:

- Environment: `https://transmuter-dev.ishirock.tech`.
- Applied only to `transmuter_dev`:
  `supabase/migrations/20260531000001_ai_copilot_actions.sql` with SHA-256
  `bcca06c2b479ff20a3b6b8e0f874d1d0f905f7fffb757e774e6fa2152d44a817`.
- Schema job `transmuter-schema-dev-20260809171028` passed. Hostinger Docker
  actions `108504254`, `108505910`, and `108506017` reported success while
  retaining stale private-source images. The documented exact-source fallback
  action `108506352` verified the commit-pinned archive and file checksums,
  rebuilt only `/docker/transmuter-dev`, preserved the environment and volumes,
  and passed public health/OpenAPI validation. The temporary deployment project
  was deleted afterward.

Production validation:

- Not run. Production code and schema remain unchanged. Do not promote without
  an explicit founder instruction.

### 2026-08-09 - Platform Design and Traceability Guide

Status: deployed to development; source, API, UI, security, and real browser
acceptance complete; production pending explicit founder approval

GitHub tracking:

- Feature issue `#513`; stacked PR `#515` based on
  `fix/506-complete-tenant-deletion`.
- Runtime/documentation commit `50add5c`; deployment-bundle corrections
  `4d509a3` and `ad06adc`.
- AI action-ledger schema drift is separated into issue `#514` and was not
  applied as part of this documentation feature.

Delivered scope:

- Published a fourth platform-admin-only guide in a separate **Design**
  collection. It traces business capability → Angular UI → authenticated API →
  service/repository logic → PostgreSQL tables/RLS → integrations, deployment,
  and acceptance impact.
- The reviewed inventory covers 54 feature components, 308 API operations in 26
  routers, 37 services, 19 repositories, 55 canonical migrations, and every
  current/canonical database table.
- Refreshed stale system, dashboard/navigation, SaaS onboarding, AI/Hermes,
  financial, shared-cost, bankable-plan, and runbook architecture documents; an
  architecture-guide audit now classifies living contracts versus historical
  plans.
- The audit found `ai_copilot_actions` declared in a canonical migration and
  used by `AIService` but absent from both deployed schemas. The guide states the
  gap explicitly instead of presenting canonical source and deployed state as
  identical.
- Corrected the legacy VPS fallback so it stages `docs/` required by the API
  image and parses Hostinger dotenv environments as data rather than shell code.

Validation:

- Platform-guide renderer tests passed `7/7`; focused authenticated guide route
  and role tests passed `3/3`; Ruff lint and format checks passed.
- Platform-guide Angular tests passed `2/2`; Angular production build passed.
- Read-only live inventory confirmed 82 development and 78 production base
  tables, with `ai_copilot_actions` absent from both. No schema or tenant data
  was changed.
- Authenticated deployed API validation returned four guides across the
  Administration, Users, and Design collections and rendered the API, database,
  and formula-dependency sections.
- Real Playwright acceptance passed all three scenarios: all four guide pages;
  search, collection filters, deep links, dark theme, and mobile layout; and
  anonymous/tenant-role denial. There were zero page errors and zero HTTP 5xx
  responses. Evidence: `scratch/issue-513/platform-guides-current.json`.

Development deployment:

- Environment: `https://transmuter-dev.ishirock.tech`.
- Hostinger action `108466317` reported success but its build log showed the
  private GitHub clone failed, leaving the prior containers in place.
- The documented VPS-local fallback staged exact commit `ad06adc`, preserved the
  existing dev environment and named/external volumes, built the API/web images,
  and recreated the dev containers. Public health and authenticated API/browser
  checks passed.
- No schema file was applied.

Production validation:

- Not run. Production code and schema remain unchanged and must not be promoted
  without explicit founder instruction.

### 2026-08-09 - Atomic Complete Tenant Deletion

Status: deployed to development; database, API, security, and real browser
acceptance complete; production pending explicit founder approval

GitHub tracking:

- Parent issue `#506`; requirements `#507`; architecture `#508`; Prahari review
  `#509`; Aksha acceptance `#510`; Sthira deployment `#511`.
- Stacked PR `#512` based on `feat/500-platform-admin-guides`.
- Runtime, schema, UI, test, and guide commit: `93ec17d`.

Runtime and schema changes:

- Replaced the stale, sequential platform deletion list with one atomic
  organization aggregate-root deletion in PostgreSQL.
- Migration `20260809000001_atomic_tenant_deletion.sql` gives every true
  tenant-owned base table a direct `tenant_id → organizations(id) ON DELETE
  CASCADE` boundary while preserving the dependency-aware RESTRICT constraints
  used by standalone financial-metric deletion.
- Deletion preview discovers all tenant tables from the live schema and groups
  them for the platform UI. Unknown future tables are surfaced as **Other**.
- Supabase Auth cleanup runs after the database commit and reports a distinct
  incomplete-cleanup state without exposing provider error details or PII.
- The Administration Guide documents deletion scope, exact-slug confirmation,
  transaction semantics, Auth follow-up, and Microsoft/Stripe provider
  boundaries with a worked example.

Validation:

- Focused migration, service, route, and security tests passed `9/9`; Ruff and
  the Angular production build passed.
- The broader API developer suite passed `608` tests; its remaining tests need
  configured real-environment credentials/services and failed or skipped for
  that known harness dependency, not this deletion path.
- An isolated PostgreSQL 15 test reproduced the restrictive formula dependency
  chain, applied the migration, deleted the synthetic tenant, and preserved a
  control tenant.
- The live pre-migration read-only audit found `81` tables with `tenant_id`, `80`
  true tenant tables after excluding global platform price configuration, `57`
  without a direct cascade boundary, and zero orphan tenant rows.
- Real deployed acceptance seeded a new disposable tenant with 10 initiatives
  plus financial, shared-cost, governance, schedule, KPI, risk, action, meeting,
  and dashboard data. The platform UI inventoried all `80` tenant tables (`55`
  non-empty), rejected a wrong confirmation slug, completed deletion with zero
  HTTP 5xx responses, and removed its Auth user.
- Direct post-delete database verification found zero rows for the disposable
  tenant across every tenant table, no organization row, no Auth row, and zero
  tenant tables without the cascade invariant. Both `ishirock` and
  `qa-e2e-20260712-acme-global-manufacturing` remained present.

Development deployment:

- Environment: `https://transmuter-dev.ishirock.tech`.
- Schema applied only to `transmuter_dev`:
  `supabase/migrations/20260809000001_atomic_tenant_deletion.sql`.
- The guarded remote rollout stopped at its private-GitHub raw-source preflight
  before changing runtime state. The documented VPS-local fallback then stopped
  only `transmuter-dev-hostinger`, applied the migration offline, rebuilt the
  exact pushed API/web sources, and recreated API, web, and Hermes containers.
- Public dev validation and exact non-empty source-hash checks passed.

Production validation:

- Not run. Production code and schema remain unchanged and must not be promoted
  without an explicit founder instruction.

### 2026-08-09 - Platform-Administrator-Only User Guides

Status: deployed to development; API, security, build, and browser acceptance complete; production pending explicit founder approval

GitHub tracking:

- Parent issue `#500`; Prahari review `#501`; Aksha acceptance `#502`; Sthira
  deployment `#503`; stacked PR `#504` based on
  `feat/491-tenant-owned-metric-catalog`.
- Hostinger Docker API redeploy regression follow-up: `#505`.
- Runtime implementation commit: `c3589bb`.
- Deployed source-rebuild commit: `168cb61`.

Runtime and documentation changes:

- Removed User Guides from tenant navigation and removed the authenticated
  `/guides` Angular routes.
- Removed the general `/api/guides` API and retained the three consolidated
  guides only under platform-admin-authorized `/platform/guides` UI and API
  routes.
- Rewrote internal guide links to the platform route and preserved direct-link,
  search, category-filter, dark-theme, and mobile behavior.
- Expanded the Administration Guide with Microsoft Entra app registration, the
  exact OAuth callback, the seven exact OAuth/Graph scopes, consent, protected
  runtime variables, organizer connection, invite/transcript validation,
  reconnect/rotation, and troubleshooting steps with an ACME example.

Validation:

- Focused API, authorization, and security tests passed `54/54`; the guide
  renderer/documentation suite passed `6/6`.
- Focused Angular tests passed `17/17`; Ruff, TypeScript, OpenAPI surface checks,
  Docker Compose validation, and the Angular production build passed.
- Deployed Playwright passed the platform guide library, all three rendered
  sources, search/filter/deep-link/theme/mobile behavior, tenant navigation
  removal, direct-route denial, platform API `403`, and removed general API
  `404` scenarios.

Development deployment:

- Environment: `https://transmuter-dev.ishirock.tech`.
- Schema: unchanged; no SQL was applied.
- Hostinger's experimental Docker API accepted actions `108439584`,
  `108439649`, `108439697`, and `108440837` without replacing the existing
  locally tagged source images. The documented VPS-local fallback then staged
  exact commit `168cb61`, rebuilt API/web without cache, and recreated the
  existing dev Compose project while preserving runtime environment, named
  volumes, and the external database.
- API, web, and Hermes containers are healthy and public validation passed.
- Production was not changed.

Production validation:

- Not run. Production remains unchanged and must not be promoted without an
  explicit founder instruction.

### 2026-08-08 - Tenant-Owned Canonical Financial Metric Catalogue

Status: deployed to development; database, API, security, and browser acceptance complete; production pending explicit founder approval

GitHub tracking:

- Parent issue `#491`; stacked PR `#498` based on
  `feat/454-financial-metric-deletion`.
- Runtime and migration commit: `4d48073`.
- Reproducible browser and database acceptance head: `2f78b30`.

Runtime changes:

- New tenants receive the versioned `financial-v2` catalogue exactly once: five
  entered metrics and eight annual formula metrics covering revenue, gross
  profit, COGS, growth, gross-margin rates, and percentage-point change.
- Existing metric IDs and financial history remain unchanged. Prior starter
  rows become tenant-owned `legacy_default` metrics; no legacy formula or value
  is silently reinterpreted.
- `default_catalog`, `legacy_default`, and tenant-created metrics use the same
  dependency-aware deletion, RBAC, exact-key, row-lock, and direct-delete
  protections. Deleting a default does not cause bootstrap to recreate it.
- Formula results preserve Decimal string values and add explicit calculation
  status/reason. Annual percentages use ratios of rolled-up inputs; missing
  inputs, zero denominators, and invalid ranges are not presented as true zero.
- Financial Configuration shows default provenance and exposes Delete for every
  saved tenant metric. Administration and detailed financial guides include the
  corrected catalogue and a worked numerical example.

Validation:

- Focused catalogue, bootstrap, formula, migration, and deletion tests passed
  `22/22`; the broader backend slice passed `73/73`.
- Auth, RLS, identity, and security controls passed `73/73`, with 13
  environment-dependent cases skipped.
- Ruff, TypeScript, Angular production build, diff checks, and graphify refresh
  passed.
- Real rollback-only PostgreSQL acceptance verified default deletion,
  confirmation enforcement, tenant isolation, dependency cleanup disclosure,
  direct-delete rejection, atomic first installation, repeated-install no-op,
  and non-resurrection after deletion with no persistent test data.
- Real authenticated API acceptance passed formula-blocked deletion followed by
  dependency removal and permanent deletion.
- Both deployed Playwright Financial Configuration scenarios passed. A
  reversible `acceptance-fixture` default metric showed the provenance badge,
  explanation, and Delete action, then was deleted through the authenticated
  API and confirmed absent.

Development deployment:

- Environment: `https://transmuter-dev.ishirock.tech`.
- Schema: `transmuter_dev`.
- Migration/schema job: `transmuter-schema-dev-20260808223130`.
- Hostinger application action: `108381706` from runtime commit `4d48073`.
- Public validation passed. Production was not changed.

Schema SQL applied to development:

- `supabase/migrations/20260808000004_tenant_owned_financial_metric_catalog.sql`

Schema SQL required for production if explicitly promoted later:

- `supabase/migrations/20260808000004_tenant_owned_financial_metric_catalog.sql`

Production validation:

- Not run. Production remains unchanged and must not be promoted without an
  explicit founder instruction.

### 2026-08-08 - Dependency-Aware Financial Metric Deletion

Status: deployed to development; real database, API, and browser acceptance complete; production pending explicit founder approval

GitHub tracking:

- Parent issue `#454`; stacked PR `#490` based on
  `feat/482-operations-navigation`.
- Runtime implementation commit: `da27710`.
- Re-runnable migration correction: `fd3ed3f`.
- Final deployed application/accessibility commit: `1991116`.
- Rollback-only database acceptance commit: `0f1ce7a`.

Runtime changes:

- Added dependency-impact preview and confirmed deletion endpoints for saved
  custom financial metric definitions.
- Normalized formula inputs, value-bridge membership, legacy initiative
  selections, and compatibility configuration to tenant-owned metric IDs.
- Changed surviving initiative, formula, bridge, and shared-cost references to
  metric-side `RESTRICT`; tenant annual baselines remain disclosed cascade
  cleanup.
- Removed tenant control of `is_system` and added database protection for
  system classification and direct authenticated deletion.
- Added the Admin dependency-ledger dialog, Hide alternative, exact-key
  confirmation, responsive layout, focus containment, scroll locking, and
  visible disabled state.
- Updated the canonical financial architecture, consolidated Administration
  Guide, and detailed financial configuration reference with worked examples.

Local validation:

- `66` focused financial service, formula, bridge, portfolio, and migration
  tests passed.
- `46` security tests passed, including tenant teardown dependency order.
- Angular TypeScript and template compilation passed.
- Angular production build passed.
- The focused OpenAPI check confirmed both metric deletion routes are
  registered.

Development deployment:

- Environment: `https://transmuter-dev.ishirock.tech`.
- Schema: `transmuter_dev`.
- Schema/application action: `108367914` from commit `fd3ed3f`.
- Final application action: `108368538` from commit `1991116`.
- Public `/health` and `/api/health` validation passed after the final container
  became active.
- Real API acceptance passed with a disposable input metric and formula metric:
  formula dependency preview, structured blocked `409`, confirmed formula
  deletion, refreshed safe impact, confirmed target deletion, and persistent
  `404` after removal.
- Rollback-only real PostgreSQL acceptance passed through the Hostinger schema
  job. It verified direct authenticated delete rejection, system-metric
  protection, cross-tenant non-disclosure, disclosed tenant-baseline cleanup,
  and successful confirmed RPC deletion with no persistent test rows.
- Both external Playwright scenarios passed against the public development
  Angular app and real API with deterministic cleanup, desktop/mobile evidence,
  background scroll lock, visible disabled confirmation, no page errors, and no
  observed server `5xx` responses.

Operational notes:

- The first schema-job retry exposed a re-application failure on an already
  named foreign key. The failed retry transaction rolled back; commit `fd3ed3f`
  made every renamed metric constraint explicitly drop-and-recreate safe, and
  the next migration run passed its PostgreSQL catalog gate.
- The first browser attempt after action `108368538` reached the old container
  during the control-plane handover. Public health was revalidated after the
  action settled and the exact deployed suite then passed.

Schema SQL applied to development:

- `supabase/migrations/20260808000003_financial_metric_deletion.sql`

Schema SQL required for production if explicitly promoted later:

- `supabase/migrations/20260808000003_financial_metric_deletion.sql`

Production validation:

- Not run. Production remains unchanged and must not be promoted without an
  explicit founder instruction.

### 2026-08-08 - Operating Navigation Split

Status: deployed to development; authenticated API and component acceptance complete; browser acceptance pending

GitHub tracking:

- Issue `#482`, draft stacked PR `#483`.
- Deployed application commit: `be8d1d1cbab9f950248153b9c5d4b5235b1711b0`.
- Final combined dev validation commit:
  `ee66a1baf449eebca24a2f068fa945fdf634f153`.
- PR base: `feat/473-roadmap-gantt`, preserving the dashboard and Roadmap
  improvements already deployed to development.

Runtime changes:

- Replace the mixed Operations dropdown with **Transformation Management**,
  **Financial Operations**, and **Governance & Cadence**.
- Move Initiative Pipeline into Transformation Management.
- Remove duplicate Dependencies and Benefit Validation destinations; their
  canonical workflows remain Roadmap & Milestones and Benefits Register.
- Preserve tenant/role-filtered configurable financial entries and legacy
  `operations` API compatibility.

Schema:

- Applied `supabase/migrations/20260808000002_operations_navigation_groups.sql`
  to `transmuter_dev` through Hostinger schema job
  `transmuter-schema-dev-20260808170448`.
- Production requires the same migration before application promotion.

Dev deployment and acceptance:

- Environment: `https://transmuter-dev.ishirock.tech`.
- Hostinger deployment action `108336503` reached terminal state `success`.
- Final combined Hostinger deployment action `108338490` reached terminal state
  `success` and rebuilt the dev API and web images from `ee66a1b`.
- Public `/health` and `/api/health` validation passed.
- The public deployed main bundle contains all three new top-level menu labels.
- Local verification: Ruff and TypeScript passed; dashboard configuration tests
  passed `3/3`; Angular passed `45/45` tests across 12 files; production build
  passed without warnings.
- Final combined verification passed Ruff, Ruff formatting, mypy, `13/13`
  focused backend tests, `13/13` Angular component tests, TypeScript, and the
  Angular production build.
- Real authenticated dev API acceptance confirmed all five configurable
  Financial Operations destinations use `financial_operations`; the temporary
  dashboard-layout and Roadmap fixtures were reset/removed successfully.
- Authenticated browser acceptance remains open because no in-app or Chrome
  browser backend is attached to the current execution environment. The saved
  deterministic transformation-office credential is valid and returned
  `/auth/me` HTTP `200`.

Production promotion:

- Not requested.

### 2026-08-08 - Dependency-aware Roadmap Explorer Gantt

Status: deployed to development; authenticated API acceptance complete; browser acceptance pending

GitHub tracking:

- Parent issue `#473`, acceptance issue `#478`, deploy-readiness issue `#479`,
  draft stacked PR `#480`.
- Deployed application commit: `714cc73fde985a51a5718e3536973d879aea1296`.
- Final combined dev validation commit:
  `ee66a1baf449eebca24a2f068fa945fdf634f153`.
- Initial Gantt application commit: `0f61ecba7b2eaac16a477b9837f44250771c5939`.
- PR base: `feat/462-dashboard-improvements`; production promotion therefore
  also depends on completing the dashboard reorganization release.

Runtime changes:

- Replace the completion-dot roadmap with a read-only, full-range portfolio
  Gantt grouped by workstream and initiative.
- Show planned milestone spans, completion diamonds, typed FS/SS/FF/SF
  dependencies, lead/lag, zoom controls, fit-to-range, filtering, mobile
  chronology, and dependency-chain tracing.
- Add a bulk tenant-scoped portfolio roadmap API and deterministic dependency
  fixtures while retaining milestone and dependency editing in Operations.
- Replace the initial DHTMLX adapter after its unavailable `addMarker()` method
  caused initialization to stop before milestones or click handlers rendered.
  The corrected Angular/SVG timeline follows the ApexGantt range-bar visual
  pattern without introducing its commercial/OEM licensing obligation.
- Make both milestone register rows and timeline bars selectable, and deep-link
  **Open milestone details** to the matching expanded initiative milestone.

Schema:

- Applied `supabase/migrations/20260808000001_roadmap_gantt.sql` to
  `transmuter_dev` through Hostinger schema job
  `transmuter-schema-dev-20260808154647`.
- Production requires the same migration before application promotion.

Dev deployment and acceptance:

- Environment: `https://transmuter-dev.ishirock.tech`.
- Initial Hostinger deployment action `108325741` reached terminal state
  `success`; regression-fix action `108333564` also reached `success`.
- Final combined Hostinger deployment action `108338490` reached terminal state
  `success`.
- Public `/health` and `/api/health` validation passed.
- Local verification before the initial deploy: Ruff, `3/3` focused backend
  tests, `43/43` frontend tests, Angular compilation, and the production build
  passed. Regression-fix verification added the failing renderer test, then
  passed `44/44` frontend tests and an Angular production build without
  warnings. The roadmap lazy chunk reduced from about 690 kB to 38.53 kB.
- Real authenticated dev API acceptance used the deterministic ACME fixture,
  loaded the seeded 33-milestone portfolio, created two dated temporary
  milestone rows and one `finish_to_start` dependency with a five-day lag,
  confirmed the Roadmap response returned the exact source, target, type, lag,
  and full `2026-01-01` to `2028-12-31` range, then removed both temporary
  milestones. The final portfolio returned to 33 milestones and zero
  dependencies.
- Browser acceptance remains open because no in-app or Chrome browser backend
  is attached to the current execution environment. The ignored fixture
  credential is valid; no credential was reset or exposed.

Production promotion:

- Not requested.

### 2026-08-08 - Dashboard And Operations Reorganization

Status: deployed to development; authenticated API validation complete; browser acceptance pending

GitHub tracking:

- Parent issue `#462`, deploy-readiness issue `#470`, draft PR `#472`.
- Deployed application commit: `9ad7caf013dbe817a90dd428d4a19bc9e17c1ac4`.
- Baseline release before implementation: `v1.2.0` at
  `37f09dac88262478ec20217ee60a7abc052e0c38`.

Runtime changes:

- Consolidate Dashboard navigation to Operational Dashboard, Financial
  Dashboard, and the unchanged Initiative Portfolio.
- Move delivery, financial-entry, validation, approval, lock, allocation, and
  maintenance workflows into Operations.
- Add constrained dashboard drag/reorder, keyboard movement, preset resizing,
  optional-widget visibility, personal layouts, and tenant role defaults.
- Consolidate the published guide catalogue from 16 overlapping sources to
  Administration, User Operations, and Dashboard & Reporting guides and expose
  them to authenticated tenant users.

Schema:

- Applied `supabase/migrations/20260808000001_dashboard_operations_and_layouts.sql`
  to `transmuter_dev` through Hostinger schema job
  `transmuter-schema-dev-20260808151256`.
- Production requires the same migration before application promotion.

Dev deployment and acceptance:

- Environment: `https://transmuter-dev.ishirock.tech`.
- Hostinger deployment action `108319254` reached terminal state `success`.
- Final combined dev validation commit
  `ee66a1baf449eebca24a2f068fa945fdf634f153` was deployed by Hostinger action
  `108338490`, which reached terminal state `success`.
- API, web, and Hermes containers report `running`.
- Public `/health` and `/api/health` validation passed.
- Real authenticated API validation confirmed exactly three Dashboard entries,
  all five financial Operations destinations, eight Operational widgets,
  personal-layout save and reset (`system → personal → system`), Operational
  summary availability, Financial Dashboard response, and the three canonical
  guide slugs.
- A real viewer could read all three guides and received HTTP `403` when trying
  to publish a tenant role-default layout.
- Local verification before deploy: Angular production build, `43/43` frontend
  tests, Ruff, and `18/18` focused backend tests passed.
- Post-deploy authenticated API acceptance confirmed the three canonical guide
  slugs render sanitized HTML and both eight-widget layouts persist a personal
  size change across reload before reset restores the inherited layout.
- Browser acceptance remains pending because the execution environment exposed
  no in-app or Chrome browser backend. No production deployment was performed.

Production promotion:

- Not requested.

### 2026-08-08 - Portfolio Target Bridge And Bankable Waterline Guide

Status: promoted to production and browser-verified

GitHub tracking:

- Portfolio target/dashboard issue `#455`, PR `#456`.
- Bankable plan and waterline guide issue `#457`, PRs `#458` and `#459`.
- Release-manifest PR `#460`.
- Final reviewed application content commit:
  `d1451e54917a162d520883dcc1dcde88744184a9`.
- Production promotion commit: `d4a208d07f58ba869b6fd91a8f723dbedd09aa9c`.

Runtime changes:

- Add prominent FY2028 absolute Target Revenue (`$24.000M`) and Target Gross
  Margin (`$14.432M`) cards to Financial Overview without adding cost savings
  to gross margin.
- Publish the platform-admin ACME dashboard/reporting guide with definitions and
  worked examples for working forecasts, immutable bankable-plan versions,
  governed rebaselines, locked net run-rate waterlines, and benefit realization.
- Reconcile ACME cumulative gross locked benefits (`$13.802M`) less recurring
  plan cost (`$1.200M`) to the locked net waterline (`$12.602M`).
- Explain that Executive Dashboard L1-L3 below-waterline values are dynamic
  pipeline context and must not be added to the immutable locked commitment.

Schema:

- No schema or data SQL is required for dev or production.

Dev deployment and acceptance:

- Environment: `https://transmuter-dev.ishirock.tech`.
- Schema: `transmuter_dev`.
- Final Hostinger deployment action: `108273603`; terminal state `success`.
- Public `/health` and `/api/health` validation passed.
- Real dev dashboard API reconciled the five ACME workstream locks to
  `12601999.9992` locked net run-rate, `7197199.9990` net actual, and
  `-5404800.0002` variance.
- External Playwright confirmed the rendered `$12.6M` / `$7.2M` / `-$5.4M`
  executive cards and the platform-admin published guide content, including
  ENT-005 bankable version 2 and the gross-to-net reconciliation.
- The browser run recorded zero page errors and observed HTTP 5xx responses.
- PR CI passed backend, frontend, secret scan, workflow validation, and agent
  evaluation gates.

Production promotion:

- Explicit founder instruction received on `2026-08-08`.
- Schema SQL: none.
- Hostinger production action `108273679` reached terminal state `success` and
  deployed exact commit `d4a208d07f58ba869b6fd91a8f723dbedd09aa9c`.
- Public `https://transmuter.ishirock.tech/health` and `/api/health` validation
  passed after deployment.
- External Playwright signed in as the real platform administrator, opened the
  protected ACME dashboard/reporting guide, and verified the working-forecast,
  bankable-plan, ENT-005 rebaseline, `$13.802M` gross benefit, `$12.602M` net
  waterline, `$7.197M` net actual, and dynamic-pipeline explanations.
- The production browser run recorded zero page errors and observed HTTP 5xx
  responses. It was read-only and made no tenant-data changes.

### 2026-08-05 - User-Guide Revalidation And Browser Runbook

Status: deployed to development and acceptance complete; production not requested

GitHub tracking:

- Guide validation issue `#447`.
- Credential-remediation issue `#448`.
- Dashboard-configuration 500 issue `#449`.
- Pull request `#450`; deployed candidate commit `7238926`; Hostinger action
  `107819009`.
- Claim-level meeting-minutes hardening follow-up `#451`.

Runtime changes:

- Publish a fifteenth platform-admin guide containing the reproducible real-API
  and external Playwright validation runbook, local credential aliases, safety
  boundaries, evidence locations, and Microsoft transcript HITL procedure.
- Refresh every published guide review date; bring the canonical ACME guide up
  to date for global search, centralized Microsoft credentials, transcript
  modal behavior, Portfolio Assistant/Hermes, and platform-admin guide access.
- Reconcile stale ACME target-year figures and mark historical Ishirock and
  financial walkthroughs with explicit validation boundaries.
- Prevent platform-admin startup from calling tenant dashboard configuration by
  recognizing the signed platform role before profile load; fail closed with
  HTTP 403 if a platform admin directly requests that tenant-only endpoint.
- Replace committed synthetic passwords with ignored mode-`0600`
  `credentials.json` aliases and rotate the active synthetic accounts without
  changing their IDs or metadata.

Schema:

- No schema SQL is required.

Acceptance evidence:

- Local backend guide/dashboard regressions: `5 passed`.
- Local Angular unit suite: `38 passed`; production build, TypeScript, Ruff,
  mypy, Playwright syntax, and four-suite discovery passed.
- Five-tenant real API matrix: 50 authenticated users, 2,635 requests, 55
  isolation denials, and deterministic cleanup across five tenants.
- External Playwright against deployed commit `7238926`: platform-admin guides
  `7/7`, configured ACME `20/20`, Meetings V4 `16/16`, and disposable fresh
  tenant `8/8`. All suites recorded zero page errors and HTTP 5xx responses;
  Meetings recorded zero Teams writes. Temporary ACME records, meeting series,
  and the disposable tenant were removed successfully.
- The browser run exposed a generic-word agenda-context collision. The final
  fix evaluates evidence per sentence, requires meaningful multi-term topic
  coverage, and excludes explicit negative agenda directives. The meeting
  service suite passed `32/32`; Vastu and Prahari approved the final boundary.
- Evidence paths are defined in the published validation runbook and remain
  gitignored below `scratch/`.

Production promotion:

- Not requested for this validation batch.

### 2026-08-04 - Platform Administrator User Guides

Status: promoted to production and browser-verified

GitHub tracking:

- Feature issue `#439`, PR `#440`, squash-merge commit `23f69a6`.

Runtime changes:

- Add a post-login **User Guides** menu and lazy-loaded guide library for platform
  administrators.
- Publish all 14 maintained onboarding, demo, financial, Ishirock, operations,
  and reference guides from their canonical repository Markdown sources.
- Render headings, tables, lists, code blocks, callouts, and cross-guide links;
  provide collection filters and full-library search.
- Protect both guide API endpoints and Angular routes with the `platform_admin`
  role. Guide source files are packaged in the API image and are not public web
  assets.
- Refresh the canonical onboarding and ACME demo guidance for the centralized
  tenant Microsoft 365 organizer and current transcript-sync feedback, and
  correct stale PMO route references in the Ishirock guide.

Dev deployment and acceptance:

- Environment: `https://transmuter-dev.ishirock.tech`.
- Schema: `transmuter_dev`; no schema SQL was required or applied.
- Final deployed PR head: `5590c3c`.
- Hostinger action: `107587516`, terminal success.
- Frontend suite passed 37 tests; Angular production build passed. Focused Ruff,
  formatting, mypy, four guide-service tests, and two platform guide route/RBAC
  tests passed. PR CI, secret scan, agent/workflow validation, and Agent eval
  passed.
- Prahari approved the fixed source manifest, path containment, disabled raw
  Markdown HTML, API role enforcement, Angular route guard, and absence of
  credentials in guide content.
- Standalone Playwright against the real dev Angular app/API passed in 4.8
  seconds. Platform admin opened all 14 guides; onboarding and ACME content,
  search, tables, and mobile layout passed. Tenant admin saw no User Guides menu,
  received HTTP 403 from the API, and was redirected from the guide route to
  Dashboard. Zero page errors and observed 5xx responses occurred.

Production promotion:

- Explicit founder instruction to publish the guides was received in the working
  thread.
- No schema SQL was required or applied.
- Hostinger production action `107588369` reached terminal `success` and
  deployed exact merged release commit
  `ca1b5c0f3b2e230d0ded7e921b0cdfd5badcb5d6`.
- Public `/health` and `/api/health` validation passed after deployment.
- Standalone Playwright production acceptance passed in 5.9 seconds. Platform
  admin saw the User Guides menu, opened all 14 sources, searched and opened the
  canonical ACME guide, and passed the 390-pixel mobile-width check. Tenant admin
  saw no menu, received HTTP 403 from the guide API, and was redirected from the
  guide route to Dashboard. Zero page errors and observed 5xx responses occurred.

### 2026-08-04 - Microsoft Transcript Sync Feedback And Graph Policy Handling

Status: promoted to production and browser-verified

GitHub tracking:

- Microsoft Teams parent: issue `#220`.
- Transcript sync bug: issue `#435`, PR `#436`, squash-merge commit
  `db024a9`.
- Dependency security gate: issue `#437`, included in PR `#436`.

Runtime changes:

- Keep Microsoft transcript sync success, pending, and error feedback inside the
  Import Transcript dialog; successful sync fills the transcript text area and
  leaves the dialog open for review.
- Retry Microsoft Graph `SpeakerAttributionNotAllowed` responses using the
  unattributed transcript text media type.
- Preserve valid OAuth credentials when Microsoft reports the tenant transcript
  policy `GraphAccessToTranscriptsDisabled`; generic 401/403 responses remain
  fail-closed and require reconnection.
- Update `aiohttp` to 3.14.3 and `cryptography` to 50.0.0 for the August 2026
  security advisories.

Dev deployment and acceptance:

- Environment: `https://transmuter-dev.ishirock.tech`.
- Schema: `transmuter_dev`; no schema SQL was required or applied.
- Deployed PR head: `26837b2`.
- Hostinger action: `107576144`, terminal success.
- Focused backend provider/meeting/integration suite passed 111 tests; focused
  frontend suite passed 33 tests; Ruff, formatting, mypy, Angular production
  build, dependency audit, GitHub CI, secret scan, and agent eval passed.
- Standalone Playwright against the real dev Angular app and API passed. A
  deterministic temporary meeting/session confirmed the sync detail rendered
  inside the dialog, the dialog remained open, Cancel did not leak the detail
  onto the meeting page, and no page errors or 5xx responses occurred. The
  temporary meeting was deleted in cleanup.
- Prahari review confirmed exact Graph policy-code handling, no token/transcript
  body/PII logging, retained generic 401/403 credential invalidation, and a clean
  dependency audit.

Production promotion:

- Explicit founder approval was received in the working thread.
- No schema SQL was required or applied.
- Hostinger production action `107576425` reached terminal `success` and deployed
  exact squash-merge commit `db024a9152a90997c343ca4799092c166cbf7aa1`.
- Public `/health` and `/api/health` validation passed after deployment.
- Standalone Playwright production acceptance passed in 4.7 seconds against the
  existing Ishirock `Transmuter Daily` session. Microsoft sync returned HTTP 200
  with its unavailable/reconnection detail inside the Import Transcript dialog;
  the dialog remained open, Cancel removed the detail without leaking it to the
  meeting page, and zero page errors or observed 5xx responses occurred.
- The Ishirock organizer connection still requires an administrator to reconnect
  Microsoft 365 because the prior generic Graph 403 had already cleared the saved
  refresh credential before this fix was deployed.

### 2026-08-03 - Centralized Tenant Microsoft 365 Organizer

Status: promoted to production and browser-verified

GitHub tracking:

- Microsoft Teams parent: issue `#220`.
- Central organizer feature: issue `#431`, PR `#432`, squash-merge commit
  `63c9a68`.

Dev deployment:

- Environment: `https://transmuter-dev.ishirock.tech`.
- Schema: `transmuter_dev`.
- Deployed application commit: `53a47bf` (the reviewed PR head whose runtime
  content was squash-merged as `63c9a68`).
- Hostinger action: `107531592`, terminal success.
- Applied migration:
  `supabase/migrations/20260803000001_tenant_microsoft_organizer.sql`.
- Schema job: `transmuter-schema-dev-20260803203834`.

Acceptance evidence:

- Focused backend suite passed 202 tests; Ruff, mypy, Angular template/type
  compilation, and the production frontend build passed.
- PR CI run `30813789087` passed backend, frontend, agent/workflow validation,
  secret scan, Agent eval, and policy gates.
- Real dev API checks confirmed the provider is configured, no token fields are
  exposed, `tenant_admin` and `transformation_office` can start organizer OAuth,
  and `pmo_lead` is denied.
- One standalone Playwright worker against the deployed Angular app and real API
  passed in 12.9 seconds. It verified tenant-admin-only Microsoft administration,
  central organizer messaging in meeting and live-session dialogs, disabled
  invitation writes while disconnected, zero page errors and observed 5xx
  responses, and deterministic cleanup of the temporary meeting.
- Microsoft consent was not completed and no Teams event was written. The tenant
  remains fail-closed until an administrator authorizes the organizer.

Production promotion:

- Explicit founder approval received on 2026-08-03.
- Applied schema SQL:
  `supabase/migrations/20260803000001_tenant_microsoft_organizer.sql`.
- The initial schema job `transmuter-schema-prod-20260803231337` used the saved
  application database role and failed safely before deployment because that role
  does not own `integration_connections`; the transaction made no schema change.
- The unchanged migration was then applied successfully through the internal
  `supabase_admin` schema-owner connection in schema job
  `transmuter-schema-prod-20260803232205`.
- Hostinger production action `107546763` reached terminal `success` and deployed
  exact reviewed commit `c3e0452792e2bc69ee97609e6a731a174fbec433`.
- Public `/health` and `/api/health` passed after deployment.
- Standalone Playwright production acceptance passed in 3.1 seconds. It verified
  authenticated Admin → Microsoft 365 organizer administration, visible
  Connect/Reconnect control, no token input fields, the Meetings route, zero page
  errors, and zero observed 5xx responses. It performed no consent or data writes.
- A broader legacy read-only route sweep independently reached the deployed Admin
  page and confirmed the Microsoft 365 tab in the accessibility tree, but timed
  out on an unrelated empty Benefit Tracking render before completing. No 5xx was
  observed in the successful release-specific acceptance run.

### 2026-07-25 - Meetings V4 Correctness And Professional AI Minutes

Status: promoted to production and browser-verified

GitHub tracking:

- Meetings feature: issue `#425`, PR `#426`, squash-merge commit `274c5a3`.
- Dependency security gate: issue `#427`, PR `#428`, squash-merge commit
  `10aa857`.

Dev deployment:

- Environment: `https://transmuter-dev.ishirock.tech`.
- Schema: `transmuter_dev`.
- Browser-tested application commit: `93c21f4`; final PR head `380e873`
  contains formatting-only changes plus audited mainline dependencies.
- Hostinger action: `105803657`.
- Applied migration:
  `supabase/migrations/20260724000001_meeting_session_lifecycle.sql`.
- Schema job: `transmuter-schema-dev-20260724162708`.

Acceptance evidence:

- Real authenticated API acceptance passed for weekly series creation, default
  agenda and attendee propagation, meeting/session initiative links,
  linked-initiative-only agenda suggestions, lifecycle transitions, notes,
  transcript import, captured actions and decisions, professional minutes,
  completion protection, cancellation, and active-list removal.
- One uninterrupted headed Playwright Chromium run against the real Angular
  app and real dev API passed in 44.2 seconds. It repeated the complete series
  and session workflow, generated and persisted professional AI minutes,
  confirmed cancellation navigated to `/meetings`, and removed the temporary
  series through Admin cleanup.
- The browser run observed zero Teams writes, page errors, or 5xx responses.
- Generated minutes used transcript, inline notes, agenda evidence, decisions,
  and actions; excluded an undiscussed budget topic from the executive summary;
  and avoided legacy placeholder prose.
- Focused meeting tests: 28 passed. Final PR CI passed backend, frontend,
  dependency audits, specs, secret scan, Agent eval, and policy checks.
- Dependency PR `#428` and merged-main run `30114759910` passed all CI gates.

Production promotion:

- Final release-manifest merge commit `5ef6149` passed merged-main CI run
  `30115422887`, including backend, frontend, dependency audit, specs, secret
  scan, Agent eval, and policy gates.
- Applied schema SQL:
  `supabase/migrations/20260724000001_meeting_session_lifecycle.sql`.
- The first local-env attempt failed before SQL execution because its saved
  database password was stale. The saved production application connection
  then authenticated but failed safely before SQL execution because it was not
  the table owner. The unchanged transactional migration was applied
  successfully through the internal `supabase_admin` schema-owner connection
  in schema job `transmuter-schema-prod-20260725022018`.
- Hostinger production deploy action `105890260` reached terminal `success` and
  recreated `transmuter-hostinger` from exact commit `5ef6149`.
- Public `/health` and `/api/health` passed after deployment.
- External headed Playwright Chromium production acceptance passed in one
  worker in 22.2 seconds. Authenticated Dashboard, Pipeline, Financials,
  Benefit Tracking, Shared Costs, Meetings, Admin, Profile, and Platform
  Control rendered read-only with zero page errors and zero observed 5xx
  responses.
- No production meeting data, Teams invite, Teams event, or organizer consent
  was created. The complete native meeting mutation workflow was performed and
  cleaned up on dev before promotion.

### 2026-07-16 - Five-Tenant Launch Readiness And Browser Acceptance

Status: promoted to production and verified on 2026-07-16

GitHub tracking:

- Integration PR: `#416`, squash-merge commit `4860a8a`, full-sweep commit
  `1f3330b`, artifact follow-up commit `5cbabe5`, initiative-baseline/ACME-guide
  runtime commit `1c5f184`, and final dev runtime commit `e5a769d`.
- Release findings: `#401`, `#403`-`#412`, `#414`, and `#417`-`#419`.
- Invite/password acceptance: `#216`.
- Admin bulk-meeting cleanup: `#224`.
- Parent acceptance: `#399`; browser execution: `#413`; initiative annual
  baseline UI: `#420`; fresh-tenant setup acceptance: `#421`; sequential
  strategic-parameter persistence: `#422`.
- External Microsoft Graph gates: `#220`, `#389`, and `#390`.
- Post-promotion credential-rotation follow-up: `#423`.

Dev deployment:

- Environment: `https://transmuter-dev.ishirock.tech`.
- Schema: `transmuter_dev`.
- Deployed commit: `e5a769d` (`1f3330b` was the uninterrupted five-tenant
  browser-sweep runtime and `1c5f184` the configured ACME runtime).
- Hostinger action: `104365210`, successful on `2026-07-15`; configured ACME
  action `104346054` succeeded at `2026-07-15T12:41:26Z`; artifact action
  `104308750` succeeded at `2026-07-15T09:50:16Z`; full-sweep action
  `104300670` succeeded at `2026-07-15T08:55:20Z`.
- Dev already has the two migrations required by the production rollout:
  `supabase/migrations/20260711000002_harden_microsoft_graph_oauth.sql` and
  `supabase/migrations/20260715000001_meeting_artifact_session_agenda.sql`.
- Production project, schema, data, configuration, and consent were untouched.

Acceptance evidence:

- Focused backend: 87 passing fiscal, portfolio, benefit-ledger, operating-RBAC,
  and pipeline-control tests; Ruff format/check and mypy passed.
- Frontend: 31/31 unit tests and Angular production build passed.
- Real mutable API run: 2,635 requests, 50 authenticated users, 55 isolation
  denials across five tenants.
- External headed Google Chrome: one process/worker, 29 routes per tenant,
  desktop/mobile and dark mode, USD/SGD/GBP/EUR/AUD, January/April/July fiscal
  starts, error/retry probes, viewer RBAC, and zero unexplained 5xx/page errors.
- People: real delivered Resend setup link, account activation, temporary
  password forced-change, fixture password restoration, invite list/resend/
  revoke, and guarded cleanup.
- Meetings: weekly Saturday series, `ENT-005` agenda, notes autosave, agenda-
  linked decision, AI minutes generation/edit/save/reload, completion, and a
  two-series Admin cleanup.
- Dedicated ACME guide acceptance on `1c5f184`: all 20 named scenarios passed
  in one external headed Chromium session in 2.0 minutes with zero page errors
  or observed 5xx responses. It covered a fresh HITL initiative, persisted
  annual baseline, benefit line, twelve monthly cost rows, Saturday meeting
  with agenda-linked decision and risk, and browser cleanup back to ten
  initiatives with no temporary meeting.
- Fresh-tenant setup-guide acceptance on deployed `e5a769d`: one external
  headed Chromium worker completed Stripe sandbox provisioning, first login,
  master data, five gates, ten people, ten guided initiatives, a representative
  value/delivery/governance case, four reconciled Shared Costs runs, 21 current
  routes, board-pack export, and exact-slug Platform cleanup in 4.1 minutes.
  It reported no browser page errors or observed server errors and used no API
  or database mutation shortcuts.
- The same run exposed the Admin strategic-parameter save race tracked in
  `#422`; the fix was deployed at `e5a769d` and browser-retested through route
  reload and initiative authoring.
- Dedicated headed controls: risk/KPI filter and create navigation, matrix
  contributor drilldown, and Benefit Tracking bankable-plan navigation passed.
- Headed artifact acceptance downloaded authenticated pipeline CSV, board-pack,
  initiative, blank-template, and financial workbooks; previewed the blank
  initiative import; enforced the financial lock; and exercised benefit-ledger
  import validation with zero fixture mutations.
- Final deterministic reseed restored zero meetings/sessions/agendas/actions/
  invites. Manifest SHA-256 remained
  `3ef52dd7015ee7c8953ccf7893e8d62b03a8fe9fa6588e3ab95707098cf58a50`.
- Final read-only API run: 2,450 requests, 50 users, 55 isolation denials.

Production promotion:

- Final-head CI run `29428043985` passed backend, frontend, specs, secret scan,
  Agent eval, and policy checks on documentation head `917001f`.
- PR `#416` was squash-merged as `4860a8a`. Post-merge `main` CI run
  `29461257033` passed backend, frontend, specs, secret scan, Agent eval, and
  policy gates.
- Both production project aliases were stopped and verified offline. The first
  schema job failed safely before any change because the configured `postgres`
  login did not own the application tables; production remained stopped.
  Catalog inspection identified the owner as `supabase_admin`, and the same
  unchanged migrations were then applied successfully as owner in order:
  `supabase/migrations/20260711000002_harden_microsoft_graph_oauth.sql`, then
  `supabase/migrations/20260715000001_meeting_artifact_session_agenda.sql`.
- Successful schema jobs were
  `transmuter-schema-prod-20260716083855` and
  `transmuter-schema-prod-20260716083913`. Stop action `104397959` and deploy
  action `104398414` completed successfully.
- Production was recreated from exact merge `4860a8a`. Saved Graph scopes were
  corrected to the reviewed seven-scope set by action `104398440`; Graph
  remained disconnected and no organizer consent was created or refreshed.
- Public `/health`, `/api/health`, Supabase Auth, and Supabase REST validation
  passed. Non-PII catalog proof confirmed owner role `supabase_admin`, schema
  `transmuter`, the meeting agenda-artifact column, all ten Graph context
  columns, one historical Graph connection, and zero pending OAuth states.
- External headed Chromium production acceptance passed in one worker in
  20.6 seconds after the final restart. Tenant Dashboard, Pipeline,
  Financials, Benefit Tracking, Shared Costs, Meetings, Admin, and Profile plus
  the separate Platform login rendered read-only with zero page errors and zero
  observed 5xx responses.
- During owner diagnosis a database credential appeared in private command
  output. Issue `#423` was opened immediately. Both privileged database roles
  and the compose-managed Supabase service roles were rotated; saved Supabase,
  dev, and production references were updated by actions `104399236`,
  `104399485`, and `104399490`. The internal-role completion action was
  `104399732`. No credential value is stored in this manifest or the repository.
- The Supabase compose source is now pinned at
  `infra/hostinger/supabase-aethos-compose.yml` with variable references only.
  Post-rotation Supabase Auth/REST, dev, production, and repeated headed-browser
  validation all passed.
- Microsoft Graph callback-registration evidence, fresh organizer consent,
  live invite/join-link refresh, and transcript acceptance remain external
  follow-ups under `#220`, `#389`, and `#390`; they do not authorize weakening
  the disconnected fail-closed behavior.

### 2026-07-11 - Microsoft Graph OAuth Environment Isolation

Status: deployed and API-verified in dev; production pending explicit approval

GitHub tracking:
- Isolation bug: `#389`.
- Main implementation: PR `#394`, merge commit `8da8bee`.
- Offline rollout incident fix: PR `#395`, merge commit `7c60fbc`.
- Vastu and Prahari approved both the OAuth boundary and the final locked
  offline rollout; both PRs passed backend, frontend, specs, secret scan, and
  Agent eval CI gates.

Runtime changes:
- Bound Microsoft Graph tokens and OAuth state to the deployment environment,
  schema, Entra tenant, client, callback, encryption key, scopes, actor, and
  generation counters.
- Added tenant-specific OIDC discovery/JWKS validation, PKCE S256, nonce,
  single-use database state, refresh compare-and-swap, and account/scope checks.
- Suppressed callback request bodies, query data, cookies, and access logs from
  application and proxy observability.
- Added a same-SHA offline migration path that stops canonical writers, rejects
  ambient routing/control overrides, reads saved Hostinger dotenv as data, uses
  the canonical saved runtime environment, and requires schema-job cleanup.

Dev deployment:
- Environment: `https://transmuter-dev.ishirock.tech`
- Schema: `transmuter_dev`
- Deployed commit: `7c60fbc`.
- Applied offline SQL:
  `supabase/migrations/20260711000002_harden_microsoft_graph_oauth.sql`.
- The first attempt stopped dev with action `103646379`, but the old schema
  runner sourced Hostinger dotenv and skipped SQL after an unquoted display-name
  email parse error. Dev was contained offline with action `103647000`; no
  production project, schema, consent, or credential was touched.
- The reviewed rerun emitted the schema success marker, deleted the temporary
  schema project, and deployed with action `103651377`.
- The hardened API then correctly reported Graph unconfigured because the saved
  scope line omitted `openid` and `profile`. Dev-only action `103652672` fixed
  the exact seven-scope list on the same commit.
- Public `/health` and `/api/health` passed after both final actions.

Dev acceptance:
- Live read-only SQL confirmed `integration_oauth_states`, all ten hardened
  connection columns, zero Graph connections, and zero linked external events.
- Seeded transformation-office login and `/auth/me` passed against the real API.
- OAuth start returned the exact dev callback, tenant-specific Entra authority,
  `form_post`, seven reviewed scopes, PKCE S256, nonce, 256-bit state, and a
  callback-scoped `__Secure-`/Secure/HttpOnly/SameSite=None cookie.
- A foreign environment-shaped state failed before provider exchange. The real
  dev state was cancelled through the POST callback; final SQL showed one
  cancelled state, zero pending states, zero terminal secret rows, zero context
  mismatches, and zero connections.
- Dev and production saved environments have distinct clients, client secrets,
  callbacks, and encryption keys. Disposable verification projects were deleted.
- The required in-app browser surface returned no available targets, so browser
  and interactive Entra consent evidence were not substituted with another
  backend.

Production requirements:
- Production remains on `5793115` and was not changed by this dev rollout.
- Before promotion, obtain explicit approval, correct the production OIDC scope
  line, and verify the callback in a redacted Entra app-registration export.
- Promote `7c60fbc` or a later reviewed main commit with the same migration via
  the locked offline production command.
- Complete fresh organizer consent, invite/join URL, forced refresh, transcript,
  and deterministic external-event cleanup before closing `#389` or `#220`.

### 2026-07-11 - Meetings Boundaries, JWT Audit, and Tenant Authorization Hardening

Status: promoted to production and verified

GitHub tracking:
- Meetings V3: issue `#223`, PR `#380`, merge commit `007fb50`.
- Production meeting release record: PR `#387`, merge commit `518c844`.
- JWT dependency remediation: issue `#383`, Prahari review `#384`, PR `#386`,
  merge commit `1c3e023`.
- Registration cleanup assertion: issue `#385`, PR `#386`.
- Agent eval recovery: issue `#381`, PR `#382`, merge commit `13d5db3`.
- Tenant authorization hardening: issue `#388`, PRs `#391` and `#392`, merge
  commits `370197b` and `5793115`.
- Security review: issue `#390`; the `#388` identity scope has Prahari live
  approval. The separate Microsoft Graph isolation scope remains open.

Runtime changes:
- Added an explicit recurring meeting `series_start_date` boundary.
- Added the authenticated IANA timezone catalog and timezone selectors for meeting
  series and Microsoft Teams invite setup.
- Replaced `python-jose` with the existing `joserfc` dependency for application
  JWTs and Microsoft OAuth state.
- Restricted JWT algorithms to `HS256`, `HS384`, or `HS512` and enforced a
  minimum 32-character secret.
- Removed the vulnerable unused `ecdsa` dependency reported by
  `PYSEC-2026-1325`.
- Aligned deterministic initiative-intake evals with the supported
  non-financial wizard contract and made the Agent eval suite a pull-request
  gate.
- Moved ordinary-user tenant and role authorization out of editable
  `user_metadata` into independent top-level Supabase `app_metadata` objects:
  `transmuter_authorization_transmuter_dev` and
  `transmuter_authorization_transmuter`.
- Made the API verify the exact bearer through Supabase Auth and require an
  exact active canonical `users` row match for subject, tenant, and role.
- Replaced RLS identity helpers with schema-scoped `SECURITY DEFINER` lookups
  that enforce the same canonical match and do not trust `user_metadata`.
- Added PII-free, idempotent seed/cleanup reconciliation with independent
  production and global-cleanup confirmation gates.
- Fixed the live `supabase-auth==2.29.0` integration boundary: verified ES256
  `ClaimsResponse` values are runtime mappings, not attribute-bearing objects.

CI and review evidence:
- PR `#386` passed backend lint/type/tests, the exact Python 3.12 strict
  dependency audit, frontend build/tests, spec validation, and secret scan.
- Prahari issue `#384` approved algorithm allowlisting, secret validation,
  registered-claim validation, existing-token interoperability, and Microsoft
  OAuth state handling with no blockers.
- PR `#382` passed the new pull-request Agent eval job with `22/22` tests.
- Post-merge `main` run `29138383598` passed backend, frontend, specs, secret
  scan, Agent evals, and the dependent staging job.
- PR `#391` passed backend, frontend, secret scan, spec validation, and Agent
  evals; Vastu and Prahari approved the scoped authorization design.
- PR `#392` added the red/green real-SDK mapping regression and passed the same
  gates; Vastu and Prahari approved the two-file follow-up.
- Current-main run `29141257001` passed backend, frontend, specs, secret scan,
  Agent evals, and the configured staging gate for `5793115`.

Dev deployment:
- Environment: `https://transmuter-dev.ishirock.tech`
- Schema: `transmuter_dev`
- Final deployment commit: `5793115`.
- Schema SQL applied:
  - `supabase/migrations/20260701000001_meeting_series_start_date.sql`;
  - `supabase/migrations/20260711000001_harden_rls_identity_claims.sql` as
    `supabase_admin`.
- Authorization rollout actions:
  - API action `103616741` for `370197b` after schema application, successful;
  - adapter action `103620268` for `5793115`, successful at
    `2026-07-11T05:31:12Z`.
- Public `/health` and `/api/health` returned `200`.
- Authenticated login returned access and refresh tokens after the JWT library
  migration.
- Authenticated `/api/meetings/timezones` returned `486` IANA zones.
- OpenAPI exposes `timezone`, `series_start_date`, and `series_end_date` on
  meeting create/update.
- A deterministic weekly series bounded from `2026-07-13` through
  `2026-08-10` was created in `Asia/Singapore`, updated to `Europe/London`, and
  returned only bounded rolling sessions.
- The temporary meeting was deleted; meeting and generated-session reads both
  returned `404` afterward.
- PR `#380` records the matching real dev browser flow for timezone selection,
  explicit series start, persistence, and cleanup against the same frontend
  tree.
- Real ES256/API/PostgREST authorization acceptance passed for matching claims,
  wrong tenant, wrong role, missing active scope with legacy metadata,
  noncanonical tenant text, inactive users, and Auth subjects without a
  platform row. All controlled fixture mutations were restored.
- Post-cleanup fresh login, `/auth/me`, refresh, and direct RLS passed; dev seed
  and cleanup reconciliation both returned zero planned changes.

Schema SQL applied to production:
- `supabase/migrations/20260701000001_meeting_series_start_date.sql`;
- `supabase/migrations/20260711000001_harden_rls_identity_claims.sql` as
  `supabase_admin`.

Production promotion:
- Environment: `https://transmuter.ishirock.tech`
- Schema: `transmuter`
- Promotion commit: `5793115`
- Meeting-series promotion action `103601800` completed successfully on
  `518c844`; authorization API action `103620844` followed the schema-before-code
  migration and completed successfully at `2026-07-11T05:34:07Z` on `5793115`.
- Saved compose content matched `docker-compose.hostinger.yml`; public web and
  API health returned `200`.
- Both RLS helpers passed owner/BYPASSRLS, `SECURITY DEFINER`, pinned
  `search_path`, ACL, and captured production-scope checks.
- Real production ES256/API/PostgREST acceptance denied wrong tenant, role,
  scope, noncanonical tenant, inactive, and unknown-subject cases while fresh
  login, `/auth/me`, refresh, and matching direct RLS passed.
- `/meetings/timezones` returned `200`; a temporary weekly series with
  `Asia/Singapore`, explicit start/end bounds, owner, attendee, and agenda item
  was created with `201`, verified, and deleted with `204`.
- Cleanup ran only after dev and production verification. It removed legacy
  authorization keys for 42 dev-union identities and 3 production-only
  identities. Final seed and cleanup dry-runs are zero-diff in both schemas;
  the canonical union has 45 users, zero missing Auth identities, and zero
  tenant/role authorization keys in `user_metadata`.
- The platform administrator remains one global-only allowlisted Auth identity
  with no tenant/scoped claim and no `users` row in either application schema.

Operational notes:
- The exposed `public` Supabase schema has no Transmuter `users` table or
  identity helper functions; the application authorization surfaces are only
  `transmuter_dev` and `transmuter`.
- Dev and production still share one Supabase Auth project, so credentials,
  sessions, and service-role administration are global even though application
  authorization is schema-scoped. Treat eventual Auth-project separation as a
  future architectural hardening opportunity.
- Later environment-only Graph isolation actions `103623230` (dev) and
  `103623550` (production) recreated containers at the same `5793115` compose;
  they did not change the authorization schema or code.

### 2026-06-30 - Platform Stripe Price Configuration

Status: promoted to production

GitHub tracking:
- Issue: `#378`
- PR: `#379`
- Implementation commit: `dbbcb32`
- Merge and production commit: `632f066`

Runtime changes:
- Added platform-owned Stripe Price ID configuration with tenant ID, RLS, and
  seeded launch plan/interval rows.
- Added platform-admin read/update APIs and editable Platform Control fields for
  the four launch Price IDs.
- Checkout now resolves platform configuration first, environment fallback
  second, and inline `price_data` when no Price ID is configured.
- Server validation accepts only `price_...` identifiers and does not expose
  Stripe secret, restricted, publishable, or webhook keys.

Dev validation:
- Applied
  `supabase/migrations/20260630000001_platform_stripe_price_config.sql` to
  `transmuter_dev`.
- Focused backend tests passed (`22 passed`), Ruff passed, and the Angular build
  passed.
- Platform-admin API read/update, invalid secret-like value rejection, and the
  four-input Platform Control UI were validated on the public dev environment.

Production promotion:
- Applied
  `supabase/migrations/20260630000001_platform_stripe_price_config.sql` to
  schema `transmuter` with the internal `supabase_admin` schema-owner
  connection; the application runtime connection was not changed.
- Promoted merge commit `632f066` to the Hostinger production project.
- Public production validation passed for health, platform-admin identity,
  Price ID read API, secret-like value rejection, and the four-input Platform
  Control UI.
- Effective production Price ID count remained `0`; checkout intentionally
  continues to use inline `price_data` until real `price_...` values are saved
  through Platform Control.

### 2026-06-29 - Wizard Financial Scope Cleanup

Status: promoted to production; authenticated production tenant validation pending

GitHub tracking:
- Issue: `#367`
- PR: `#368`
- Commits:
  - `682e48d feat: remove wizard financial suggestions`
  - `9a64511 feat: remove wizard financial suggestions (#367)`
  - `a1b7b99 test: isolate real UI financial acceptance data (#367)`
  - `ad0b023 chore: update joserfc audit dependency (#367)`

Runtime changes:
- Removed financial metric, cost category, annual baseline, and financial AI
  suggestion controls from the Create Initiative wizard.
- Added a narrative-only initiative intake endpoint and Generate Narrative
  action for summary, context/problem, value logic, and dependencies.
- Kept planning suggestions limited to KPIs, risks, and milestones; intake
  create ignores financial entries and cost lines even if old clients send them.
- Scoped Initiative Financials grid rows, benefit lines, and Add Line options
  to the initiative's configured financial scope.
- Prevented duplicate visible benefit lines for the same scoped benefit metric.
- Updated `joserfc` to `1.7.1` to satisfy the CI dependency audit for
  `CVE-2026-48990`.

Local validation:
- `cd apps/api && uv run --extra dev ruff check app/agents/initiative_intake_agent.py app/domain/initiative_intake.py app/routers/initiatives.py app/services/financial.py app/services/initiative.py tests/test_initiative_intake_agent.py tests/test_financial_portfolio.py tests/test_initiative_setup_gate.py tests/test_real_route_coverage.py tests/acceptance/test_real_api_sample_data.py`
- `cd apps/api && uv run --extra dev ruff format --check app/agents/initiative_intake_agent.py app/domain/initiative_intake.py app/routers/initiatives.py app/services/financial.py app/services/initiative.py tests/test_initiative_intake_agent.py tests/test_financial_portfolio.py tests/test_initiative_setup_gate.py tests/test_real_route_coverage.py tests/acceptance/test_real_api_sample_data.py`
- `cd apps/api && uv run --extra dev pytest tests/test_initiative_intake_agent.py tests/test_financial_portfolio.py tests/test_initiative_setup_gate.py -q`: 53 passed.
- `cd apps/web && node --check e2e/real-ui-acceptance.mjs`
- `cd apps/web && node --check e2e/runbook-remediation-validation.mjs`
- `cd apps/web && npm run build`
- `cd apps/web && npx ng test --watch=false --include src/app/features/initiatives/create/create-initiative.component.spec.ts`: 2 passed.

Known local validation note:
- `tests/test_real_route_coverage.py` is blocked in this environment before the
  changed intake route assertions by an existing login/admin-client fixture path:
  `app/routers/auth.py:320 AttributeError: NoneType object has no attribute data`.

Dev deployment:
- Environment: `https://transmuter-dev.ishirock.tech`
- Schema: `transmuter_dev`
- Schema SQL applied: none.
- Deployed with `infra/hostinger/deploy-change-to-dev.sh`.
- Initial scripted validation hit the known immediate public `/health` 404
  readiness race after container recreation.
- Rerun `infra/hostinger/validate-dev.sh` passed for local/public `/health` and
  `/api/health`.
- Final dev redeploy after the dependency audit fix installed `joserfc==1.7.1`
  in the API image; rerun `infra/hostinger/validate-dev.sh` passed.
- Real dev API validation passed:
  - `RUN_REAL_ACCEPTANCE=1 TRANSMUTER_API_BASE_URL=https://transmuter-dev.ishirock.tech/api TRANSMUTER_E2E_EMAIL=admin@acme3-transformation.dev TRANSMUTER_E2E_PASSWORD=... uv run --extra dev pytest tests/acceptance/test_real_api_sample_data.py::test_real_api_initiative_intake_hitl_create_flow -q`
- Real dev browser validation passed:
  - `CHROME_BIN=/usr/bin/chromium-browser TRANSMUTER_UI_BASE_URL=https://transmuter-dev.ishirock.tech TRANSMUTER_API_BASE_URL=https://transmuter-dev.ishirock.tech/api TRANSMUTER_E2E_EMAIL=admin@acme3-transformation.dev TRANSMUTER_E2E_PASSWORD=... CHROME_DEBUG_PORT=9338 node e2e/real-ui-acceptance.mjs`
- Real dev API and browser validation were rerun successfully after the final
  dependency rebuild.

Prahari review:
- Required because the change touches the initiative intake agent path.
- Review note posted on PR `#368`; no merge-blocking security findings.

Schema SQL required for production:
- None.

Production promotion:
- Environment: `https://transmuter.ishirock.tech`
- Schema: `transmuter`
- Promotion commit: `682e48d`
- Schema SQL applied: none.
- Promoted with `CONFIRM_PROMOTE=1 infra/hostinger/promote-dev-to-prod.sh`.
- Initial scripted public validation hit the known immediate `/health` 404
  readiness race after container recreation.
- Rerun `infra/hostinger/validate-prod.sh` passed for local/public `/health`
  and `/api/health`.
- Public health probes passed:
  - `https://transmuter.ishirock.tech/health`
  - `https://transmuter.ishirock.tech/api/health`

Production validation note:
- Authenticated production workflow validation is pending because no valid
  production tenant acceptance credential is currently available.
- The dev ACME3 credential authenticated with Supabase Auth but hit existing
  production demo-data drift at `app/routers/auth.py:320`
  (`user_row` returned `None`).
- The stored production launch credential artifact returned `401 Unauthorized`
  for `/api/auth/login`.

### 2026-06-26 - Initiative Financials Entry and Validation Layout

Status: promoted to production

GitHub tracking:
- Issue: `#360`
- PR: `#361`
- Issue: `#362`
- PR: `#363`
- Commits:
  - `1a8287f feat: split initiative financials validation view`
  - `26219ca fix: improve benefit line entry layout`
  - `aefa8cf fix: improve benefit line entry layout`

Runtime changes:
- Split initiative Financials into local `Entry` and `Finance Validation` views.
- Kept summary cards, scenario toggle, and annual baseline above the local
  Financials workspace split.
- Kept benefit entry, cost entry, cost lines, financial grid, save action, and
  assumptions in `Entry`.
- Moved benefit validation cards/actions and the Open Register link into
  `Finance Validation`.
- Updated the benefit-line add form into a responsive two-row layout so Named
  Benefit Line remains editable and Add Line no longer overlaps the End date.

Dev deployment:
- Environment: `https://transmuter-dev.ishirock.tech`
- Schema: `transmuter_dev`
- Schema SQL applied: none.
- Deployed with `infra/hostinger/deploy-change-to-dev.sh`.
- Initial scripted public validation hit the known immediate `/health` 404
  readiness race after container recreation.
- Rerun dev validation passed for local/public `/health` and `/api/health`.
- Browser validation against Pinnacle initiative
  `a129a5a6-d05d-470f-b07e-86505cd6d3a4` confirmed:
  - local `Entry` and `Finance Validation` tabs render in dev;
  - `Entry` is selected by default;
  - validation controls are hidden in `Entry`;
  - the benefit-line form has no internal horizontal overflow and Add Line does
    not overlap at `1440`, `1280`, `1024`, `900`, `768`, and `390px`.

Schema SQL required for production:
- None.

Production promotion:
- Environment: `https://transmuter.ishirock.tech`
- Schema: `transmuter`
- Promotion commit: `aefa8cf`
- Schema SQL applied: none.
- Promoted with `CONFIRM_PROMOTE=1 infra/hostinger/promote-dev-to-prod.sh`.
- Initial scripted public validation hit the known immediate `/health` 404
  readiness race after container recreation.
- Rerun production validation passed for local/public `/health` and
  `/api/health`.
- Production frontend bundle confirmed: `main-FOI5MWNI.js`,
  `styles-HKGS6SFL.css`.
- Production lazy chunk confirmed both `financials-view-entry` and
  `benefit-line-entry-form` markers in `chunk-HTR5K3C2.js`.

Operational notes:
- No database or API changes are included.
- The broader mobile initiative detail page still has existing horizontal
  overflow from surrounding initiative/financial grid chrome; this entry only
  remediates the benefit-line form overflow.

### 2026-06-24 - Platform Findings Remediation

Status: promoted to production; authenticated production tenant validation pending

GitHub tracking:
- Issue: `#354`
- PR: `#355`
- Merge commit:
  - `b405442 Fix platform financial and onboarding gaps`

Runtime changes:
- Added benefit-line create/delete APIs and UI delete controls, with delete
  still blocked once financials are locked.
- Cost-line create/delete now respects locked financials; benefit-line Finance
  submit/validate/reject/risk actions remain available after lock.
- Signup intent creation pre-validates initial admin email availability before
  Stripe checkout session creation.
- Checkout completion now marks and surfaces hard provisioning failures instead
  of presenting them as indefinite pending setup.
- People invite/create-user modal now validates required input and locks the
  submit action while the request is in flight.
- Portfolio Financials and Control Tower default to the latest year with data
  and return selected/available years.
- Control Tower and Dashboard attention rows display initiative code/name
  instead of raw UUID-only labels.
- Shared-cost weight-based rules validate structured weights before preview or
  post.
- KPI suggestions now seed an initial actual value so KPI performance can
  compute.
- Gate criteria upsert now reuses existing tenant/gate/criterion rows.
- Bankable plan governance is configurable in Admin and defaults initiative
  bankable lock to Gate 3 while annual baseline lock remains Gate 2.

Local and CI validation:
- `cd apps/api && uv run ruff format --check app tests`
- `cd apps/api && uv run ruff check app tests`
- `cd apps/api && uv run pytest tests/test_platform_billing_routes.py tests/test_financial_portfolio.py tests/test_executive_control.py tests/test_workstream_target_locks.py -q`
- `cd apps/web && npm run build`
- `cd apps/web && ./node_modules/.bin/tsc --noEmit -p tsconfig.app.json`
- `cd apps/web && ./node_modules/.bin/ngc -p tsconfig.app.json`
- GitHub PR checks passed:
  - Backend lint, type check, tests.
  - Frontend lint and production build.
  - Secret scan.
  - Validate agent and workflow specs.

Dev deployment:
- Environment: `https://transmuter-dev.ishirock.tech`
- Schema: `transmuter_dev`
- Schema SQL applied: none.
- Deployed with `infra/hostinger/deploy-change-to-dev.sh`.
- Initial scripted public validation hit the known immediate `/health` 404
  readiness race after container recreation.
- Rerun dev validation passed for local/public `/health` and `/api/health`.
- Current enterprise scenario seed passed in dev:
  - 10 initiatives.
  - 10 locked bankable plans.
  - Benefit ledger seeded.
  - 4 shared-cost pools.
- ACME full-demo browser validation passed:
  - 10 initiatives.
  - 10 locked bankable plans.
  - 10 KPIs.
  - 10 risks.
  - 40 milestones.
  - 3 dependencies.
  - Benefit ledger actuals `12053200.0020`.
  - 4 shared-cost pools.
  - Rebaseline version `2`.
- Targeted public dev API validation confirmed:
  - `/admin/financial-governance` returns initiative plan lock Gate 3 and
    baseline lock Gate 2.
  - `/portfolio/financials` defaults to selected year `2028` with available
    years `[2026, 2027, 2028]`.
  - `/reports/executive-control-tower` defaults to selected year `2028` and
    attention rows include initiative labels.
  - Locked initiative financial grid has benefit and cost lines.
  - Benefit submit after lock returns `200`.

Prahari review:
- Required because the change touches billing/provisioning and user-management
  flows.
- Review note posted on PR `#355`.
- No merge-blocking security findings: financial mutations retain
  transformation-office RBAC and tenant/initiative scoping; checkout failure
  details are bounded to signup/provisioning state; no new external PII or
  secret flows were introduced.

Schema SQL required for production:
- None.

Production promotion:
- Environment: `https://transmuter.ishirock.tech`
- Schema: `transmuter`
- Promotion commit: `d75df08`
- Schema SQL applied: none.
- Promoted with `CONFIRM_PROMOTE=1 infra/hostinger/promote-dev-to-prod.sh`.
- Initial scripted validation hit the known immediate public `/health` readiness
  race after container recreation.
- Rerun production validation passed for local/public `/health` and
  `/api/health`.
- Authenticated production tenant browser validation remains pending because the
  latest local launch tenant credentials returned `401 Invalid credentials`, no
  other valid production tenant credentials were found in local launch artifacts,
  and platform-admin bootstrap credentials are not configured in
  `infra/hostinger/.env`.

Operational notes:
- Legacy `apps/web/e2e/real-ui-acceptance.mjs` was attempted against dev and
  failed on a stale `seed_dev.py` assumption around admin cost category
  configuration.
- `apps/api/scripts/seed_dev.py` is stale against the current schema because it
  expects `workstreams.business_unit_id`; current enterprise seeding uses the
  join-table model and passed.
- Do not close issue `#354` until authenticated production tenant workflow
  validation is completed with fresh credentials or an approved production
  validation tenant.

### 2026-06-23 - Platform Admin Bootstrap Production Promotion

Status: promoted to production

GitHub tracking:
- Issue: `#351`
- Related implementation issue: `#348`
- Security review: `#349`
- Documentation PR: `#352`
- Runtime promotion was operational against reviewed `main` plus ignored
  Hostinger runtime env correction.
- Runtime code commit:
  - `14ace8a chore: add platform admin startup bootstrap`

Runtime changes:
- Production Hostinger runtime configuration now targets
  `venkatesh@ishirock.com` for `PLATFORM_ADMIN_EMAILS`,
  `PLATFORM_ADMIN_BOOTSTRAP_EMAIL`, and `HOSTINGER_PLATFORM_ADMIN_EMAIL`.
- Platform admin bootstrap remains enabled in production.
- No production schema SQL is required.
- No tenant-scoped table writes are required; the shared Supabase Auth user
  already exists and has `platform_admin` app metadata.

Dev validation:
- Environment: `https://transmuter-dev.ishirock.tech`
- Schema: `transmuter_dev`
- Schema SQL applied: none.
- `infra/hostinger/validate-dev.sh` passed on 2026-06-23.
- Dev `/api/auth/login` returned `role=platform_admin` and the reserved
  platform tenant id for the configured operator.

Production pre-promotion finding:
- Environment: `https://transmuter.ishirock.tech`
- Schema: `transmuter`
- Running production API container was from the 2026-06-23 03:04 UTC deployment
  and still allowlisted `admin@ishirock.com`.
- The same platform admin login that passed on dev returned a production 500
  because the old container fell through to tenant-user lookup after the
  allowlist mismatch.

Production promotion:
- Environment: `https://transmuter.ishirock.tech`
- Schema: `transmuter`
- Initial promotion command commit: `306e48e`
- Final production recreate command commit: `690e21f`
- Schema SQL applied: none.
- Promoted with `CONFIRM_PROMOTE=1 infra/hostinger/promote-dev-to-prod.sh`.
- The same promotion command was unintentionally rerun while creating PR `#352`;
  because commit `690e21f` is release-manifest-only, this did not change runtime
  application code. Production validation was rerun after that final recreate.
- The initial scripted public `/health` check hit the known immediate readiness
  404 after container recreation; `infra/hostinger/validate-prod.sh` passed on
  rerun after the stack settled.
- Final production API container started at 2026-06-23T18:43:12Z with
  `PLATFORM_ADMIN_EMAILS=venkatesh@ishirock.com`,
  `PLATFORM_ADMIN_BOOTSTRAP_ENABLED=true`, and
  `PLATFORM_ADMIN_BOOTSTRAP_EMAIL=venkatesh@ishirock.com`.
- Production `/api/auth/login` returned `role=platform_admin`, the reserved
  platform tenant id, and `must_change_password=false` for the configured
  operator.
- Browser validation against `https://transmuter.ishirock.tech/auth/login`
  passed: the Angular app authenticated, navigated to `/platform`, and rendered
  `Platform Control`.

### 2026-06-23 - Governance Queue Initiative Labels and Production Launch Tenant

Status: promoted to production

GitHub tracking:
- Issue: `#341`
- PR: `#342`
- Merge commit:
  - `533fb7e Merge pull request #342 from venkateshbr/fix/governance-real-initiative-labels`

Runtime changes:
- PMO governance submissions now expose and display the real initiative code and
  initiative name instead of UUID-derived fallback labels.
- Governance repository/service responses include `initiative_code`,
  `initiative_name`, and nested initiative metadata for both initiative history
  and portfolio governance queue views.
- Governance API test credentials now come from the latest launch E2E tenant or
  explicit E2E credential environment variables, not hardcoded seeded admin
  credentials.

Local and CI validation:
- `uv run --project apps/api pytest apps/api/tests/test_governance.py -q`
- `uv run --project apps/api ruff check apps/api/tests/test_governance.py`
- `uv run --project apps/api ruff format --check apps/api/tests/test_governance.py`
- GitHub PR checks passed:
  - Backend lint, type check, tests.
  - Frontend lint and production build.
  - Secret scan.
  - Validate agent and workflow specs.

Dev deployment:
- Environment: `https://transmuter-dev.ishirock.tech`
- Schema: `transmuter_dev`
- Schema SQL applied: none.
- Deployed with `infra/hostinger/deploy-change-to-dev.sh`.
- Initial scripted validation hit the known immediate public `/health` readiness
  race after container recreation.
- Manual and rerun dev validation passed for local/public `/health` and
  `/api/health`.

Production promotion:
- Environment: `https://transmuter.ishirock.tech`
- Schema: `transmuter`
- Promotion commit: `533fb7e`
- Schema SQL applied: none.
- Promoted with `CONFIRM_PROMOTE=1 infra/hostinger/promote-dev-to-prod.sh`.
- Initial scripted validation hit the known immediate public `/health` readiness
  race after container recreation.
- Manual and rerun production validation passed for local/public `/health` and
  `/api/health`.

Production browser launch validation:
- Tenant: `Acme Production Launch Demo 20260623t030517`
- Slug: `acme-prod-launch-20260623t030517`
- Admin email: `admin+acme-prod-launch-20260623t030517@ishirock.dev`
- Credentials path:
  `scratch/launch-ui-recordings/acme-prod-launch-20260623t030517/credentials.json`
- Result path:
  `scratch/launch-ui-recordings/acme-prod-launch-20260623t030517/result.json`
- Resume state:
  `scratch/launch-ui-recordings/acme-prod-launch-20260623t030517/resume-state.json`
- Run documentation:
  `scratch/launch-ui-recordings/acme-prod-launch-20260623t030517/run-documentation.md`
- Walkthrough video:
  `scratch/launch-ui-recordings/acme-prod-launch-20260623t030517/acme-launch-browser-walkthrough.mp4`
- Validation result:
  - Setup checklist complete.
  - 10 initiatives.
  - 10 locked bankable plans.
  - 10 KPIs.
  - 10 risks.
  - 40 milestones.
  - 4 shared-cost pools.
  - FY28 net run-rate value `8350000.0020`.
  - One-off investment `2500000.0008`.
  - Payback months `3.5928`.
  - Benefit ledger actuals `12053200.0020`.

Operational notes:
- Production launch was performed through the public browser UI, including
  Stripe checkout, tenant admin setup screens, initiative workbook import,
  financial entry, PMO governance approvals, benefit ledger import, shared-cost
  pool setup, rebaseline approval, and dashboard walkthrough.
- The first production browser pass failed at ENT-008 Gate 2 because the runner
  missed the `Submit for Approval` click target. The checkpoint-aware resume
  runner continued the same tenant from that point and completed governance.
- Final reconciliation then surfaced missing FY27/FY28 benefit value rows on
  already-created browser-entered benefit lines. The authenticated tenant repair
  path temporarily disabled the plan lock, filled the missing value rows,
  revalidated affected benefit lines, restored the lock setting, and reran final
  dashboard reconciliation successfully.

### 2026-06-22 - Governed Bankable Plan Rebaseline

Status: promoted to production

GitHub tracking:
- Issue: `#339`
- PR: not yet opened
- Commit:
  - `120c6db feat: add governed bankable plan rebaseline`

Runtime changes:
- Added a governed rebaseline workflow for Bankable Plan baseline changes.
- `/financials/bankable-plan` now submits a rebaseline request instead of
  directly changing the current locked plan.
- Rebaseline requests are stored as governance submissions with
  `submission_type = bankable_plan_rebaseline`.
- `/pmo/governance` shows and approves/rejects Bankable Plan rebaseline
  requests.
- Approval creates the next immutable `bankable_plans` version with
  `trigger_type = rebaseline`; pending requests do not affect Benefit Tracking,
  Waterline, dashboards, or board-pack exports.
- ACME4 `TRN-005` now has version-2 governed rebaseline history.

Local validation:
- `cd apps/api && uv run pytest tests/test_bankable_plans.py -q`
- `cd apps/web && ./node_modules/.bin/tsc --noEmit -p tsconfig.app.json`
- `cd apps/web && ./node_modules/.bin/ngc -p tsconfig.app.json`
- `node --check apps/web/e2e/acme4-full-demo-ui-e2e.mjs`
- `git diff --check`

Dev deployment:
- Environment: `https://transmuter-dev.ishirock.tech`
- Schema: `transmuter_dev`
- Schema SQL applied:
  `supabase/migrations/20260622000001_governed_bankable_rebaseline.sql`
- Deployed with:
  `infra/hostinger/deploy-change-to-dev.sh --schema supabase/migrations/20260622000001_governed_bankable_rebaseline.sql`
- Initial scripted public validation hit the known immediate `/health` 404
  readiness race after container recreation.
- Manual public and local dev health checks passed for `/health` and
  `/api/health`.
- ACME4 browser validation passed:
  - 10 initiatives.
  - 10 locked bankable plans.
  - 11 KPI rows.
  - 10 risk rows.
  - 20 milestones.
  - 3 dependencies.
  - Benefit ledger actuals `12053200.0020`.
  - 4 shared-cost pools.
  - `TRN-005` bankable plan `rebaselineVersion: 2`.
- Dev database validation confirmed:
  - `TRN-005` v1: `approval`, `stage_gate`, `approved`.
  - `TRN-005` v2: `rebaseline`, `bankable_plan_rebaseline`, `approved`.

Schema SQL required for production:
- `supabase/migrations/20260622000001_governed_bankable_rebaseline.sql`

Production validation:
- Environment: `https://transmuter.ishirock.tech`
- Schema: `transmuter`
- Initial promotion with `--schema` hit the known Docker-only `db` hostname
  issue from the host.
- Production schema SQL was applied through the self-hosted Supabase DB
  container as `supabase_admin`, with
  `search_path=transmuter,public,extensions`:
  - `supabase/migrations/20260622000001_governed_bankable_rebaseline.sql`
- Production deployment ran with:
  `CONFIRM_PROMOTE=1 infra/hostinger/promote-dev-to-prod.sh`
- First retry hit a transient Docker Hub auth 404 for `node:22-alpine`; rerun
  succeeded.
- Initial scripted public validation hit the known immediate `/health` 404
  readiness race after container recreation.
- `infra/hostinger/validate-prod.sh` passed after the production stack settled.
- Public production health checks passed for `/health` and `/api/health`.
- Production schema validation confirmed `gate_submissions` has:
  - `submission_type text`
  - `requested_bankable_plan_version integer`
  - `requested_snapshot jsonb`
- Production route validation confirmed `/financials/bankable-plan` and
  `/pmo/governance` return the Angular app shell.

### 2026-06-22 - Configurable Dashboards And Investments Payback

Status: promoted to production

GitHub tracking:
- Issue: `#339`
- PR: not yet opened
- Commit:
  - `1f3f71e feat: add configurable dashboards and payback view`

Runtime changes:
- Added tenant-scoped dashboard configuration with RLS, admin controls, shell
  menu filtering, and tenant bootstrap defaults.
- Existing tenants are backfilled with all dashboards enabled.
- New tenant bootstrap enables only Executive Dashboard, Financial Overview,
  and Initiative Portfolio by default.
- Added an Investments & Payback dashboard and portfolio API using cumulative
  one-off investment through the selected value year and annual net run-rate
  payback months.
- Kept new-tenant bootstrap focused on financial engine defaults only; it does
  not seed workstreams, business units, gates, or initiatives.
- Updated initiative creation readiness to rely on the new financial engine
  definitions, scenarios, and cost categories instead of legacy financial
  configuration groups/items.

Local validation:
- `cd apps/api && uv run ruff check app/domain/dashboard_config.py app/domain/financials.py app/routers/admin.py app/routers/auth.py app/routers/dashboard.py app/routers/financials.py app/routers/platform.py app/services/dashboard_config.py app/services/financial.py app/services/tenant_bootstrap.py scripts/seed_enterprise_transformation_scenario.py tests/test_tenant_bootstrap.py tests/test_financial_portfolio.py`
- `cd apps/api && uv run pytest tests/test_financial_dynamic_value_bridge.py tests/test_executive_control.py tests/test_financial_portfolio.py tests/test_tenant_bootstrap.py -q`
- `cd apps/web && npm test -- --watch=false`
- `cd apps/web && npm run build`
- `git diff --check`

Dev deployment:
- Environment: `https://transmuter-dev.ishirock.tech`
- Schema: `transmuter_dev`
- Schema/data SQL applied:
  `supabase/migrations/20260622000001_tenant_dashboard_configuration.sql`
- Deployed with:
  `infra/hostinger/deploy-change-to-dev.sh --schema supabase/migrations/20260622000001_tenant_dashboard_configuration.sql`
- Initial scripted public validation hit the known immediate `/health` 404
  readiness race after container recreation.
- `infra/hostinger/validate-dev.sh` passed after the dev stack settled.
- Public dev health checks passed for `/health` and `/api/health`.
- Browser guide validation passed for tenant
  `qa-dashboard-config-1782116455704`:
  - Setup checklist complete.
  - 10 initiatives.
  - FY2028 net run-rate `8350000.0012`.
  - One-off investment `2500000.0000`.
  - Payback months `3.5928`.
- Read-only tenant integrity checks passed:
  - `acme3-transformation-lab`: 10 dashboards enabled, 5 business units,
    5 workstreams, 10 initiatives, 4 scenarios, 10 metrics,
    8 cost categories, 6 bridge rows.
  - `ishirock`: 10 dashboards enabled, 10 business units, 4 workstreams,
    23 initiatives, 4 scenarios, 11 metrics, 57 cost categories,
    6 bridge rows.
  - `qa-dashboard-config-1782116455704`: 10 dashboards enabled,
    5 business units, 5 workstreams, 10 initiatives, 4 scenarios,
    10 metrics, 8 cost categories, 6 bridge rows.

Schema/data SQL required for production:
- `supabase/migrations/20260622000001_tenant_dashboard_configuration.sql`

Production validation:
- Environment: `https://transmuter.ishirock.tech`
- Schema: `transmuter`
- Production schema SQL was applied through the self-hosted Supabase DB
  container as `supabase_admin`, with
  `search_path=transmuter,public,extensions`, because the promotion script's
  default schema DB URL resolved the Docker-only `db` hostname from the host.
- Schema/data SQL applied:
  `supabase/migrations/20260622000001_tenant_dashboard_configuration.sql`
- Production deployment ran with:
  `CONFIRM_PROMOTE=1 infra/hostinger/promote-dev-to-prod.sh`
- Initial scripted public validation hit the known immediate `/health` 404
  readiness race after container recreation.
- `infra/hostinger/validate-prod.sh` passed after the production stack settled.
- Public production health checks passed for `/health` and `/api/health`.
- Production schema validation confirmed:
  - 50 `tenant_dashboard_config` rows.
  - 50 enabled dashboard rows.
  - 5 organizations backfilled.
- Production route validation confirmed `/financials/investments-payback` and
  `/admin` return the Angular app shell.

### 2026-06-20 - Shared Costs Configurable Allocation Engine

Status: promoted to production

GitHub tracking:
- Issue: `#321`
- PR: `#327`
- Prahari hardening issue: `#325`
- Prahari hardening PR: `#328`
- Implementation commit: `d8bfdcb feat: add configurable shared cost allocation engine`
- Production promotion commit: `31c8805 fix: harden shared cost tenant references`

Runtime changes:
- Extended Shared Costs from raw JSON rules into a configurable allocation
  engine with tenant-scoped pool periods, allocation targets, structured
  weights, reporting settings, preview reconciliation, exceptions, audit
  events, and locked/posting run metadata.
- Added allocation methods for equal split, fixed percentage, manual amount,
  benefit weighted, revenue weighted, savings weighted, direct-cost weighted,
  headcount weighted, and metric weighted policies.
- Updated `/shared-costs` to manage pools, rules, targets, weights, preview
  reconciliation, locked runs, and dashboard/report treatment settings without
  raw JSON entry.
- Updated the ACME enterprise seed so `acme3-transformation-lab` includes 10
  initiatives, bankable plans, benefit ledger, dependency risks, management
  meetings, value-realization notes, and four FY2028 shared-cost pools.
- Prahari follow-up hardened Shared Costs tenant isolation by replacing
  id-only shared-cost ledger references with composite tenant-scoped foreign
  keys where the schema owner can enforce them, plus trigger validation for
  user actor/approval references and posted cost-line references.

Local validation:
- `cd apps/api && uv run --extra dev ruff check app/domain/executive_control.py app/services/executive_control.py app/repositories/executive_control.py app/routers/executive_control.py tests/test_executive_control.py tests/test_real_route_coverage.py tests/acceptance/test_real_api_sample_data.py scripts/seed_enterprise_transformation_scenario.py`
- `cd apps/api && uv run --extra dev pytest tests/test_executive_control.py`
- `cd apps/web && npm run build`
- `git diff --check`
- Prahari hardening follow-up:
  - `cd apps/api && uv run --extra dev pytest tests/test_security_controls.py`
  - `cd apps/api && uv run --extra dev ruff check tests/test_security_controls.py`
  - `git diff --check`

Dev deployment:
- Environment: `https://transmuter-dev.ishirock.tech`
- Schema: `transmuter_dev`
- Schema/data SQL applied:
  `supabase/migrations/20260620000001_shared_cost_configurable_allocation_engine.sql`
  `supabase/migrations/20260620000002_harden_shared_cost_allocation_tenant_refs.sql`
- Deployed with:
  `ALLOW_INSECURE_TLS=1 infra/hostinger/deploy-change-to-dev.sh --schema supabase/migrations/20260620000001_shared_cost_configurable_allocation_engine.sql`
- Hardening SQL was applied to `transmuter_dev` through the self-hosted
  Supabase DB container as `supabase_admin`, with
  `search_path=transmuter_dev,public,extensions`, because the default schema
  apply role does not own the existing shared-cost tables.
- Dev was redeployed after hardening with:
  `ALLOW_INSECURE_TLS=1 infra/hostinger/deploy-change-to-dev.sh`
- Initial scripted public validation hit the known immediate `/health` 404
  readiness race after container recreation.
- `ALLOW_INSECURE_TLS=1 infra/hostinger/validate-dev.sh` passed after the dev
  stack settled.
- Prahari hardening dev validation:
  - Catalog check confirmed `shared_cost_*_tenant_fk` constraints on pools,
    rules, runs, allocations, targets, weights, exceptions, audit events,
    periods, scenarios, metrics, and cost categories.
  - Catalog check confirmed same-tenant trigger validation for shared-cost
    pool user refs, run user refs, audit actor refs, and posted cost-line refs.
  - Focused real dev API acceptance passed for
    `test_real_api_executive_control_tower_phase_2a` against ACME3.
- ACME3 seeded in `transmuter_dev` with:
  - `TRANSMUTER_SEED_ORG_SLUG=acme3-transformation-lab`
  - `TRANSMUTER_SEED_ADMIN_EMAIL=admin@acme3-transformation.dev`
- Real dev API acceptance passed:
  - `test_real_api_seeded_dashboard_and_meetings`
  - `test_real_api_executive_control_tower_phase_2a`
- Real dev browser validation passed:
  - `CHROME_BIN=/usr/bin/chromium-browser TRANSMUTER_UI_BASE_URL=https://transmuter-dev.ishirock.tech TRANSMUTER_API_BASE_URL=https://transmuter-dev.ishirock.tech/api TRANSMUTER_E2E_EMAIL=admin@acme3-transformation.dev TRANSMUTER_E2E_PASSWORD=<local-secret> CHROME_DEBUG_PORT=9334 node apps/web/e2e/phase2a-ui-acceptance.mjs`
- ACME3 reconciliation validation passed:
  - 4 FY2028 shared-cost pools.
  - Methods covered: `benefit_weighted`, `equal_split`, `fixed_percentage`,
    `manual_amount`.
  - Shared-cost plan: `1450000.0000`; actual: `1305000.0000`.
  - Control Tower allocated plan: `1450000.0000`.
  - Control Tower net after allocation: `1400000.0004`.
  - Bankable Plan shared-cost inclusion default: `false`.

Schema/data SQL required for production:
- `supabase/migrations/20260620000001_shared_cost_configurable_allocation_engine.sql`
- `supabase/migrations/20260620000002_harden_shared_cost_allocation_tenant_refs.sql`

Production validation:
- Environment: `https://transmuter.ishirock.tech`
- Schema: `transmuter`
- Schema/data SQL applied to production through the self-hosted Supabase DB
  container as `supabase_admin`, with
  `search_path=transmuter,public,extensions`:
  - `supabase/migrations/20260620000001_shared_cost_configurable_allocation_engine.sql`
  - `supabase/migrations/20260620000002_harden_shared_cost_allocation_tenant_refs.sql`
- Production deployment ran with:
  `CONFIRM_PROMOTE=1 infra/hostinger/promote-dev-to-prod.sh`
- Initial scripted public validation hit the known immediate `/health` 404
  readiness race after container recreation.
- `infra/hostinger/validate-prod.sh` passed after the production stack settled.
- Production catalog validation confirmed `shared_cost_*_tenant_fk`
  constraints on pools, rules, runs, allocations, targets, weights,
  exceptions, audit events, periods, scenarios, metrics, and cost categories.
- Production catalog validation confirmed same-tenant trigger validation for
  shared-cost pool user refs, run user refs, audit actor refs, and posted
  cost-line refs.
- Production runtime API validation passed for:
  - `/shared-costs/config` with 9 allocation methods.
  - `/shared-cost-pools` responding successfully for the production ACME
    tenant.
  - `/reports/executive-control-tower` responding successfully for the
    production ACME tenant.
- Production browser validation passed for `/shared-costs` rendering the
  Shared Costs workflow on `https://transmuter.ishirock.tech`.

Operational notes:
- The full ACME3 shared-cost acceptance scenario remains dev-only until
  production demo data is backfilled. Production ACME currently has 0
  initiative dependencies and 0 shared-cost pools, so
  `test_real_api_executive_control_tower_phase_2a` fails on the known
  production seeded-data drift tracked in `#304`, not on deployment/schema
  health.

### 2026-06-20 - Financial Configuration Engine Consolidation

Status: promoted to production

GitHub tracking:
- Issue: `#316`
- PR: `#317`
- Commit:
  - `cd3ba40 feat: consolidate financial configuration engine`

Runtime changes:
- Consolidated cost categories into the tenant-scoped Financial Configuration
  Engine while retaining compatibility facades for legacy financial
  configuration routes.
- Added engine-owned `financial_cost_categories`, `category_id` on
  `financial_cost_lines`, `cost_category_ids` on `financial_bridge_rows`, and
  `initiative_financial_scope`.
- Added tenant-scoped foreign keys, RLS policies, and trigger validation for
  financial metric/category references.
- Updated admin setup, portfolio financial filters, initiative financial scope,
  workbook reload, tenant cleanup, failed-registration cleanup, and ACME
  Bankable Plan documentation.
- Bumped `pydantic-settings` to `2.14.2` to satisfy the dependency audit gate.

Local validation:
- `uv run python -m compileall app/core/auth.py app/routers/platform.py app/services/admin.py app/domain/financials.py app/services/financial.py app/repositories/financial.py app/routers/financials.py app/routers/auth.py app/services/initiative.py app/services/portfolio_workbook.py scripts/seed_enterprise_transformation_scenario.py`
- `uvx pip-audit --strict -r /tmp/transmuter-api-requirements.txt`
- `uv run ruff check app tests`
- `uv run ruff format --check app tests`
- `uv run mypy app`
- `uv run pytest tests/test_financial_dynamic_value_bridge.py tests/test_financial_formula_metrics.py tests/test_financial_portfolio.py tests/test_admin_setup_status.py tests/test_initiative_setup_gate.py tests/test_platform_billing_routes.py tests/test_security_controls.py tests/test_bankable_plans.py -q`
- `npm run build` from `apps/web`
- `git diff --check`

Dev deployment:
- Environment: `https://transmuter-dev.ishirock.tech`
- Schema: `transmuter_dev`
- Deployed with:
  `infra/hostinger/deploy-change-to-dev.sh --schema supabase/migrations/20260619000001_financial_engine_cost_category_consolidation.sql`
- Initial scripted public validation hit the known transient `/health` 404
  readiness race immediately after container recreation.
- `infra/hostinger/validate-dev.sh` passed after the stack settled.
- Real dev API validation passed:
  - `/financial-engine-configuration` returned 10 definitions, 4 scenarios,
    and 8 cost categories.
  - ACME returned 10 initiatives.
  - `ENT-005` Bankable Plan returned current version `2` and 2 history rows.
  - Benefit Tracking yearly rollup returned locked baseline
    `13769999.9988` and actual `12053200.0020`.
- Real dev browser validation passed on:
  - `/dashboard`
  - `/financials`
  - `/financials/initiative-portfolio`
  - `/financials/benefits-register`
  - `/financials/benefit-tracking`
  - `/financials/bankable-plan`

Schema/data SQL applied to dev:
- `supabase/migrations/20260619000001_financial_engine_cost_category_consolidation.sql`

Schema/data SQL required for production:
- `supabase/migrations/20260619000001_financial_engine_cost_category_consolidation.sql`

Production validation:
- Environment: `https://transmuter.ishirock.tech`
- Schema: `transmuter`
- Promotion commit:
  `dacee75 docs: track financial engine consolidation release`
- Schema/data SQL applied to production:
  `supabase/migrations/20260619000001_financial_engine_cost_category_consolidation.sql`
- Initial promotion with `--schema` failed before deployment because host-side
  schema application could not resolve the Docker service hostname `db`.
- Retried schema application with `POSTGRES_DOCKER_NETWORK=supabase-aethos_default`;
  the app DB user could connect but could not create objects in schema
  `transmuter`.
- Applied the SQL successfully through the self-hosted Supabase DB container as
  `supabase_admin`, with `search_path=transmuter,public,extensions`.
- Production deployment then rebuilt/restarted the API and web containers with
  `CONFIRM_PROMOTE=1 infra/hostinger/promote-dev-to-prod.sh`.
- Initial scripted public validation hit the known transient `/health` 404
  readiness race immediately after container recreation.
- `infra/hostinger/validate-prod.sh` passed after the stack settled.
- Real production API validation passed for runtime/schema health:
  - `/financial-engine-configuration` returned 10 definitions, 4 scenarios,
    and 8 cost categories.
  - ACME returned 10 initiatives.
  - Bankable Plan API responded for all 10 initiatives.
- Real production browser validation passed for page rendering on:
  - `/dashboard`
  - `/financials`
  - `/financials/initiative-portfolio`
  - `/financials/benefits-register`
  - `/financials/benefit-tracking`
  - `/financials/bankable-plan`

Operational notes:
- Production ACME demo data is still not at dev parity. `ENT-001` has a locked
  bankable plan v1, but `ENT-002` through `ENT-010` have no locked bankable
  plan history; `ENT-005` does not show the dev v2 rebaseline example.
- Production Benefit Tracking currently reports only the `ENT-001` locked
  baseline (`-37500.0000`) and `0.0000` actuals, while Benefits Register shows
  0 lines for the ACME tenant.
- This is the known production-only seeded-data drift tracked in `#304`, not a
  deployment/schema failure. `#304` was updated with the 2026-06-20 validation
  evidence.

### 2026-06-18 - Initiative Baseline-to-Target P&L Bridge

Status: promoted to production

GitHub tracking:
- Issue: `#312`
- PR: `#313`
- Commit:
  - `1811684 Merge pull request #313 from venkateshbr/feature/312-initiative-pnl-bridge`

Runtime changes:
- Replaced the initiative overview EBITDA bridge with a baseline-to-target
  initiative P&L bridge backed by annual baselines and configurable financial
  values.
- Added `pnl_bridge` to initiative value-bridge responses, including baseline
  year, baseline revenue, baseline gross margin, scenario target values,
  recurring opex, one-off costs, and incremental net run-rate impact.
- Updated the overview bridge rendering to use the new management P&L bridge
  payload and avoid misleading zero-value revenue bars.

Local validation:
- `uv run --extra dev pytest tests/test_initiative_pnl_bridge.py -q`
- `uv run --extra dev ruff check app/domain/financials.py app/services/financial.py tests/test_initiative_pnl_bridge.py`
- `npm run build -- --configuration development` from `apps/web`

Dev deployment:
- Environment: `https://transmuter-dev.ishirock.tech`
- Schema: `transmuter_dev`
- Deployed with `infra/hostinger/deploy-change-to-dev.sh`.
- Initial scripted public validation hit the known transient `/health` 404
  readiness race immediately after container recreation.
- Manual validation passed for local and public `/health` and `/api/health`.
- Real dev API validation passed for ACME `ENT-001`: initiative value bridge
  returned `pnl_bridge`, `baseline_year=2026`, and the expected seven base-case
  bridge steps.
- Real dev browser validation passed on `/initiatives/{ENT-001 id}`: the
  `initiative-pnl-bridge` component rendered FY2026, target revenue, target
  run-rate value, incremental net impact, and a nonblank ECharts canvas.

Schema/data SQL applied to dev:
- None.

Schema/data SQL required for production:
- None.

Production validation:
- Environment: `https://transmuter.ishirock.tech`
- Schema: `transmuter`
- Promotion commit: `1811684 Merge pull request #313 from venkateshbr/feature/312-initiative-pnl-bridge`
- Schema/data SQL applied to production: none.
- Initial scripted public validation hit the known transient `/health` 404
  readiness race immediately after container recreation.
- Manual validation passed for local and public `/health` and `/api/health`.
- Real production API validation passed for ACME `ENT-001`: initiative value
  bridge returned `pnl_bridge`, `baseline_year=2026`, and the expected seven
  base-case bridge steps.
- Real production browser validation passed on `/initiatives/{ENT-001 id}`:
  the `initiative-pnl-bridge` component rendered FY2026, target revenue, target
  run-rate value, incremental net impact, and a nonblank ECharts canvas.

### 2026-06-18 - Benefit Ledger Editor and CSV Import

Status: promoted to production

GitHub tracking:
- Issue: `#306`
- PR: `#307`
- Commits:
  - `8fae6e7 feat: add benefit ledger editor import`
  - `06a2b89 docs: track benefit ledger import release`

Runtime changes:
- Added Benefit Tracking tabs for summary, ledger row editing, and CSV import.
- CSV imports use `initiative_code`, period fields, and `actual_amount`; the
  locked plan amount is derived server-side from the current bankable plan.
- Added ACME production remediation guide and a 240-row monthly import CSV for
  the 2027-2028 benefit realization ledger.

Local validation:
- `uv run --extra dev pytest tests/test_bankable_plans.py tests/test_benefit_realization_ledger.py -q`
- `uv run --extra dev ruff check app/domain/financials.py app/repositories/financial.py app/routers/financials.py app/services/financial.py tests/test_bankable_plans.py tests/test_benefit_realization_ledger.py`
- `npm run build -- --configuration development` from `apps/web`

Dev deployment:
- Environment: `https://transmuter-dev.ishirock.tech`
- Schema: `transmuter_dev`
- Deployed with `infra/hostinger/deploy-change-to-dev.sh`.
- First validation hit a transient public/local readiness race after container
  recreation; the dev compose stack was brought back up and then validated.
- `infra/hostinger/validate-dev.sh` passed for `/health` and `/api/health`.
- Real API import acceptance passed with
  `docs/user-guides/acme-benefit-ledger-import.csv`: `0 created`,
  `240 updated`, `0 errors`.
- Real browser acceptance passed on
  `https://transmuter-dev.ishirock.tech/financials/benefit-tracking` for
  `Summary`, `Ledger Entries`, and `Import` tabs.

Schema/data SQL applied to dev:
- None. Existing `benefit_realization_ledger` schema is reused.

Schema/data SQL required for production:
- None. Existing `benefit_realization_ledger` schema is reused.

Production validation:
- Environment: `https://transmuter.ishirock.tech`
- Schema: `transmuter`
- Promotion commit: `39ec56c feat: add benefit ledger editor import`
- Schema/data SQL applied to production: none.
- `infra/hostinger/validate-prod.sh` passed for `/health` and `/api/health`.
- Real production browser validation passed for
  `/financials/benefit-tracking`, including `Summary`, `Ledger Entries`, and
  `Import` tabs.
- Production browser validation intentionally did not create, edit, delete, or
  import ledger rows; founder manual/import testing remains the next step.

### 2026-06-18 - Pipeline Stage Normalization and Dynamic Stage Dashboard

Status: promoted to production

GitHub tracking:
- Issue: `#299`
- PR: `#300`
- Issue: `#301`
- PR: `#302`
- Commits:
  - `bcfb079 fix: normalize initiative pipeline stages (#300)`
  - `0d71979 fix: make dashboard stages tenant-configured (#302)`

Runtime changes:
- Deduplicate Initiative Pipeline stage options so one stored stage renders one
  stage group.
- Normalize the ACME/demo active portfolio from legacy `in_progress` to the
  configured governance stage `executing`.
- Update ACME seed defaults so future seeded enterprise initiatives use
  `executing`.
- Build dashboard stage filters and `pipeline_by_stage` from the full configured
  gate order, including the initial `from_stage`.
- Treat tenant-configured terminal stages such as ACME `realized` as terminal
  for stage-gate waterline grouping.

Dev deployment:
- Environment: `https://transmuter-dev.ishirock.tech`
- Schema: `transmuter_dev`
- Validated health: `/health`, `/api/health`
- Validated ACME API state: 10 initiatives, all with `stage=executing`
- Validated dashboard API state: ACME stages appear as `identified`,
  `validated`, `planned`, `committed`, `executing`, `realized`, with 10
  initiatives in `executing`.
- Validated browser scenario: annual baseline / Initiative Portfolio acceptance
  scenario now asserts one pipeline stage group with `data-stage-id=executing`.

Schema/data SQL applied to dev:
- `supabase/migrations/20260618000001_normalize_legacy_in_progress_stage.sql`

Schema/data SQL required for production:
- `supabase/migrations/20260618000001_normalize_legacy_in_progress_stage.sql`

Production validation:
- Environment: `https://transmuter.ishirock.tech`
- Schema: `transmuter`
- Promotion commit: `9e6a8e8 docs: update release manifest for stage promotion (#303)`
- Schema/data SQL applied to production:
  `supabase/migrations/20260618000001_normalize_legacy_in_progress_stage.sql`
- Validated health: `/health`, `/api/health`
- Validated ACME API state: 10 initiatives, all with `stage=executing`
- Validated dashboard API state: `pipeline_by_stage` contains the configured
  ACME order `identified`, `validated`, `planned`, `committed`, `executing`,
  `realized`, with 10 initiatives in `executing`.
- Validated browser state: `/initiatives/pipeline` renders one
  `data-testid=pipeline-stage-group` with `data-stage-id=executing` and the
  subtitle `10 initiatives across 1 stage`.

Operational notes:
- The first promotion attempt with `--schema` failed before deployment because
  host-side `psql` could not resolve the Docker service hostname `db`.
- The SQL was applied through the self-hosted Supabase DB container as
  `supabase_admin`, with `search_path=transmuter,public,extensions`; it updated
  10 production initiatives.
- The subsequent production deploy rebuilt/restarted the API and web containers.
  The script exited on the known public validation 404 path after containers were
  healthy; manual health/API/browser validation passed.
- The broad annual-baseline production E2E surfaced an unrelated seeded baseline
  lock mismatch, tracked separately as `#304`.

### 2026-06-18 - ACME Platform Improvements and Initiative Portfolio

Status: promoted to production

GitHub tracking:
- Platform improvement PRs: `#283`, `#293`
- Initiative Portfolio PR: `#296`
- Release manifest tracking issue: `#297`
- Production commit: `47cbce8 feat: add initiative portfolio dashboard (#296)`

Runtime changes:
- Added benefits realization governance and Benefits Register.
- Added Initiative Portfolio dashboard under `Dashboard > Initiative Portfolio`.
- Fixed initiative baseline visibility in initiative financials and edit screens.
- Added portfolio initiative API endpoint and frontend report.

Dev deployment:
- Environment: `https://transmuter-dev.ishirock.tech`
- Schema: `transmuter_dev`
- Validated health: `/health`, `/api/health`
- Validated ACME scenario: annual baseline / Initiative Portfolio acceptance
  scenario passed for 10 initiatives.

Schema SQL applied to dev:
- `supabase/migrations/20260617000003_benefit_validation_register.sql`
- `supabase/migrations/20260617000004_harden_benefit_validation_event_rls.sql`

Schema SQL applied to production:
- `supabase/migrations/20260617000003_benefit_validation_register.sql`
- `supabase/migrations/20260617000004_harden_benefit_validation_event_rls.sql`

Production validation:
- Environment: `https://transmuter.ishirock.tech`
- Schema: `transmuter`
- Health checks passed: `/health`, `/api/health`
- Frontend bundle confirmed: `main-VLNBSQLQ.js`
- Initiative Portfolio route confirmed:
  `/financials/initiative-portfolio`
- Schema parity confirmed for:
  - 14 benefit-line validation columns,
  - `financial_benefit_line_validation_events`,
  - `fblve_select` and `fblve_insert` RLS policies,
  - benefit validation and handoff indexes.

Operational notes:
- Initial generic production schema apply failed because the configured app DB
  connection was not the owner of existing Supabase-owned tables.
- The SQL was applied through the self-hosted Supabase DB container as
  `supabase_admin`, with `search_path=transmuter,public,extensions`.
- No additional schema SQL is pending for the Initiative Portfolio PR itself.
