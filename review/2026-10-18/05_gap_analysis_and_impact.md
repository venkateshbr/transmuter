# Gap Analysis and Impact Assessment — Enterprise Cost Baseline, Levers and AI-Drafted Initiatives

Review date: 2026-10-18 · Inputs: `01_current_functionality_review.md`, `04_template_review.md`, the code and security reviews (`02`, `03`), and the design panel whose output is consolidated in `06_implementation_plan.md`.

> Internal engineering analysis. Figures from the client workbook are used only as scale indicators.

---

## 1. Verdict

**Can Transmuter run a cost takeout levers programme today?** No. It can hold the *outcome* of such a programme (sized initiatives with benefit lines, scenarios, gates, bankable plans and realisation tracking) but none of the *front half*: there is no tenant-level cost baseline, no ledger import, no lever or opportunity object, no sizing engine, and the AI is forbidden from producing financial amounts and never reads cost data.

**What it takes.** A new bounded context, "Cost Baseline & Levers", with its own tables, services, routes and UI, plus an AI drafting workflow built on the existing HITL and agent rails, and a thin conversion adapter into the existing financial engine. Nothing in the existing engine needs to be redesigned; the engine is the right persistence target. Effort is Large (several sprints across all four layers); the dependency chain is schema → import → lever workbench → AI drafting → conversion → acceptance.

**Why it is worth doing inside Transmuter rather than next to it.** The workbook's weakest points are exactly the things a platform does well: the lever ↔ initiative links are broken `#REF!` cells to an external tracker; overlaps are handled by prose; the baseline is one flattened year; and the sizing cannot flow into gates, bankable plans or realisation tracking without re-keying. Transmuter already owns the second half of that chain.

## 2. Programme model versus Transmuter model

| Workbook concept | Meaning | Transmuter equivalent today | Gap |
|---|---|---|---|
| Baseline line (`tblBaseline`, 24 columns) | One cost line with source lineage, 14 descriptive attributes, one annual amount, contract timing, recon flag | None (cost lines exist only under an initiative) | **Missing**: tenant-level baseline line table with dimensions |
| Addressable pool (tech-held vs business-held) | Subset of the baseline a lever programme may touch | None | **Missing**: pool/scope attribute on the baseline version |
| Taxonomies (cost category, functional area, cost layer, service area, BU, cost centre, GL, vendor, application) | Multiple overlapping classifications | `financial_cost_categories`, `business_units`, `financial_attribute_definitions` (lines only) | **Partial**: categories and BUs exist; no cost centre, GL/P&L, vendor, application, cost layer or hierarchy |
| Contract attributes (renewal date, CPI %, accrual type) | Timing triggers | None | **Missing** |
| Recon flags and control totals | Baseline tie-out | None | **Missing** |
| Lever register (16 rows) | Opportunity with hypothesis, type, complexity, time to value | None; initiative is the first object | **Missing**: lever entity and status machine |
| Line → lever mapping (`tblLeverMap`) | Traceability join | None | **Missing** |
| Top-down sizing (% range on mapped baseline) | low/mid/high amounts | Decimal formula engine exists for metrics, not for baseline-driven sizing | **Missing** |
| Sub-levers with scope lines, savings treatment, counts-to-target | Bottom-up sizing and netting | None | **Missing** |
| Savings treatment vocabulary | True saving / avoidance / cost shift / enabler | `benefit_class` (`savings`, `avoidance`, …) on metric definitions | **Reusable** for conversion; needs a lever-side enum |
| EA L3+ benefit, L0–L2 pipeline, remaining addressable | Netting against in-flight initiatives by stage | Stage gates, bankable plans, benefit lines exist | **Partial**: data exists; the lever-side roll-up query does not |
| Linked initiatives (external MIT) | Lever ↔ initiative | `initiatives` | **Partial**: initiatives exist; no lever FK |
| Stage gates L0 Idea … L5 Realise, Do Nothing, LX Removed, Backlog | Lifecycle incl. pre-initiative states | Five tenant gates identified → realized | **Partial**: add lever statuses (idea, validated, converted, parked, removed) rather than new initiative stages |
| Initiative categorisation / simplification lever lists | Tenant vocabularies | `theme`, `tag` free text | **Partial**: needs a managed lever-type taxonomy |
| Business-held levers with steps, risks, dependencies | Narrative one-pager | Initiative charter fields | **Reusable** at conversion; lever needs the same fields earlier |
| Weekly cost actions | Action tracking | `action_items`, meetings | **Reusable** |

