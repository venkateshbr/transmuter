# Code Review — Transmuter

Review date: 2026-10-18 (verification completed 2026-11-21) · Branch `main` at `905c714` · Static review; no environment was run.

**Method.** Eight engineering dimensions (backend architecture, money and financial correctness, data-model integrity, file import and export, performance and scalability, frontend quality, testing and CI, observability and operations) were reviewed by independent agents reading the code, then adversarially verified finding by finding. **Verification stopped part-way because of a spend limit**: 23 of the 75 engineering findings were verified, 52 were not. Unverified findings keep their original severity and are marked as such. Security findings are in `03_security_review.md`; a few items appear in both where the root cause is shared.

---

## 1. Executive summary

The codebase has real discipline in the places the project rules emphasise: Decimal money end-to-end with 4-decimal quantisation and string serialisation, a pure domain layer with no framework imports, an AST-whitelisted formula engine, thoughtful indexing, a paging helper that handles the PostgREST row cap where it is used, and a real database-level RLS test suite. The dominant engineering problems are structural rather than local:

1. **The financial service is a 7,478-line god object** carrying two live calculation models (a legacy quarterly grid and the clean monthly engine) that must be kept in sync by hand; three screens define "benefits" and "net value" three different ways (verified).
2. **Reads mutate data.** Fetching the financial grid, or exporting it, can delete and rewrite an initiative's entire financial grid including benefit lines, re-compounding inflation on each pass (verified high). Recurring-cost inflation is applied at write time to whatever the client posts, so repeated saves compound it (verified high).
3. **Multi-row writes are non-transactional delete-then-insert loops over PostgREST**, one or more HTTP calls per row, with no magnitude bounds on money inputs; a single overflow deletes the old row and fails the insert (verified).
4. **PostgREST's 1,000-row cap silently truncates** every unpaginated read, understating grids, ledgers and dashboards for larger tenants (verified; dashboard and copilot variants unverified).
5. **Blocking I/O inside `async def`** routes and the authentication dependency stalls the single event loop under load (verified).
6. **Quality gates are weaker than they look** (unverified but high-confidence): mypy is a no-op (`ignore_errors = true`), the CI pytest gate runs 14 of 596 tests without database secrets, real acceptance never runs before merge, the eval job never evaluates its datasets, and the migration tree has duplicate version prefixes the Supabase CLI cannot apply.

A shared-cost allocation defect that can assign an entire pool to one initiative when the basis is missing is the most direct money-correctness bug (verified high).

## 2. Verified findings (23)

### 2.1 High

| ID | Severity | Finding | Location | Fix |
|---|---|---|---|---|
| money-decimal-1 | **high** (confirmed, both lenses) | Basis-weighted shared-cost allocation with `missing_basis_behavior='zero'` sets total basis to 0 and falls through the proportional loop; every candidate gets share 0 and the remainder plug hands the whole pool to the last candidate | `apps/api/app/services/executive_control.py:739-781` | Short-circuit to zero allocations with a warning exception when total basis is zero; guard the remainder plug |
| money-decimal-2 | **high** (confirmed, both lenses) | `get_financial_grid` calls `_migrate_existing_grid_to_planned_window` on every unlocked read; when any row is outside the planned window it deletes all cost lines, metric values and benefit lines and re-inserts projections, re-compounding inflation and destroying benefit lines | `services/financial.py:217-221,5089-5131`, `repositories/financial.py:1416` | Remove mutation from the read path; run window normalisation as an explicit, audited write inside one RPC transaction; store base amounts separately from inflated amounts. Duplicate: performance-scalability-3 (unverified) |
| money-decimal-3 | **high** (confirmed, reproduced numerically) | `_prepare_cost_line_payloads` treats posted `amount_plan` as un-inflated and multiplies later years by `(1+rate)^offset`; the grid posts back stored (inflated) values, so each save compounds again in `default_on` mode | `services/financial.py:5199-5233` | Persist base amount and parameters; derive inflated values at read time; make the anchor year explicit |
| file-import-export-1 | **high** (confirmed, both lenses) | Importing the app's own export format into an initiative with a locked bankable plan runs `replace_financial_grid`, which deletes the whole grid, then `update_financial_grid` writes nothing because the plan is locked | `services/financial.py:751`, `routers/initiatives.py:292-300` | Check lock state before deleting; delete and upsert in one transaction; restrict replacement to actual-scenario rows when locked |

### 2.2 Medium

