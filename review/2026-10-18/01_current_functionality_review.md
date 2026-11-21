# Current Functionality Review — Transmuter

Review date: 2026-10-18 · Branch `main` at `905c714` (clean) · Method: static reading of the repository by four inventory agents (API, schema, frontend, AI) and the reviewer, cross-checked against `docs/team/ARCHITECTURE.md`, `docs/team/CODEX_CONTEXT.md` and `docs/team/SECURITY_AUDIT.md`. No environment was run. Every statement cites a file; where a capability does not exist, that is stated.

Companion documents: `02_code_review.md` (defects), `03_security_review.md` (security findings), `04_template_review.md` (the workbook), `05_gap_analysis_and_impact.md`, `06_implementation_plan.md`.

---

## 1. The platform at a glance

Transmuter is a multi-tenant "value creation platform" for transformation offices: an initiative portfolio with stage-gate governance, a configurable financial engine (benefits, costs, scenarios, bankable plans, benefit realisation), meetings and action tracking, dashboards and executive reports, and an AI assistant with human-in-the-loop (HITL) writes.

```
Angular 21 SPA (apps/web, ~36k TS lines, 100 components/services)
   │ REST (Bearer JWT; nginx proxies /api → api:8001 in Docker)
FastAPI 0.115 (apps/api, ~85k Python lines; 26 routers, 311 routes;
   router → service → repository; supabase-py over PostgREST)
   │ user-JWT client (RLS enforced) by default; service-role client on reviewed paths
Supabase PostgreSQL 15 — 84 tables, all tenant_id + RLS, schema per environment
   │
OpenRouter (anthropic/claude-sonnet-4-6 via PydanticAI) · Langfuse · Logfire · Sentry
Stripe (billing) · Microsoft Graph (meetings, tenant-native consent) · Resend (email)
Optional Hermes agent runtime (read-only tools over a private broker)
Procrastinate (one scheduled job: daily status nudges)
```

| Dimension | Count | Source |
|---|---|---|
| Routers / routes | 26 / 311 (`financials.py` 73, `meetings.py` 38, `executive_control.py` 30, `initiatives.py` 22) | `apps/api/app/main.py`, `routers/*` |
| Tables | 84 (85 created, `financial_entries` dropped) — all with RLS, all tenant-scoped except `organizations` | `supabase/migrations` (60 files, 8,096 lines) |
| Roles / capabilities | 9 roles × 19 capabilities (API) / 18 (web) | `core/rbac.py`, `core/rbac/operating-model-permissions.ts` |
| Angular routes | 40+ lazy routes | `app.routes.ts` |
| Largest files | `services/financial.py` 7,478 lines; `admin.component.ts` 2,804; `financials-tab.component.ts` 2,732; `dashboard.component.ts` 1,763 | wc |
| Tests | 86 backend test modules (unit, TestClient, real-API acceptance); 13 web spec files (49 cases); 9 Playwright specs + 7 Node acceptance runners | `apps/api/tests`, `apps/web/e2e` |

## 2. Tenancy, identity and authorisation

**Tenancy.** Every table except `organizations` carries `tenant_id` with an `ON DELETE CASCADE` FK enforced by migration `20260809000001` (which fails deployment if any tenant table lacks it). RLS helpers `current_tenant_id()` and `current_user_role()` (rewritten in `20260711000001`) resolve from the active `users` row and accept only JWT `app_metadata.transmuter_authorization_<schema>` claims that match it. Composite `(tenant_id, id)` FKs protect financial, shared-cost and integration children; a `guard_operating_tenant_references` trigger covers the remaining id-only FKs on 31 tables (`20261012000002`).

**Identity.** `get_current_user` (`core/auth.py`) accepts a legacy app JWT or a Supabase access token, loads the canonical `users` row with the service-role client, enforces claim parity, blocks deactivated/ghost users and forces password change when required. Platform administrators are recognised by an email allowlist plus `app_metadata` and operate with the zero-UUID pseudo-tenant on `/platform/*` only.