## 3. Requirement-by-requirement gap register

Requirements R-01 … R-16 are defined in `04_template_review.md` §11.

| Req | Area | Today | Gap | Build / modify |
|---|---|---|---|---|
| R-01 Generic ledger import with mapping | Import | Fixed-layout per-initiative XLSX; CSV for benefit ledger; hand-rolled parser; in-request | Missing | New upload → storage → parse → auto-map → mapping UI → validate → preview → commit pipeline; real parser (openpyxl, streaming), CSV support, Procrastinate job, Supabase Storage bucket; saved mapping templates |
| R-02 Baseline versions, scenario, grain, currency, lineage | Data | One scalar per metric per year | Missing | `cost_baseline_versions` + `cost_baseline_lines` (+ monthly values table), source currency per line, FX rate set, lineage columns |
| R-03 Configurable dimensions and hierarchies | Data | Cost categories, BUs | Partial | Generic `cost_dimensions` / `cost_dimension_members` (hierarchical) or dedicated tables for cost centre, GL/P&L, vendor, application; mapping of source columns to dimensions |
| R-04 Reconciliation and version diff | Data/Service | None | Missing | Control totals per pool, adjustment lines, recon flags, version-to-version diff service |
| R-05 Contract attributes | Data | None | Missing | Columns on baseline lines (renewal date, term, indexation %, accrual type) |
| R-06 Lever register and status machine | Domain | None | Missing | `cost_levers` with type taxonomy, complexity, time-to-value range, owner, status (`idea`, `validated`, `converted`, `parked`, `removed`) |
| R-07 Line → lever mapping with allocation share | Domain | None | Missing | `cost_lever_baseline_links` (lever, line, share), uniqueness and ≤100% validation, unmapped report |
| R-08 Top-down and bottom-up sizing with variance | Service | None | Missing | `cost_sub_levers` with scope links, %, treatment, counts-to-target; Decimal sizing service reproducing the workbook arithmetic |
| R-09 Netting against in-flight initiatives | Service | Gates, bankable plans, benefit lines | Partial | Query layer: committed benefit (stage ≥ configured gate), pipeline, remaining addressable per lever |
| R-10 Conversion to initiatives | Service | `create_initiative`, benefit lines on `cost_savings`, `plan_base`/`plan_high`, cost lines, `benefit_confidence` | Reusable target | `create_from_lever` adapter: initiative + benefit line + monthly values (ramp) + one-off cost lines + provenance; lever ↔ initiative FK |
| R-11 AI baseline analyst (lever proposals) | AI | Intake agents forbid amounts; nothing reads cost data | Missing (rails exist) | New PydanticAI agent over aggregated, masked baseline slices; lever library fallback; run persisted as a reviewable workflow run |
| R-12 AI lever sizer (sub-levers, % ranges, evidence) | AI | None | Missing | Second agent; deterministic amounts; evidence features (vendor concentration, renewal proximity, duplicate clusters, CPI) |
| R-13 Evals | AI/QA | Dataset-shape tests only | Partial | Anonymised fixture baseline + expected lever coverage; arithmetic and no-double-count assertions |
| R-14 Field-aware PII boundary | Security | `mask_pii` for emails, phones, display names | Partial | Aggregation layer that never sends raw rows; people-field tokenisation; payroll class exclusion; audit of what was sent |
| R-15 RBAC for baseline and levers | Security | 9 roles × 19 capabilities in three mirrored places | Partial | New capabilities (`cost_baseline.manage`, `cost_baseline.view`, `levers.manage`) in API, web and SQL; RESTRICTIVE policies; trigger list |
| R-16 Upload hardening | Security | 10 MB body cap; no decompressed-size/cell limits; nginx default body limit | Partial | Streaming parser with sheet/row/cell caps, content sniffing, formula neutralisation on export, nginx `client_max_body_size` |