| ID | Severity | Finding | Location | Fix |
|---|---|---|---|---|
| backend-architecture-1 | high → **medium** | Only three repository reads use `_select_tenant_pages`; per-initiative metric values, benefit-ledger rows for roll-ups and other lists have no `.range()` and cap at 1,000 rows (cap confirmed in `supabase/config.toml:18` and the Hostinger compose) | `repositories/financial.py:24-41,632` | Route every list through a paging helper on a base repository; assert on exactly-1,000-row results; aggregate in SQL where possible |
| backend-architecture-2 | **medium** (confirmed) | `FinancialService` has 225 methods over eleven sub-domains and two calculation models; legacy `_compute_*` and clean `_compute_clean_*` twins diverge | `services/financial.py:203` | Freeze the legacy quarterly write path, delete the legacy twins after parity tests, split along existing section comments |
| backend-architecture-3 | **medium** (confirmed) | `get_current_user` is `async def` and performs blocking Supabase Auth and table calls; roughly 230 `async def` handlers call sync services directly | `core/auth.py:28-120`, most routers | Make sync-calling handlers plain `def` or wrap in `run_in_threadpool`; migrate to the async client. Duplicate: performance-scalability-2 (unverified) |
| backend-architecture-4 | **medium** (confirmed) | Service-role client used for routine user-facing reads and writes in six routers, against `apps/api/CLAUDE.md` | `routers/people.py:27`, `admin.py`, `dashboard.py`, `billing.py`, `ai.py`, `financials.py:118-121` | Default factories to the request client; isolate the few writes that need service role. Security impact in `03` |
| backend-architecture-5 | **medium** (confirmed) | Grid saves, imports, forecasts, selections and scope replacement are Python loops over PostgREST with delete-then-insert and no transaction; a 36-month save issues thousands of sequential calls | `repositories/financial.py:244-357,1444-1511` | Bulk upsert with `ON CONFLICT` natural keys or a JSONB-array RPC in one transaction |
| backend-architecture-6 | **medium** (confirmed) | `_is_missing_table` string-matches error text and returns empty data for 16 reads on tables that all exist, turning schema drift into blank financials | `repositories/financial.py:1777-1781` | Delete the fallbacks; let errors propagate |
| backend-architecture-7 | **medium** (confirmed) | Initiative list computes a full financial summary (six or more reads) per initiative, up to 200 per page, inside an async route | `services/initiative.py:136` | Bulk-fetch inputs per page or compute summaries in a SQL view |
| money-decimal-5 | **medium** (confirmed) | Derived bankable-plan amounts fall back to the all-years cumulative total (whole for yearly rows, divided by 12 for monthly) when no snapshot period matches; quarterly cost lines are ignored for monthly periods | `services/financial.py:2367-2393` | Remove the cumulative fallback; expand quarterly and annual rows to fiscal months |
| money-decimal-6 | **medium** (confirmed) | Dashboard, portfolio and initiative views use three definitions of benefits and net value (one-off costs subtracted in the dashboard but not in the financial summary; different benefit classification) | `services/dashboard.py:651-657,782-784`, `services/financial.py` | Centralise the definitions in one domain function and call it everywhere |
| money-decimal-7 | **medium** (confirmed) | No `max_digits`/`decimal_places` on money inputs; `_money` quantises with ROUND_HALF_EVEN silently; values ≥ 10^11 overflow `NUMERIC(15,4)` after the old row has been deleted | `domain/financials.py:659-684`, `repositories/financial.py:1444` | Shared `Money` type with bounds; reject rather than quantise silently; atomic upserts |
| money-decimal-8 | **medium** (confirmed) | `benefit_run_rate`, `cost_run_rate` and `net_value_plan` are multi-year cumulative totals presented as annual run-rate in workstream target locks and the waterline | `services/financial.py:5488-5607,2554-2610` | Define run-rate as a target or last-full-year figure; rename totals |

### 2.3 Low and informational