**RBAC.** Nine operating-model roles (`transformation_office`, `tenant_admin`, `pmo_lead`, `finance_lead`, `workstream_lead`, `initiative_owner`, `business_benefit_owner`, `executive_sponsor`, `viewer`) map to capabilities such as `portfolio.view`, `initiatives.manage_all|_assigned|_workstream`, `financials.manage|_assigned`, `benefits.validate`, `benefits.realize`, `shared_costs.manage`, `governance.manage`, `tenant_setup.manage`, `users.manage`, `program_cadence.manage`, `execution_evidence.*`, `audit_log.view`. Enforcement exists at three layers: Angular route data and in-component checks; FastAPI `assert_can_*` helpers (tenant-wide and record-scoped, returning 404 for hidden records); and PostgreSQL `app_can_*` functions used by permissive policies (`20260629000001`) plus RESTRICTIVE `operating_model_*` policies (`20261012000002`). After the last migration no authenticated write is gated by `tenant_id` alone. No roles table exists; roles are a CHECK constraint on `users.role`.

## 3. Functional modules

### 3.1 Initiatives and pipeline
- Initiative master data (`initiatives`): code, name, workstream, business units (M:N), owner, group owner, type (`revenue_growth`, `cost_reduction`, `cost_avoidance`, `compliance`, `capability_building`), impact type, theme, country, tag (tenant-defined), priority, RAG, stage (tenant-defined via `stage_gate_definitions`), narrative (`summary`, `context_problem`, `value_logic`, `dependencies_text`, `lessons_learned`), `benefit_confidence`, `realization_status`, dates, deterministic pressure score, archive.
- Create paths (`create-initiative.component.ts`): a four-step guided form with AI narrative and HITL KPI/risk/milestone suggestions (`POST /initiatives/intake/{narrative,suggestions,create}`), or an XLSX template upload with preview (`POST /initiatives/import/preview`, `/import`). Creation is blocked until tenant setup (business units, workstreams, gates, criteria, users) is complete.
- Pipeline and matrix views with filters persisted in query params, CSV export, archive/restore; initiative detail with ten tabs (Overview, Financials, Milestones, KPIs, Risks, Dependencies, Status, Governance, Team, Summary) and a 12-sheet XLSX export/import per initiative.
- Dependencies between initiatives (`initiative_dependencies`) feed the Roadmap Gantt.

### 3.2 Governance
- Tenant-defined stage gates (`stage_gate_definitions`, seeded five gates identified → validated → planned → committed → executing → realized, up to ten), gate criteria, submissions with criteria snapshots and approver roles, decisions (`PATCH /governance/submissions/{id}/decide`).
- Bankable plan governance: a locked value snapshot per initiative on gate approval (`bankable_plans`, INSERT-only), governed rebaseline requests routed through gate submissions, baseline lock gates for annual baselines, workstream target locks (`workstream_target_locks`) with included/excluded initiatives (the "waterline").

### 3.3 Financial engine (the module the new work must extend)
- **Configuration** (`/admin/financial-engine/*`, Admin → Financial Configuration, five sub-tabs): tenant-owned metric definitions (`financial_metric_definitions`: key, value type, aggregation incl. Decimal-only formulas, rollup type, benefit class, semantic role, provenance), scenarios (`financial_scenarios`: `baseline`, `plan_base`, `plan_high`, `actual`), cost categories (`financial_cost_categories`), value-bridge rows, custom attribute definitions for benefit and cost lines, reporting settings (`reporting_currency`, `fiscal_year_start_month`, inflation mode). A versioned starter catalogue (`financial-v2`: revenue baseline, gross-profit baseline, revenue uplift, gross-profit uplift, cost savings, derived targets and margins) installs once per tenant.
- **Initiative financials** (`financials-tab.component.ts`, Handsontable grid): benefit lines referencing a metric (`financial_benefit_lines`, with confidence, phasing, validation workflow draft → submitted → finance-validated/rejected, finance handoff), monthly metric values per scenario (`financial_metric_values`), cost lines with category, period, plan/actual, recurrence and inflation (`financial_cost_lines`, initiative-scoped), cell assumptions, per-initiative annual baselines, forecasts, scenario summary, break-even and P&L bridge. Per-initiative XLSX export/import of the grid (fixed 27-column legacy layout).
- **Portfolio reporting** (read-only, `assert_can_view_portfolio`): portfolio financials by granularity/year/filters, contributors drill-down, value ramp, value bridge, investments and payback, initiative portfolio with baseline reconciliation, benefits register, board-pack XLSX.
- **Benefit realisation**: a ledger of bankable-plan amount vs actual by period (`benefit_realization_ledger`) with CSV import keyed by initiative code, summary roll-ups, and the Benefit Tracking page.
- **Shared costs**: tenant-level cost pools allocated to initiatives by configurable rules (nine methods, nine target dimensions), previews, approved/locked/posted runs, optional posting as cost lines. This is the only non-initiative cost structure today and it exists to allocate, not to hold a ledger.
- **Baselines today**: `financial_tenant_annual_baselines` and `financial_initiative_annual_baselines` store one `NUMERIC(15,4)` value per metric definition per fiscal year (for example annual revenue), hand-typed in Admin or on the initiative. There is no line-item baseline and no cost centre, GL account, vendor, tower, FTE or ledger dimension anywhere in the schema, API or UI (verified by grep across migrations, `apps/api/app` and `apps/web/src`; the only hits are the "Control Tower" dashboard label).