## 4. Journey-level gap analysis

| Step | Actor | Today | After the change |
|---|---|---|---|
| 1. Upload a cost ledger | Finance lead / TO | Not possible | Upload XLSX/CSV to a baseline draft; file stored; parse job runs; progress visible |
| 2. Map columns | Finance lead | n/a | Auto-suggested mapping to canonical fields and dimensions; saved as a tenant mapping template; dirty values coerced with row-level warnings |
| 3. Validate and commit a version | Finance lead | n/a | Preview totals by pool/category/vendor, control totals, unmapped and duplicate checks; commit creates an immutable version |
| 4. Explore the baseline | Any portfolio viewer | n/a | Drill-down by any dimension, renewal calendar, vendor concentration, CPI exposure, version diff |
| 5. Draft levers with AI | TO / finance lead | n/a | Run "analyse baseline" on a version (async); agent proposes levers with mapped lines, % ranges, complexity, timing and rationale; results land in a review queue, nothing written |
| 6. Review and size | TO / finance lead | n/a | Lever workbench: accept/reject/edit, adjust %, add sub-levers, set treatment and counts-to-target, see top-down vs bottom-up variance and remaining addressable |
| 7. Convert to initiatives | TO (initiative insert is TO-only at the DB) | Manual create per initiative | One click per lever (or batch) creates a draft initiative with benefit line, monthly values by scenario, one-off costs, confidence and provenance; stage = first gate |
| 8. Govern and track | Existing roles | Exists | Unchanged: gates, bankable plans, validation register, benefit ledger, waterline, dashboards; lever page shows realised vs sized |

## 5. Impact on existing modules

### 5.1 Database
- **New tables** (all with `tenant_id`, RLS, composite tenant FKs, indexes): baseline versions, baseline lines, baseline monthly values, dimensions and members (or dedicated dimension tables), mapping templates, import jobs/files, FX rate sets, levers, sub-levers, lever ↔ line links, lever ↔ initiative links, lever analysis runs (AI), lever proposals. Detail and DDL in `06`.
- **Modified**: `financial_benefit_lines.attributes` and `financial_cost_lines.attributes` carry lever provenance (no DDL change; attribute definitions registered); optional new metric definition `addressable_cost_baseline` in the starter catalogue so the initiative P&L bridge can show savings against a cost base; `organizations.settings` gains lever-programme settings (netting gate number, default ramp profiles); the RESTRICTIVE policy generator and `guard_operating_tenant_references` lists in a new migration; tenant-deletion inventory (`services/platform_tenant_deletion.py`) and `scripts/local/verify_schema.py` / `verify_rls.py` expectations; the dashboard definitions seed for navigation.
- **Existing data**: no backfill of tenant data is required. Existing tenants need the lever-type taxonomy and (if adopted) the new metric installed through the catalogue installer pattern, never by overwriting tenant metrics.

### 5.2 Backend
- **New**: routers `cost_baselines.py`, `cost_levers.py` (and an internal job endpoint if needed); services for import pipeline, taxonomy/mapping, baseline queries, sizing, netting, conversion, AI orchestration; repositories per aggregate; domain models; a Procrastinate job module registered in the single existing app; storage client wrapper.
- **Modified**: `main.py` (routers), `core/rbac.py` (capabilities, helpers, matrix), `core/observability._normalize_path` (new path prefixes), `services/ai.py` (new action type or a dedicated conversion confirm endpoint reusing the ledger), `services/initiative.py` (`create_from_lever`), `services/financial_metric_catalog.py` and `tenant_bootstrap.py` (taxonomy/metric install), `services/dashboard_config.py` (navigation entries), `services/hermes_read_packs.py` and `hermes_tool_broker.py` (optional read-only baseline pack), `core/pii.py` (field-aware masking helpers), `core/agent_security.py` (cell-content validation mode), `jobs/` (shared app), `pyproject.toml` (openpyxl or equivalent, storage SDK already in supabase-py).
- **Unchanged but exercised**: `FinancialService.update_configurable_financial_grid`, `create_benefit_line`, cost-line payload preparation, portfolio reports, bankable plan snapshots, waterline. Converted levers must appear there with no special-casing.