| ID | Severity | Finding | Location | Fix |
|---|---|---|---|---|
| backend-architecture-8 | medium → **low** | Business logic and raw queries in routers (`team.py`, `auth.py`, `platform.py`, `billing.py`), with three divergent hard-coded tenant-table lists for cleanup | `routers/team.py:30`, `routers/auth.py:364-377` | Introduce `TeamService`/`TeamRepository` and a registration service; reuse the deletion RPC for cleanup |
| backend-architecture-9 | medium → **low** | The same `FinancialSemanticConfigurationError` is mapped to 409 on one grid path and leaks as a 500 (with a P1 alert) on its sibling | `services/financial.py:553-559,595` | Domain exception hierarchy translated once in a FastAPI handler |
| backend-architecture-10 | **info** (confirmed) | Adding a tenant-level financial domain today requires touching about nine shared artefacts and inherits the god-object, paging, atomicity and parser gaps | `services/financial.py:1409` | Build the cost-baseline work as its own bounded context (see `06_implementation_plan.md`) |
| money-decimal-4 | medium → **low** | Planned-window normalisation compares fiscal year/month keys against Gregorian planned dates and sums percentage fields when collapsing rows | `services/financial.py:5348-5464` | Convert dates through `FiscalCalendar`; never sum percentages |
| money-decimal-9 | **low** (confirmed, reproduced) | NUMERIC values arrive from PostgREST as floats before `Decimal(str(...))`; exact only while columns stay within 15 significant digits | `services/financial.py:150-154` | Decode numbers as `Decimal` or request numerics as text |
| money-decimal-10 | **low** (confirmed) | Frontend sums and prorates money with `parseFloat` and `/4` spreading | `financials-tab.component.ts:1802-1834` | Render server totals; use a decimal library where unavoidable. Duplicate: frontend-security-quality-4 (unverified) |

## 3. Unverified findings (52) — by dimension

Produced by the same reviewers with file:line evidence; not reached by the verification stage. Confidence is the reviewer's own estimate.

### Data-model integrity (10, none verified)
| ID | Sev | Finding | Location |
|---|---|---|---|
| data-model-integrity-1 | high | Stage vocabulary drift (DB default `scoping`, gate chain `identified…realized`, workbook and frontend fallbacks); initiatives outside the chain bypass gate enforcement | `services/initiative.py:758`, `20260611000002`, `20260618000001` |
| data-model-integrity-2 | high | Gate decisions not state-guarded: decided submissions can be re-decided; approval side effects (stage, bankable lock) not reversed; rebaseline approval locks a fresh snapshot rather than the reviewed one | `services/governance.py:321` |
| data-model-integrity-3 | high (0.95) | No `audit_log` writes for any financial mutation (metric values, cost and benefit lines, forecasts, ledger CRUD and import, baselines, bankable locks, governance settings) | `services/financial.py` (no `AuditRepository` import) |
| data-model-integrity-4 | medium (0.95) | `restore_initiative` writes audit action `restore`, which violates `audit_log_action_check`; restore returns 500 after un-archiving | `services/initiative.py:280`, `core_schema.sql` |
| data-model-integrity-5 | medium | Bankable-plan and target-lock versions and initiative codes generated in Python without locking; concurrent approvals can leave an approved submission with no plan | `services/financial.py:2153` |
| data-model-integrity-6 | medium | Annual baseline lock is decorative: `lock_gate_number` rewritten on every save, `locked_at/by` never set, lock derived from mutable settings | `services/financial.py:4704` |
| data-model-integrity-7 | medium | Hard delete of an initiative cascades through bankable snapshots, ledger, gate submissions and validation events with only the initiative row audited | `repositories/initiative.py:323` |
| data-model-integrity-8 | medium | Gate criteria snapshot is client-authored and only counted, so `require_all_criteria` can be satisfied with fabricated items | `services/governance.py:195` |
| data-model-integrity-9 | medium | Delete-then-insert replace patterns (business units, cost lines, selections) as separate calls; rejected insert leaves links wiped | `repositories/initiative.py:290` |
| data-model-integrity-10 | medium | `organizations.settings` JSONB rewritten wholesale by six writers; lost updates across governance, tags, dashboards and billing | `repositories/financial.py:469` and others |

### File import and export (5 unverified of 10)
| ID | Sev | Finding | Location |
|---|---|---|---|
| file-import-export-2 | high | Export/import round trip alters money: millions quantisation and quarterly ÷ 3 spreading; `gm_uplift` overwritten from `gross_margin` | `services/initiative_workbook.py:840` |
| file-import-export-5 | medium | Template import performs many sequential writes with no transaction; failures leave half-created initiatives | `services/initiative.py:433` |
| file-import-export-6 | medium | Initiative import handlers parse XLSX and run dozens of sync calls on the event loop (no `run_in_threadpool`, unlike the financials router) | `routers/initiatives.py:137` |
| file-import-export-8 | medium | XLSX builders do not strip XML-illegal control characters; one bad cell makes an export unreadable | `services/financial_workbook.py:426` |
| file-import-export-9 | low | Importer HTML-unescapes and tag-strips every cell, mutating legitimate text; financial import errors lack row context | `services/initiative_workbook.py:1829` |