### 3.4 Progress and cadence
Milestones with checklists, dependencies (FS/SS/FF/SF with lag) and pressure recalculation; portfolio roadmap Gantt; action items; weekly status updates with RAG, compliance statistics, nudges (email via Resend, daily Procrastinate job) and AI draft generation.

### 3.5 Meetings and Microsoft 365
Recurring meeting series and sessions, agendas, attendees, initiative links, live sessions with artifacts (action, decision, risk, assumption, issue), transcript import (paste, .txt, or Microsoft sync), AI minutes (grounded to transcript segments) and minutes delivery. Microsoft Graph connector with tenant-native consent, PKCE, encrypted tokens and one connection per tenant.

### 3.6 People, admin and platform
People directory, invites, user lifecycle (ghost, deactivate, temporary password), workstream assignment. Admin tabs: General, Billing (Stripe portal), Microsoft 365, Data Cleanup (confirmation-coded deletes), Strategic Parameters, Financial Configuration, Dashboard Configuration, Access Control, Governance Engine, Audit Logs. Platform console (platform admins only): cross-tenant overview, Stripe price configuration, atomic tenant deletion with preview, published guides.

### 3.7 Dashboards and reports
Data-driven navigation from `tenant_dashboard_config`; an operational dashboard with eight draggable widgets and per-role published layouts; a financial dashboard; executive control tower, investor summary and owner cockpit reports; executive summary PDF.

### 3.8 Billing and onboarding
Public plan catalogue, Stripe checkout session, completion provisioning, signed webhook (HMAC, 300 s tolerance) bound to checkout ownership, portal session, subscription state in `tenant_subscriptions`; registration gated by a feature flag and optional invite token; demo portfolio bootstrap.

### 3.9 Imports and exports (complete list)
| Surface | Direction | Shape | Scope |
|---|---|---|---|
| `GET /initiatives/template`, `POST /initiatives/import[/preview]`, `POST /initiatives/{id}/import` | in | 6-sheet template or 12-sheet "Alchemist" charter workbook; amounts ×1,000,000; monthly `FYxx` + `Jan..Dec` columns | one initiative |
| `GET /initiatives/{id}/export` | out | 12-sheet workbook | one initiative |
| `GET/POST /initiatives/{id}/financials/{export,import}.xlsx` | both | two sheets `financial_entries` (27 fixed columns) and `cost_lines` (8 columns) | one initiative's grid |
| `POST /benefit-ledger/import` | in | CSV keyed by `initiative_code` and period | realised benefit actuals |
| `scripts/load_portfolio_workbook.py` + `services/portfolio_workbook.py` | in | `Initiative_Portfolio_Anonymised.xlsx` (Initiative Summary, Charter Details, Benefits, Costs, KPIs, Milestones, Risks, Status Updates) | whole tenant, CLI only, service-role key, resets 19 tables |
| `GET /initiatives/export` (CSV), `GET /portfolio/board-pack.xlsx`, `GET /dashboard/executive-summary.pdf` | out | | portfolio |
| Meeting transcript `.txt` | in | | one session |