### 5.3 Frontend
- **New** (lazy routes under `financials/`): Cost Baseline list and version detail (import wizard: upload → mapping → validation → commit), Baseline Explorer (dimension drill-down, renewal calendar, vendor concentration), Lever Workbench (register, lever detail with sub-levers and sizing, AI proposal review queue, convert dialog), Mapping Templates and Lever Taxonomy admin sections.
- **Modified**: `app.routes.ts`, `operations-hub.component.ts`, `admin.component.ts` (new tab or sections), `create-initiative.component.ts` (fourth path "From cost lever"), `financials-tab.component.ts` (show lever provenance on benefit/cost lines), `operating-model-permissions.ts` (new permissions), navigation starter items in `app.ts`, `financials-view.models.ts` (shared view models), design-system tokens untouched.
- **Patterns to apply**: feature facade services (as in `financial-configuration.facade.ts`) rather than logic in components; Handsontable for the mapping and preview grids (licence question noted in the code review); ECharts treemap/waterfall already in the bundle.

### 5.4 AI
- **New agents** mirroring the intake pattern: baseline analyst (lever proposals) and lever sizer (sub-levers and ranges); a deterministic lever library keyed by cost category / vendor pattern / renewal proximity as fallback; skill specs in `agents/skills/specs/`; evals in `tests/evals/`; Langfuse spans with masked inputs; run records persisted in a new `cost_lever_analysis_runs` table with the workflow-run status machine (`queued`, `running`, `awaiting_review`, `applied`, `rejected`, `expired`, `failed`).
- **Changed policy**: today's agents are forbidden from financial amounts. The new agents propose *percentages and rationale*; every amount is computed deterministically by the sizing service from the baseline. This keeps the "no model-generated money" rule intact in spirit and makes outputs auditable.
- **Masking boundary**: the model receives aggregated slices (category × vendor × BU totals, renewal buckets, CPI exposure, line counts) and tokenised identifiers, never raw lines, owner names or notes; payroll/compensation classes are aggregated to category level only; an audit row records the exact payload hash sent. This boundary is a hard requirement under the organisation's data rules and under `AGENTS.md`.
- **HITL**: proposals are reviewed in the workbench; acceptance writes levers (tenant data, not initiatives); conversion to initiatives uses the existing confirm pattern (payload hash, expiry, capability re-check) so that the only path to an initiative row remains an explicit human confirmation.

### 5.5 Security and compliance
- Prahari review is mandatory (RLS, RBAC, agent tools, file upload). Scope: new tables and policies, new capabilities in three layers, service-role use (import job and storage access run server-side), upload hardening, prompt and formula injection from cell content, PII boundary tests using the existing `TraceCapture` harness in `tests/test_external_ai_privacy.py`, audit-log entries for import commit, lever acceptance and conversion.
- Data residency: baseline files and lines are client-confidential; storage bucket per tenant prefix with no public access; retention setting; deletion included in the atomic tenant-deletion cascade.

### 5.6 Testing and delivery
- Deterministic fixture: an anonymised baseline workbook and CSV (structure from `04`, synthetic values) seeded by `scripts/local/up.sh`; real-API acceptance for import, mapping, commit, sizing and conversion; browser acceptance for the wizard, workbench and conversion; RLS tests for every new table; evals for the agents; `scripts/local/test.sh` extended.
- Deployment: enable the Procrastinate worker profile (currently optional) or run the import job inline for small files with a size threshold; nginx body size aligned with the API's 10 MB; storage bucket provisioning in the Supabase stack; environment variables documented in `ENVIRONMENT_CONFIGURATION.md`.
- Documentation: user guide section, platform guide update, `ARCHITECTURE.md` ADR for the new bounded context, `CODEX_CONTEXT.md`.

## 6. Constraints and risks surfaced by the code review that bear on this feature

Verification status of each item is recorded in `02_code_review.md` and `03_security_review.md`; they are listed here because the design must account for them regardless.

