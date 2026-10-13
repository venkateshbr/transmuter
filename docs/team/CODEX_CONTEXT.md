# Codex Context - Transmuter

Last updated: 2026-10-13

This file captures durable working context for future Codex sessions. It supplements
`AGENTS.md`, `docs/team/SDLC_PROTOCOL.md`, and `team/DESIGN_SYSTEM.md`; it does not
replace them.

## Verified review state — 2026-10-13

- Governing baseline [#600](https://github.com/venkateshbr/transmuter/issues/600); evidence `docs/team/RELEASE_BASELINE_REVIEW_2026_10_12.md`. Original work is preserved and merged through PRs #606/#612/#613/#614/#616.
- Baseline publication record: [v1.4.1](https://github.com/venkateshbr/transmuter/releases/tag/v1.4.1). The release workflow requires successful CI and public development acceptance for the exact main SHA before publishing immutable images and digests. Use that record and #600 for the final source/provenance links.
- Latest fresh isolated `scripts/local/test.sh` passed: 84-table/zero-drift audit,747 Python checks,18 real HTTP checks, TypeScript/build, broad workflows,nine roles and three native headed Chrome journeys in 19.6 seconds. Additional31 signed running-API billing isolation checks passed; configured mypy for 135 files passed.
- Financial, frontend, dependency, privacy, RLS and schema-copy repairs are merged. The isolated clone restored84 tables with zero table-ACL differences and no source-schema function paths.
- Hostinger immutable rollout verified at `8d1915c2fa714597608100ee5c6f7548f9ede9fa`; final documentation/workflow revisions require the same exact-source build/deploy/acceptance gates. Dev has84/84 RLS tables, identical canonical table names and NUMERIC(15,4) money fields. Three reviewed migrations applied once in one transaction; backup details are in the release manifest. Never repeat SQL for documentation-only redeployments.
- Docker Manager may recreate Hermes. Its image, effective configuration and persistent named volume were verified unchanged; the helper enforces configuration/mount fingerprints and health, permitting expected container recreation.
- Production `transmuter-hostinger` remains stopped/public404. Do not restart/promote without reviewed readiness and explicit founder instruction. #604 tracks reconciliation.
- Real headed Stripe test-mode checkout and chosen-password login passed. Native portal cancellation scheduled period-end cancellation; its actual signed event persisted. Owned immediate cleanup cancellation reached the real API with identity preserved; exact-slug browser deletion and fresh-login denial passed in 4.4 seconds. All five owned sessions were disposed (four paid subscriptions/customers, one unpaid expired checkout). New server-owned intent origin/schema rejects cloned or unbound ownership before writes (#615). Shared merchant branding and legacy reconciliation are tracked in #617; global provider settings were not changed. Resend delivery and Microsoft connected-provider acceptance are not claimed.
- Current development Stripe test webhook is `https://transmuter-dev.ishirock.tech/api/billing/webhook`, enabled for checkout completion and subscription updated/deleted. A real owned event resend returned public HTTP200 with billing hashes/organization inventory unchanged; signing secret remains only in private runtime configuration. Other app endpoints were unchanged.
- Credentials/runtime env/test artifacts/graph output remain ignored. Local tests use only generated local Supabase keys, never remote dev/prod; public acceptance uses a separate deterministic synthetic development tenant and protected GitHub environment secrets.

## Earlier launch and release history

- First release snapshot is committed as `3ab8dcb` and tagged `v0.1.0`.
- Dashboard value matrix work is committed after the release tag as `9015e86`.
- The pre-review release tag is `v1.4.0` at commit `32a123a`. It is the clean baseline
  created before tenant-native Microsoft consent issue `#536` and PR `#545`.
- Pre-dashboard-reorganization baseline is tagged and published as `v1.2.0` at
  commit `37f09dac88262478ec20217ee60a7abc052e0c38`. Dashboard improvements are
  developed on `feat/462-dashboard-improvements` under umbrella issue `#462`.
- The historical `v0.3.1` release includes the Alchemist workbook/dashboard
  acceptance test updates and the CI/CD pipeline gates from issue #77.
- Shared Costs configurable allocation engine is promoted to production from
  app commit `31c8805`, with the docs-only release-manifest update at
  `b7c32e3`.
- Hostinger production Docker project uses API image `transmuter-api:hostinger`
  and web image `transmuter-web:hostinger`.
- Hostinger dev Docker project uses API image `transmuter-api:hostinger-dev`
  and web image `transmuter-web:hostinger-dev`.
- Historical pre-review application head was `f2ce537` in development and
  `4860a8a` in production. Development is the only environment authorized for
  issue `#536`; production must remain unchanged until the founder explicitly
  requests promotion. Dev includes the Dashboard/Operations reorganization, the
  dependency-aware Roadmap Explorer Gantt, the three-discipline operating
  navigation, dependency-aware financial metric deletion, and the tenant-owned
  `financial-v2` starter metric catalogue. Dev now also limits the consolidated
  in-product guides to platform administrators, publishes the Microsoft 365
  connector runbook, and performs complete tenant deletion through an atomic
  organization aggregate-root cascade with dynamic schema inventory and
  explicit Supabase Auth cleanup status. Dev also publishes the comprehensive
  Platform Design and Traceability Guide as a fourth platform-admin-only guide
  in its own Design collection; production remains on the earlier launch state.
  Both environments include the five-tenant launch fixes, native meeting/browser
  acceptance, authenticated export and template-upload browser fixes, and the
  initiative Annual Baseline editor required for the ACME end-to-end demo, the
  sequential strategic-parameter persistence fix from issue `#422`, plus the
  earlier Microsoft Graph isolation controls. Production promotion completed
  on `2026-07-16` after the two required migrations were applied offline.
- Tenant-native Microsoft 365 consent is deployed and accepted in development
  under issue `#536` / PR `#545`. The multitenant SaaS application ID and secret
  remain protected environment configuration; each Transmuter tenant now owns
  its canonical Entra Directory ID in RLS-controlled storage and authorizes its
  own organizer. The callback derives from `APP_PUBLIC_URL` and the exact seven
  delegated scopes are code-owned. Real dev acceptance passed canonical-ID
  validation, tenant-admin configuration, PMO denial, second-tenant isolation,
  PKCE/form-post tenant authority, Admin UI, and WCAG checks. Migration
  `20260810000001_tenant_native_microsoft_graph.sql` is applied only to
  `transmuter_dev`; production is unchanged.
- Customer-managed Microsoft Entra application credentials (BYOA) are a
  deferred enterprise connector mode under issue `#546`. Current testing must
  use the shipped Transmuter-managed multitenant application: common client
  credential per environment, with tenant-specific Directory ID, local service
  principal/consent, authority, organizer, grants and encrypted tokens.
- Microsoft connector documentation reconciliation PR `#547` is deployed in
  the development API image `transmuter-api:hostinger-dev-74bc297`. Hostinger
  action `108606517` retained the prior image, so the API-only VPS fallback was
  used without restarting web or Hermes and without changing schema/data.
  Deployed guide hashes and real Platform Admin/tenant-denial browser acceptance
  passed. The repository-root ignored platform-admin password fixture is stale;
  do not treat it as a product login failure or rotate an account merely to make
  local automation pass.
- Functional remediation is deployed to development under PR `#525`. The
  `ai_copilot_actions` migration is applied only to `transmuter_dev`; the API
  now supports tenant-scoped cancellation and atomic, exactly-once confirmation.
  Active finance paths project from the clean metric-value model without
  querying removed `financial_entries`, required semantic-role gaps are visible,
  Control Tower arithmetic is backend authoritative, meeting-minutes claims are
  grounded to safe transcript segments, pipeline ordering/pagination/archive
  states are deterministic, and dashboard/Roadmap interactions expose explicit
  accessible state. Public real API and browser acceptance passed. The normal
  Hostinger Docker Manager retained stale source-built images, so the exact
  pushed commit was rebuilt through the documented VPS-local fallback while
  preserving the dev environment and volumes. Production was not touched.
- The platform-admin-only guide release is deployed at `168cb61`. Hostinger
  Docker API actions `108439584`, `108439649`, `108439697`, and `108440837`
  reported success but retained the existing source-built containers. The
  exact pushed bundle was therefore rebuilt through the documented VPS-local
  fallback, preserving `/docker/transmuter-dev/.env`, named volumes, and the
  external `transmuter_dev` database. Public health and focused deployed
  Playwright authorization acceptance passed. Production was not touched.
- Complete tenant deletion is deployed at `93ec17d`; migration
  `20260809000001_atomic_tenant_deletion.sql` is applied only to
  `transmuter_dev`. Real browser/API/database acceptance deleted a newly seeded
  disposable tenant across all 80 true tenant tables and Supabase Auth. The
  protected `ishirock` and `qa-e2e-20260712-acme-global-manufacturing` tenants
  remained present, and production was not touched.
- The Platform Design and Traceability Guide is deployed at `ad06adc` under
  issue `#513` / PR `#515`. Hostinger action `108466317` reported success while
  its private clone failed; the VPS-local fallback rebuilt the exact source.
  That work also corrected fallback staging of `docs/` and safe dotenv parsing.
  Read-only architecture audit found canonical `ai_copilot_actions` absent from
  both deployed schemas; follow-up is issue `#514`. No schema was changed and
  production was not touched.
- The latest dev tenant-owned-metric-catalogue action is `108381706`; migration
  `20260808000004_tenant_owned_financial_metric_catalog.sql` is applied only to
  `transmuter_dev`. The prior financial-metric-deletion action is `108368538`; its schema and
  initial application action is `108367914`. The prior dev
  operating-navigation action is `108336503`; the Roadmap Explorer correction
  action is `108333564`; the initial
  Roadmap Explorer action was `108325741`; the prior
  dashboard deployment action is `108319254`; the recorded
  production environment action remains `104399490`. Earlier actions preserved the deployed application
  commits while updating rotated database references. The production code
  deploy action for exact merge `4860a8a` was `104398414` and the reviewed
  Graph-scope correction action was `104398440`.
- Residual functional hardening is deployed to development under issue `#526`
  and PR `#535`. It provides a secret-free Microsoft readiness API/Admin panel,
  honest payback loading/error/empty states with reporting provenance, and a
  protected real development axe/Playwright keyboard gate. Real acceptance
  passed on the seeded five-tenant ACME administrator: Dashboard, Roadmap,
  pipeline, payback, and Admin scans had zero configured WCAG violations,
  keyboard assertions passed, the API returned 7 exact Microsoft scopes and 11
  governed payback rows, and a real viewer received `403`. Microsoft remains
  disconnected pending external Entra registration/organizer consent. Hostinger
  action `108592691` retained stale images, so the VPS-local fallback rebuilt
  uniquely tagged dev images while preserving environment, volumes, Hermes,
  and schema. No migration or production action occurred.
- Hostinger VPS / domain context:
  - Primary domain owned for the VPS: `ishirock.tech`.
  - VPS hostname: `srv1695814.hstgr.cloud`.
  - VPS public IP: `76.13.208.106`.
  - Public app hostname: `https://transmuter.ishirock.tech`, routed through
    Traefik to the Hostinger web container.
  - Local Supabase Docker instance is exposed at `https://supabase.ishirock.tech`.
  - Runtime Supabase selection is controlled by `SUPABASE_TARGET=cloud|local`.
    Hostinger primary runtime should use `local` with
    `DATABASE_LOCAL_URL` search path `transmuter,public,extensions`; Cloud remains
    the fallback/demo target.
  - Hostinger deployment runbook: `docs/team/HOSTINGER_VPS_DEPLOYMENT.md`.
  - Hostinger source compose template in the repo: `docker-compose.hostinger.yml`.
  - The running self-hosted Supabase compose source is pinned without secrets at
    `infra/hostinger/supabase-aethos-compose.yml`; runtime values remain only in
    the saved Hostinger project environment.
  - Hostinger remote deploy script: `infra/hostinger/deploy-remote.sh`.
  - `infra/hostinger/deploy.sh` is legacy VPS-local fallback only.
  - Hostinger API deploys fetch the pushed GitHub commit/compose file; local
    uncommitted changes are not deployable through the API.
  - Default dev deployment command for every feature/fix:
    `infra/hostinger/deploy-change-to-dev.sh`.
  - If a feature/fix includes database changes, apply explicit SQL to the dev
    schema during dev deploy with
    `infra/hostinger/deploy-change-to-dev.sh --schema path/to/change.sql`.
  - Dev environment uses `https://transmuter-dev.ishirock.tech`, compose project
    `transmuter-dev-hostinger`, images `transmuter-api:hostinger-dev` /
    `transmuter-web:hostinger-dev`, host bind `127.0.0.1:4302`, and Supabase
    schema `transmuter_dev`.
  - Production promotion command is
    `CONFIRM_PROMOTE=1 infra/hostinger/promote-dev-to-prod.sh`; if schema SQL is
    required, pass `--schema path/to/change.sql` so it applies to production
    schema `transmuter` before deployment.
  - Dev-to-production release tracking lives in
    `docs/team/RELEASE_MANIFEST.md`. Update it before promotion with the PR,
    commit, dev validation, schema SQL, and production validation result.
  - Cloud-to-local Supabase schema migration script:
    `infra/hostinger/migrate_supabase_schema_to_transmuter.sh`.
  - When the user asks to build, test, and deploy, deploy to dev through
    `infra/hostinger/deploy-change-to-dev.sh` after the commit is pushed, then
    validate the real public dev domain `https://transmuter-dev.ishirock.tech`.
    Promote production only after review/merge and explicit confirmation.
  - Post-deploy validation should include `https://transmuter.ishirock.tech/health`,
    `https://transmuter.ishirock.tech/api/health`, login through the browser,
    and the touched real workflows on the public domain.
  - Hostinger `worker` is opt-in via Compose profile `worker`. The current
    cloud Supabase direct DB hostname resolves IPv6-only from this VPS, so the
    Procrastinate worker should not be started until an IPv4-capable Postgres
    pooler/direct URL is configured.
- Frontend runtime config should point to `/api`; the web nginx container proxies
  that path to the Docker Compose API service at `http://api:8001`.
- Current public app and Stripe webhook traffic use the same-origin Hostinger
  hostname `https://transmuter.ishirock.tech`; no separate public API hostname
  is required for normal operation.

## Knowledge Graph And Agent Memory

- Graphifyy is installed for this repository. The local generated graph lives at
  `graphify-out/` and is intentionally ignored by git because it is generated
  source-derived context.
- Current graph baseline was refreshed after production merge `4860a8a` and the ACME guide
  acceptance documentation with `graphify update .`;
  it contains the code/navigation graph used by `graphify query`, `graphify path`,
  and `graphify explain`.
- Agents should use the graph before broad source searches when
  `graphify-out/graph.json` exists. For example:
  `graphify query "How is Stripe billing configured?"`.
- After code or agent-context documentation changes, run `graphify update .` so
  the local knowledge graph stays current. The command is AST/code-only and has
  no API token cost.
- Local git hooks are installed with `graphify hook install`; every clone or
  agent machine should run that once so post-commit and post-checkout refreshes
  keep the graph aligned with commits. If work is not committed yet, run
  `graphify update .` manually before final review.
- If the graph becomes stale or missing, regenerate it with `graphify update .`.
  Full semantic extraction for docs/papers/images should only be enabled with an
  explicit approved LLM backend/API key decision.

## Product Direction

- Transmuter is a multi-tenant enterprise transformation SaaS platform.
- Public homepage should describe the enterprise transformation platform, value add,
  benefits, and mock case studies.
- Signup flow is public homepage -> Get Started -> subscription checkout -> tenant
  provisioning -> initial admin setup.
- Stripe sandbox is used for onboarding regression; do not persist or print Stripe
  secrets in docs or responses.
- Product catalog direction:
  - Starter tier for fewer than 50 users.
  - Growth tier for 50-100 users.
  - Enterprise tier for more than 100 users, contact sales.

## Roles And Tenancy

- Platform admin can view tenant signups, billing status, and delete demo tenants.
- Current platform admin operator email is `venkatesh@ishirock.com`; API startup
  idempotently ensures that Supabase Auth user has platform-admin app metadata
  when `PLATFORM_ADMIN_BOOTSTRAP_ENABLED=true`.
- Ordinary-user authorization is immutable and schema-scoped in Supabase
  `app_metadata`: dev uses `transmuter_authorization_transmuter_dev` and
  production uses `transmuter_authorization_transmuter`. The API and RLS both
  require exact active canonical `users` row parity for subject, tenant, and
  role. Never restore tenant/role authorization to `user_metadata`.
- The self-hosted `public` schema has no Transmuter `users` table or identity
  helpers. Only `transmuter_dev` and `transmuter` are application authorization
  surfaces on this instance.
- Dev and production share one Supabase Auth directory. Application
  authorization is isolated by scoped claims, but credentials, sessions, and
  service-role administration remain shared until separate Auth projects are
  introduced.
- Tenant administrator role (`tenant_admin`) configures tenant master data,
  users, access, dashboard configuration, and billing portal access.
- Supported tenant roles:
  - `transformation_office`: full tenant and portfolio permissions.
  - `tenant_admin`: users, access, tenant setup, dimensions, dashboard setup,
    governance configuration, and billing portal access.
  - `pmo_lead`: governance, meetings, actions, milestones, risks, KPIs, and
    program cadence.
  - `finance_lead`: financial configuration, initiative financials, benefit
    validation, shared costs, bankable plans, actuals, and benefit tracking.
  - `workstream_lead`: assigned-workstream visibility and execution evidence.
  - `initiative_owner`: owned-initiative master data, execution evidence,
    status, and financial assumptions.
  - `business_benefit_owner`: portfolio visibility plus benefit realization
    evidence and ledger updates.
  - `executive_sponsor`: read-only executive portfolio and financial views.
  - `viewer`: read-only management portfolio and dashboard access.
- RBAC must be enforced in the API; UI affordances should also hide forbidden actions.

## Stripe And Webhooks

- Stripe checkout and webhook flow has been tested through the public Hostinger
  hostname.
- The current baseline test endpoint is `https://transmuter-dev.ishirock.tech/api/billing/webhook`. The historical production endpoint is not promoted or re-enabled by this review.
- Stripe events handled include checkout completion and subscription updates/deletes.
- Use test card `4242 4242 4242 4242` only in sandbox regression runs.
- Payment, auth, webhook, tenant provisioning, and RBAC changes require Prahari review.

## Dashboard And Financials

- Financial data must use PostgreSQL `NUMERIC(15,4)`, Python `Decimal`, and JSON
  string values.
- The Dashboard menu has three decision surfaces: Operational Dashboard,
  Financial Dashboard, and the unchanged Initiative Portfolio.
- All entry and maintenance workflows belong under Operations, including the
  Benefit Ledger, Benefits Register, Bankable Plans, Waterline & Target Locks,
  Shared Costs, delivery controls, gate approvals, and meetings.
- Operational and Financial dashboards support personal and tenant role-default
  widget layouts. Users can drag to reorder, use accessible move controls, cycle
  widget widths, hide optional widgets, save/reset personal layouts, and—when
  authorized—publish a role default. Required decision widgets remain visible.
- The canonical dashboard architecture and acceptance plan is
  `docs/team/DASHBOARD_OPERATIONS_REORGANIZATION.md`.
- The platform-admin-only in-product guide library is consolidated to
  Administration, User Operations, Dashboard & Reporting, and Platform Design
  & Traceability guides in `docs/user-guides/`.
- Dashboard values must reconcile to initiative financial entries and value bridge
  totals.
- Workstream x tag value matrix requirements:
  - Rows are workstreams.
  - Columns are initiative tags such as Automation, Offshoring, Commercial, Other.
  - Configurable target year.
  - Values show gross margin uplift base-high ranges.
  - Cells are clickable and show contributing initiatives.
  - Footer shows portfolio totals and existing value bridge context.

## Design Direction

- Use `skills/transmuter-frontend-design/SKILL.md` and `team/DESIGN_SYSTEM.md` for
  every frontend change.
- Visual direction is A&M-inspired without copying A&M proprietary assets:
  deep navy, steel blue, light blue accents, white/grey surfaces, Libre Franklin,
  square structural geometry, thin dividers, restrained shadows, dense executive
  layouts.
- Avoid purple/lavender/violet palettes, decorative blobs/orbs, and generic rounded
  SaaS styling unless already required by the component contract.

## Regression Notes

- Reusable Stripe onboarding regression scenario lives at
  `docs/team/STRIPE_ONBOARDING_E2E_REGRESSION.md`.
- Known follow-up issues from live E2E:
  - #125: platform tenant deletion modal overflow at smaller viewports.
  - #126: tighten RBAC UI affordances and forbidden initiative detail state.
  - #127: dashboard workstream by tag value matrix.
- Known production demo-data drift:
  - #304: production ACME is not yet at dev ACME3 parity. Shared Costs schema,
    API, and UI are live in production, but the full 4-pool FY2028 ACME3 shared
    cost acceptance scenario is dev-only until production demo data is
    backfilled.
- Current launch follow-ups:
  - `#413` / `#420`: the dedicated ACME guide passed all 20 scenarios in one
    external headed browser session on deployed `1c5f184`; the temporary
    initiative and Saturday meeting were removed through Admin and the Pipeline
    returned to ten initiatives. The work was promoted in `4860a8a`.
  - `#421`: the fresh-tenant setup guide passed in one external headed Chromium
    worker on deployed `e5a769d`: Stripe sandbox provisioning, first login,
    strategic and financial setup, five gates, ten people, ten guided
    initiatives, representative value/delivery/governance records, four locked
    Shared Costs runs, 21 current routes, board-pack export, and exact-slug
    Platform cleanup. The 4.1-minute run had no browser page or observed server
    errors. The work was promoted in `4860a8a`.
  - `#422`: the fresh browser run exposed and fixed an Admin strategic-parameter
    save race that could restore stale settings after a successful save. The
    frontend build, deployed browser persistence test, and full fresh-tenant run
    passed on `e5a769d` and was promoted in `4860a8a`.
  - `#216`: app-owned invite/password lifecycle passed in external headed Chrome
    with a real delivered Resend setup link, forced password change, restoration,
    resend/revoke, and final zero-invite reset; promoted in `4860a8a`.
  - `#220`, `#389`, `#390`: Microsoft Graph production consent and live
    invite/transcript acceptance remain open. Dev is migrated to the hardened
    schema on `7c60fbc`, intentionally disconnected, and verified at zero Graph
    connections. Its callback, client, secret, exact seven-scope list, and
    encryption key are isolated. Production is on `4860a8a` with the exact
    reviewed seven-scope list and remains deliberately disconnected. Redacted
    Entra callback-registration proof, fresh organizer consent, live invite/join
    refresh, and transcript acceptance remain unavailable and open.
  - `#224`: Admin bulk-meeting cleanup passed in deployed headed Chrome with two
    selected series and final zero meeting/session/agenda/action state; promoted
    in `4860a8a`.
  - `#423`: database owner credentials were rotated after one appeared in
    private diagnostic output during the production migration. Saved Supabase,
    dev, and production references and the compose-managed internal roles were
    rotated together; Supabase Auth/REST, public dev/production validators, and
    repeated headed production browser acceptance passed afterward. No
    credential material is committed.
- `scratch/` contains local helper scripts and should not be included in release
  commits unless explicitly requested.