All XLSX handling is a hand-rolled zip + XML reader/writer (`services/financial_workbook.py`, `initiative_workbook.py`); openpyxl is not a dependency. No endpoint accepts a tenant-wide ledger, no column mapping exists, and files are parsed inside the request (no storage, no job).

## 4. AI capabilities today

| Capability | Mechanism | LLM? | Persistence / HITL |
|---|---|---|---|
| "Ask Transmuter" chat (`/ai/chat`) | `AIService`: keyword planner over a per-request snapshot (≤1,000 rows per table, role-scoped), f-string answers, fixed confidence constants | **No** on the built-in path | Writes become drafts in `ai_copilot_actions` (payload hash, 24 h expiry, guardrails) executed only via `POST /ai/actions/{id}/confirm` with exactly-once transition |
| Copilot write actions | six types: `create_initiative`, `create_milestone`, `create_risk`, `create_kpi`, `create_cost_line`, `update_financial_entry`; one action per request; regex extraction | No | as above; capability re-checked at confirm |
| Hermes runtime (optional) | read-only orchestration over five broker tools with encrypted context refs, PII-masked prompts and outputs, 45 s deadline, fallback to built-in | Yes (haiku) | none; `proposed_actions=[]` |
| Initiative intake | PydanticAI agents for narrative, field extraction and KPI/risk/milestone suggestions; deterministic pattern-library fallbacks; 8 s timeout; Langfuse spans; `mask_pii` | Yes (sonnet) | browser-only accepted flags; `POST /initiatives/intake/create` writes one initiative; **financial suggestions are stripped by design** |
| Status update drafting | PydanticAI over `InitiativeContextService` evidence | Yes | browser accept/edit/discard |
| Meeting minutes | PydanticAI, 20 s timeout, grounding filter against transcript segments, injection-phrase removal | Yes | `meeting_sessions.minutes_*` draft |
| Meeting notes extraction, agenda suggestions | regex / deterministic | No | not persisted; no approve endpoint |

Safety rails that exist: `validate_agent_text` (4,000-char cap, injection and PII regexes) on chat and intake inputs; `mask_pii` (emails, phones, tenant display names) before every external call, with fail-closed behaviour if the name inventory cannot be loaded; structured outputs enforced by PydanticAI `output_type`; deterministic fallback on every path; Langfuse tracing with masked inputs/outputs; Logfire latency/run metrics with SLO flags.

Dormant AI infrastructure: `initiative_intake_workflow_runs`, `meeting_notes_workflow_runs`, `portfolio_rag_documents`, `agent_audit_log`, `agent_corrections`, `agent_metrics` exist in the schema but no application code reads or writes them; `portfolio_agent.py` is not wired to any router; `executive_summary_generation.yaml` points at a module that does not exist; the eval suite checks dataset shape rather than executing skills against expectations.

## 5. Frontend patterns

Standalone, lazy-loaded Angular 21 with signals; a thin `ApiService`; design tokens `--t-*` with light and dark themes; Handsontable only in the initiative financials grid (non-commercial licence key); ECharts for charts; data-driven navigation; Vitest unit tests and Playwright/Node real-browser acceptance. Route-level permission data exists on a handful of routes (`/shared-costs`, `/initiatives/new`, `/initiatives/:id/edit`, `/initiatives/:id/financial-scope`, `/people`, `/admin`, `/platform*`); all `/financials/*` pages rely on API enforcement. Tokens live in `localStorage`. Several components carry substantial domain logic (grid serialisation, allocation forms, validation), contrary to the stated rule.

## 6. Testing and delivery

- Backend: 86 test modules, including real-API acceptance (`tests/acceptance/test_real_api_*.py`) and RLS behaviour tests; `ruff` with ANN ignored; `mypy` configured with `ignore_errors = true` (effectively off).
- Frontend: 13 spec files / 49 cases; no unit specs for the largest components.
- Acceptance: `scripts/local/test.sh` resets a local Supabase stack, seeds deterministic data, audits schema drift and RLS, runs backend tests, builds the web app and runs real browser/API journeys; CI (`ci.yml`, `real-development-acceptance.yml`, `release.yml`, `supply-chain-watch.yml`) gates on these plus accessibility.
- Deployment: Hostinger VPS, two Docker Compose projects (dev and prod) with separate schemas, immutable image digests, remote API deploys; production currently stopped pending readiness.