- PostgREST default paging silently truncates unpaginated reads at 1,000 rows; several repositories rely on it. A ledger domain must aggregate in SQL (views or RPC) and page everything.
- Multi-row financial writes are non-transactional delete-then-insert sequences over PostgREST. Conversion of a lever (initiative + benefit line + dozens of monthly values + cost lines) must be atomic: use an RPC or a single-statement write path, with compensating cleanup on failure.
- The hand-rolled XLSX parsers have no decompressed-size, row or cell limits, and the production nginx body limit is below the API's. The import pipeline needs a streaming parser with hard caps and aligned limits.
- The Procrastinate worker runs only behind an optional Compose profile and the existing periodic job has a reported signature defect. Async imports and analyses depend on the worker being deployed and healthy.
- Blocking supabase-py calls run inside `async def` routes. Long imports must never run on the request path.
- `services/financial.py` is a 7,478-line god object with two calculation models. The new context must not be added to it; it should import the engine's write API through a narrow adapter.
- `mypy` is effectively disabled and parts of CI run only a subset of tests without database secrets. New modules should ship with real-API tests that run in the local stack, and type checking should be enabled for the new packages at least.
- Audit-log coverage for financial mutations is thin. Import commit, lever acceptance and conversion must write audit rows from day one.

## 7. Scale and performance assumptions

| Input | This workbook | Enterprise ledger (design target) |
|---|---|---|
| Baseline lines | 315 | 10,000–500,000 per version (monthly GL extracts) |
| Dimensions per line | 14 | 10–25 |
| Periods | 1 annual | 12–36 monthly × 1–3 scenarios |
| Levers / sub-levers | 16 + 7 / 138 | 10–60 / 50–500 |
| File size | 6.5 MB (with reference sheets) | 5–100 MB |

Consequences: store monthly values in a narrow fact table; aggregate server-side; stream-parse; run import and AI analysis as jobs; cap sheet, row and cell counts; page every list; build the AI context from aggregates, never rows.

## 8. Architectural options considered

Three independent proposals were produced and judged (results and the chosen blend are in `06`):

1. **Minimal extension of the financial engine** — reuse cost categories, scenarios, attribute definitions and the copilot ledger; add the smallest set of tenant-level tables. Fast, lowest surface area; risks overloading initiative-centric structures and the god service.
2. **Dedicated cost-ledger bounded context** — fact and dimension tables, taxonomy service, mapping templates, versions, reconciliation; a clean adapter into the engine. Best correctness and scalability; more schema and UI to build.
3. **AI-first opportunity pipeline** — design from the lever workbench and sizing engine backwards; lever library, evals and governance first; minimum baseline model to power it. Highest user value early; risks under-specifying the data layer.

The implementation plan adopts the ledger bounded context as the data foundation, the opportunity-pipeline experience on top of it, and the minimal-extension principle for everything downstream of conversion.

## 9. Open decisions for the product owner

1. **Who may convert levers into initiatives?** Today initiative creation is restricted to `transformation_office` at the database. Either keep that (finance leads size, TO converts) or extend `app_can_*` for `finance_lead`.
2. **Mid-point rule.** The workbook uses the simple average of low and high. Keep as default, allow a tenant setting for a weighted or expected-value mid?
3. **Savings treatment mapping to the P&L target.** Confirm: true saving → `cost_savings` benefit; cost avoidance → `avoidance` benefit class (not in the P&L target); cost shift → benefit net of the offsetting cost line; enablers → no benefit.
4. **Period grain for levers.** Monthly ramp (matches `financial_metric_values`) derived from renewal date plus a ramp profile, with annual display.
5. **Multi-currency.** Store source currency per line and convert at version level with a tenant FX rate set; reporting stays in `reporting_currency`.
6. **Payroll lines.** Default policy: import allowed, aggregated to category level before any AI use, never shown per employee outside finance roles. Confirm.
7. **Hermes exposure.** Whether a read-only baseline summary pack should be offered to Hermes in phase one or deferred.
8. **Handsontable licence** for the new grids versus a plain table component.