### Performance and scalability (10, none verified)
| ID | Sev | Finding | Location |
|---|---|---|---|
| performance-scalability-1 | high | Dashboard, Control Tower, copilot snapshot and nudge counts truncate at 1,000 rows while portfolio pages page correctly, so screens disagree | `repositories/dashboard.py:132` |
| performance-scalability-2 | high | Sync Supabase and auth calls in `async def` (duplicate of verified backend-architecture-3) | `core/auth.py:77` |
| performance-scalability-3 | high | Export and import delete-and-rewrite the grid (duplicate of verified money-decimal-2) | `services/financial.py:5115` |
| performance-scalability-4 | medium | Every portfolio endpoint loads whole tenant tables into memory and aggregates in Python, scanning the same tables several times per request | `services/financial.py:3046` |
| performance-scalability-5 | medium | Two or more round trips per cell on grid save; no bulk upsert or payload bound | `repositories/financial.py:305` |
| performance-scalability-6 | medium | Global search downloads up to 4,000 rows and filters in Python; records beyond the oldest 1,000 milestones are unfindable | `repositories/search.py:50` |
| performance-scalability-7 | medium | Procrastinate worker not deployed by default; nudge job is N+1 across initiatives | `services/status_update.py:230` |
| performance-scalability-8 | medium | Copilot and Hermes rebuild a 16-table snapshot synchronously on every message | `services/ai.py:467` |
| performance-scalability-10 | medium | XLSX parsers materialise whole sheets and pad rows to referenced column index (duplicate of verified file-import-export-3) | `services/financial_workbook.py:366` |
| performance-scalability-9 | low | Process-local rate limiter and metrics stores grow without bound; not shared across workers | `main.py:64` |

### Frontend quality (6 unverified; security items in `03`)
| ID | Sev | Finding | Location |
|---|---|---|---|
| frontend-security-quality-3 | medium | Handsontable runs under the non-commercial evaluation licence in a Stripe-billed product | `financials-tab.component.ts:728` |
| frontend-security-quality-4 | medium | Float roll-ups and spreading in components (duplicate of verified money-decimal-10) | `financials-tab.component.ts:1805-1908` |
| frontend-security-quality-5 | medium | Of 324 subscriptions, 53 have no error handler; failed loads leave panels silently empty | `admin.component.ts:1344-1586` |
| frontend-security-quality-6 | medium | God components (2.8k, 2.7k, 1.8k lines) with inline templates, no `OnPush`, 13 specs for 56 components | `admin.component.ts:1` |
| frontend-security-quality-8 | low | 25 overlays with only 6 dialog roles, 2 Escape handlers; many buttons omit `type` | `portfolio-financials.component.ts:699` |
| frontend-security-quality-9 | low | 441 hard-coded Tailwind palette classes bypass design tokens; dead CLI template ships violet styles | `portfolio-financials.component.ts:433`, `app.html` |
| frontend-security-quality-10 | low | Fonts and icons load from Google at runtime, contradicting the security audit's "no third-party assets" | `styles.css:1` |

### Testing and CI (10, none verified)
| ID | Sev | Finding | Location |
|---|---|---|---|
| testing-ci-1 | high (0.92) | CI pytest gate runs 14 of 596 tests without Supabase secrets and drops the coverage threshold; with secrets the suite cannot authenticate | `.github/workflows/ci.yml:79-83` |
| testing-ci-2 | high | Six developer-check test modules load the repo-root `.env` (remote keys) at import, so the documented `pytest tests/` can write to shared environments | `apps/api/tests/test_initiatives.py:9` and five others |
| testing-ci-3 | medium (0.98) | mypy is a no-op via `ignore_errors = true`; enabling it reports 1,620 errors in 67 files. Same root cause as secrets-config-deploy-4 | `apps/api/pyproject.toml:75` |
| testing-ci-4 | medium | Real acceptance never runs before merge; the post-deploy workflow's `deployed_commit` input is unverifiable yet release gating trusts it | `real-development-acceptance.yml:40` |
| testing-ci-5 | medium | Frontend coverage unmeasured: report covers only the 27 of 79 files that specs import; no thresholds | `apps/web/angular.json:75` |
| testing-ci-6 | medium | Eval job checks only row counts and id uniqueness; `expected` values never evaluated | `tests/evals/test_agent_eval_coverage.py:104-121` |
| testing-ci-7 | medium | Four duplicate migration version prefixes break Supabase CLI replay; no CI job applies the chain to a fresh database | `scripts/local/lib.sh:28`, `supabase/migrations` |
| testing-ci-8 | medium | Financial service tests run against about 40 hand-written fake repositories; 21 public repository methods untested | `apps/api/tests/test_financial_portfolio.py:99` |
| testing-ci-9 | low | PR-triggered jobs receive service-role, database and LLM secrets while executing PR-authored tests under a `pull-requests: write` token | `.github/workflows/ci.yml:59` |
| testing-ci-10 | low | Browser acceptance runner leaves workbooks in `$HOME`, can attach to a developer's own Chrome, restores shared seed data best-effort | `apps/web/e2e/real-ui-acceptance.mjs:12` |