## 7. What exists for the programme in question (exact answer)

| Need | Exists today? | Where / note |
|---|---|---|
| Tenant-level cost ledger or baseline with dimensions | **No** | Only one-scalar-per-metric annual baselines (`financial_tenant_annual_baselines`) and shared-cost pools |
| Generic ledger import with mapping, validation, preview, versions | **No** | Imports are fixed-layout and initiative-scoped; portfolio reload is CLI-only |
| Lever / opportunity object ahead of the initiative | **No** | Pipeline starts at the initiative; no idea or opportunity stage (also noted in `productupgrade_enterprise_gap_analysis.md` §3.1) |
| Sizing engine (addressable base × % range, sub-levers, netting) | **No** | Formula engine exists for metric definitions, but nothing baseline-driven |
| Conversion target for sized levers | **Yes** | `InitiativeCreate` + benefit lines on `cost_savings` + `plan_base`/`plan_high` monthly values + cost lines + `benefit_confidence` |
| Governed lifecycle after conversion | **Yes** | stage gates, bankable plans, validation register, benefit ledger, waterline, portfolio reports |
| AI drafting of multiple sized initiatives from data | **No** | Agents draft one initiative from text and are forbidden from financial amounts; no agent reads any baseline |
| HITL and audit rails to reuse | **Partly** | `ai_copilot_actions` confirm flow is solid but single-action and 24 h; workflow-run and agent-audit tables are unused |
| Background processing for long imports or analyses | **Minimal** | Procrastinate wired for one cron job; no job model, progress or storage |
| PII masking before external models | **Yes, narrow** | emails, phones, display names; nothing field-aware for ledger rows |

## 8. Strengths to build on

- Tenant isolation is engineered at every layer and verified by migrations and tests; composite tenant FKs and RESTRICTIVE policies are already the house style.
- The configurable financial engine (metric definitions, scenarios, benefit lines with validation, cost categories, bridge rows, attribute definitions, Decimal formula engine) is a sound persistence target for sized levers; no new reporting is needed to show converted levers in the value bridge, waterline or payback.
- Governance machinery (gates, bankable locks, rebaseline, benefit ledger) gives converted levers an audited life after approval.
- The HITL pattern (draft with payload hash, expiry, guardrails, exactly-once confirm) and the PydanticAI agent pattern (structured output, masking, timeout, deterministic fallback, Langfuse span) are reusable templates.
- Deterministic seeded acceptance testing and the local Docker stack make real-API and browser tests for a new module feasible from day one.

## 9. Constraints the new work inherits

- `services/financial.py` is already 7,478 lines with legacy and clean paths side by side; new domains should live in their own service modules.
- The XLSX layer is minimal and synchronous; ledgers of tens of thousands of rows need a real parser, size and cell-count limits, a job, and storage.
- PostgREST paging (1,000-row default) silently truncates large reads unless paginated; a ledger domain must page or aggregate in SQL.
- Many financial tables restrict authenticated writes to `transformation_office` (and `finance_lead` via `app_can_manage_financials()`); new tables must choose their capability deliberately.
- Agent calls run inside the request with 8–20 s timeouts; baseline analysis needs an asynchronous run model.
- Dormant tables (`initiative_intake_workflow_runs`, agent audit tables) are revoked from authenticated writes and reconciled from a deployed database; reusing them requires deliberate schema ownership.

## 10. Dead or inconsistent artefacts noticed in passing

Unreferenced `apps/web/src/app/app.html` and empty `app.css`; legacy financial groups/items editor methods in `admin.component.ts` unreachable from its template; unused `CreationPath = 'ai'`; static "AI Intelligence" copy in `summary-tab.component.ts`; `portfolio_agent.py` with a stale system prompt ("purple-themed metaphors") and stale stage names; duplicate alias routes (`/people` vs `/users`, `/action-items` vs `/portfolio/action-items`, two gate-decision routes, two gate-criteria admin paths); a stale docstring naming the dropped `financial_entries` table; `docs/team/CODEX_CONTEXT.md` says 61 migrations while the directory holds 60.