### Observability and operations (7 unverified; two security items in `03`)
| ID | Sev | Finding | Location |
|---|---|---|---|
| observability-ops-2 | medium | Daily nudge job always fails: Procrastinate injects `timestamp` but the task takes no arguments | `jobs/status_nudges.py:27` |
| observability-ops-3 | medium | Request metrics keyed on raw paths with no eviction; path spraying grows memory without bound | `core/observability.py:154` |
| observability-ops-5 | medium | `/health` checks nothing but the process yet gates every compose healthcheck, deploy verification and validation | `routers/health.py:16` |
| observability-ops-6 | medium | Alert webhook called synchronously on the event loop for every 5xx, including deliberate 503s, with raw exception text | `main.py:118` |
| observability-ops-7 | medium | Correction-rate SLO and the ">10% triggers P3" rule have no data source; `agent_corrections` never written | `core/observability.py:342` |
| observability-ops-8 | medium | No documented or automated production backup and restore path although runbooks assume one | `docs/team/HOSTINGER_VPS_DEPLOYMENT.md:301` |
| observability-ops-9 | low | No logging configuration; INFO logs dropped, warnings unstructured, no request log without Logfire | `core/observability.py:101` |

### Configuration hygiene (from the secrets dimension, unverified)
| ID | Sev | Finding | Location |
|---|---|---|---|
| secrets-config-deploy-4 | medium (1.0) | mypy disabled (duplicate of testing-ci-3) | `pyproject.toml:75` |
| secrets-config-deploy-7 | low | Twelve settings cannot be set on Hostinger and fifteen are undocumented; compose allowlist drifted from `config.py` | `docker-compose.hostinger.yml:16` |
| secrets-config-deploy-9 | low | Base images and `uv` not fully pinned; nginx 1.27 mainline tag | `apps/web/Dockerfile:11` |

## 4. Strengths confirmed by the reviewers

- Decimal discipline: `_dec`/`_money` everywhere in the service layer, `format(..., 'f')` serialisation, `NUMERIC(15,4)` on every money column.
- The formula engine is AST-whitelisted (add, subtract, multiply, divide, unary), rejects unknown identifiers at definition time and detects cycles.
- Shared-cost allocation persists an explicit `rounding_adjustment` and 8-decimal shares.
- The domain layer imports neither FastAPI nor Supabase; projection logic is pure.
- Index coverage is thoughtful (156 indexes including partial and composite indexes matching query shapes).
- `InitiativeRepository.list` is a model list endpoint (server-side filters, `ilike` search, counts, paging).
- `test_rls_behavior.py` is a genuine database-level RLS suite; CI actions are SHA-pinned; release gating requires CI and acceptance runs for the exact SHA.
- All XLSX exports write cells as inline strings, which prevents formula injection in XLSX (CSV export is the exception).

## 5. Recommended order of work

1. **Stop reads from writing**: remove `_migrate_existing_grid_to_planned_window` from `get_financial_grid` and the export path; fix inflation compounding by storing base amounts; fix the shared-cost zero-basis allocation. These are verified money-correctness defects.
2. **Make multi-row financial writes atomic** with RPCs or bulk upserts, add money bounds, and route every list read through paging or SQL aggregation. This also unblocks the cost-baseline work.
3. **Converge on one calculation model**: retire the legacy quarterly path and centralise benefit and net-value definitions.
4. **Restore the quality gates** (verify first, then fix): enable mypy with per-module overrides and a burn-down; give CI a real database and run the full suite; renumber duplicate migrations; make the eval job evaluate; measure frontend coverage.
5. **Governance integrity** (verify first): state-guard gate decisions, audit financial mutations, fix the `restore` audit action, server-build gate criteria snapshots, persist baseline locks.
6. **Event loop and workers**: `def` handlers or threadpool wrapping; fix the nudge job signature; deploy the worker before any feature depends on it.
7. **Frontend**: split the three god components behind facade services, add error states, resolve the Handsontable licence, adopt tokens.
