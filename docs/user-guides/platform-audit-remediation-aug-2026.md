# Platform Audit and Remediation Plan — August 2026

**Assessed:** 9 August 2026, 13:50 SGT; reconciled 10 August 2026
**Assessment scope:** functional subset derived from the complete source, schema, UI, API, test, and documentation review  
**Active remediation scope:** functional correctness and user-facing consistency that can be implemented, migrated, and accepted in development  
**Status:** implemented and accepted in development on `feat/516-functional-remediation`; production remains excluded

**Delivery tracking:** completed parent #516 and PR #525; residual hardening parent #526 / PR #535; tenant-native Microsoft consent parent #536 / PR #545; deferred BYOA feature #546
**Guardrail:** production, capacity/resource planning, product expansion, and broad infrastructure modernization are outside this active plan

## 1. Executive assessment

Transmuter has a broad, coherent transformation-management core. It connects
initiatives, milestones, meetings, actions, financial plans and actuals,
benefits, metrics, dashboards, governance, Microsoft 365, AI-assisted
workflows, tenant administration, and platform administration. Tenant context
is pervasive, every live development application table had RLS and at least one
policy, backend financial arithmetic uses `Decimal`, and the recent dashboard,
roadmap, navigation, metric-catalogue, metric-deletion, guide, and tenant-
deletion work materially improved the product.

The active decision after the full assessment is to avoid production work, new
capacity planning, new strategic modules, connector expansion, and broad
technical modernization. The immediate objective is narrower: correct the
functional gaps and inconsistencies already visible to users, deploy each
vertical slice to development, and build reliable acceptance evidence that can
support a later, separately authorized production promotion.

The functional implementation order is:

1. establish a real development baseline for the recently delivered features;
2. restore the AI action-ledger workflow in development;
3. make financial reporting and calculations use one authoritative model;
4. make operational entry, dashboards, reports, navigation, and empty/error
   states behave consistently;
5. complete the initiative pipeline scale controls; and
6. revalidate guides and close or split stale issues against deployed evidence.

The original full-platform findings remain below as audit evidence. Only the
items mapped into the functional roadmap in section 8 are approved planning
scope for the next implementation batch.

### Development implementation outcome

The F1–F6 functional scope is implemented under PR `#525` and deployed to
`https://transmuter-dev.ishirock.tech`. The pre-change baseline is release
`v1.3.0` at `66232af`; functional runtime commit `c2f54e9` contains the reviewed
application and deployment fixes. Production code and schema were not changed.

| Package | Development outcome |
|---|---|
| F0 | Revalidated the reorganized menus, Operational and Financial Dashboards, unchanged Initiative Portfolio boundary, platform-admin-only guides, tenant-owned metrics, and protected-tenant safeguards. |
| F1 | Applied `20260531000001_ai_copilot_actions.sql` only to `transmuter_dev`; confirmation claims the draft atomically before execution, cancellation executes nothing, failures are durable, and another tenant receives `404`. Minutes claims now require safe claim-level transcript grounding. |
| F2 | Active finance paths use `financial_metric_values` and explicit semantic roles; removed-table probing is gone, required-role gaps are visible, and authoritative Control Tower variance/status values come from backend Decimal calculations as strings. |
| F3 | Entry remains in Transformation, Financial, or Governance Operations; dashboards summarize and drill through. Existing route aliases remain stable and configuration/dependency failures are explicit. |
| F4 | Dashboard widgets retain drag-and-drop plus accessible move, resize, hide, restore, save, publish, reset, and polite announcements. Roadmap Explorer renders scheduled spans, point milestones, dependency connectors, invalid/missing-schedule states, cycles, filters, a keyboard-operable register, and milestone detail panels. |
| F5 | Pipeline sort/pagination uses stable `id` ordering, preserves list state, distinguishes loading/error/empty states, and exposes permission-scoped archive/restore with live announcements and keyboard-operable rows. |
| F6 | Focused developer suites, production frontend build, CI, real deployed API, cross-tenant API, and real deployed browser journeys passed; evidence and canonical guides were reconciled. |
| F7 | Microsoft 365 was corrected from one deployment-wide Entra directory to a tenant-native SaaS consent model under #536–#545 and accepted in development. Platform credentials remain environment-scoped; each Transmuter tenant owns its Directory ID, service principal/consent, organizer, granted scopes, OAuth state and encrypted tokens. Production remains excluded. |
| F8 | Optional customer-managed Microsoft app registration/credential support (BYOA) is intentionally not part of the shipped connector. It is product expansion tracked in #546 and requires separate requirements, vault architecture, threat model, implementation and two-directory acceptance. |

Deployed API evidence used 11 deterministic ACME initiatives, 33 milestones,
eight operational layout widgets, two disjoint pipeline pages, and 25 clean-model
financial export rows. A disposable action-ledger row was cancelled through the
real API; a later confirmation returned conflict, no initiative was created,
and the row was removed after the test. A Northstar user could not cancel the
ACME row. Browser evidence rendered the operational layout, Financial
Dashboard, 33 Roadmap milestone controls with dependency connectors and detail
panels, pipeline groups with Enter/Space expansion, and normal-user guide-route
redirection. Dashboard resize was announced and the unsaved edit was cancelled.

The ACME fixture visibly reports missing `revenue_uplift` and
`gross_profit_uplift` semantic roles. This is the intended explicit
configuration state for a pre-catalogue tenant, not a silent fallback. A finance
administrator must bind or create the required tenant metrics before relying on
role-dependent reports; existing financial history is not rewritten
automatically.

### Maturity summary

| Area | Assessment | Summary |
|---|---|---|
| Domain coverage | Strong | Core portfolio, initiative, meeting, finance, benefit, metric, dashboard, and governance journeys exist. |
| Tenant isolation | Strong foundation | RLS is pervasive; selected functional changes still require cross-tenant negative acceptance. |
| Financial correctness | Good backend foundation | Decimal contracts are sound; some browser components still calculate authoritative-looking values with JavaScript `Number`. |
| UX | Broad but inconsistent | Navigation improved, while legacy route boundaries, oversized components, styling variance, and accessibility gaps remain. |
| Test confidence | Moderate developer confidence, weak release acceptance | Many checks exist; deterministic real API/browser acceptance is not a universal CI gate. |
| Documentation | Recently improved, with governance drift | Canonical guides are useful; release facts, issue states, and operational guidance drift. |

## 2. Method, evidence, and inventory

The assessment reviewed Angular routes, navigation, feature/shared components,
services, styles and tests; FastAPI routers, dependencies, services,
repositories, domain models and integrations; migrations and live development
schema metadata; development delivery configuration; open GitHub work; and all
current guides and architecture context. The repository knowledge graph was queried first and
supplemented with direct source inspection where its scoped result was shallow.

The [Platform Design and Traceability Guide](transmuter-platform-design-guide.md)
is the detailed feature-to-UI-to-API-to-table companion to this plan.

| Inventory item | Point-in-time result |
|---|---:|
| Angular feature components | 54 |
| FastAPI route operations | 308 across 26 routers |
| Backend service / repository modules | 37 / 19 |
| Supabase migration files | 55 |
| Live development application tables | 82 |
| Backend test files / real API acceptance files | 70 / 3 |
| Frontend unit specs / E2E scripts | 12 / 13 |

Counts indicate concentration or coverage; they are not quality scores.

## 3. Verified strengths to preserve

- A recognizable transformation-office operating model, not disconnected
  project-management screens.
- Initiative Portfolio remains stable while Transformation, Financial, and
  Governance Operations are separated.
- Roadmap Explorer models milestone spans, dependencies, filters, and detail
  navigation.
- Tenant-scoped dashboard layouts support visibility, ordering, resizing, and
  reset.
- Tenant-owned financial metrics are provisioned from a canonical catalogue;
  dependencies and guarded deletion are explicit.
- The clean financial model separates definitions, scenarios, time series,
  costs, benefits, assumptions, and approvals.
- PostgreSQL numeric precision, backend `Decimal`, and string JSON money values.
- RLS enabled with policies on all 82 live development application tables.
- Platform identity is separated from tenant roles; tenant deletion has
  preview/confirm controls.
- AI writes are designed around HITL and an action ledger rather than silent
  autonomous mutation.
- Four consolidated guides and detailed implementation traceability.
- CI includes lint, types, dependency checks, schema-drift checks, secret scan,
  build, unit tests, and an AI-evaluation scaffold.

## 4. Priority rules

| Priority | Meaning |
|---|---|
| P1 | Existing user journey is unavailable, materially incorrect, or can produce/audit the wrong business result. Resolve in the active functional batch. |
| P2 | Existing journey is inconsistent, inaccessible, ambiguous, or insufficiently proven. Resolve where mapped to F0–F6. |
| Deferred | Valid finding outside the selected functional outcomes. It requires a later explicit scope decision. |

“Missing” is an absent required control/outcome. “Inconsistent” means parts of
the system express different truths. “Intentional boundary” is deferred scope,
not a defect.

### 4.1 Active functional scope

Included:

- existing user journeys that are broken, incomplete, contradictory, or
  unavailable in development;
- financial calculation, formula, semantic-role, and report reconciliation;
- operational-entry versus dashboard/report responsibility;
- navigation, permissions, loading, empty, error, and drill-through behavior;
- dashboard layout and Roadmap Explorer regression/accessibility behavior;
- initiative pipeline sorting, pagination, and archive controls;
- AI action-ledger and grounded-minutes behavior using existing product scope;
- deterministic real API/browser acceptance, development deployment, and guide
  updates required to prove each functional slice.

Excluded from this implementation batch:

- every production action, incident-recovery task, promotion, or production
  schema migration;
- capacity/resource planning, unified what-if scenarios, OKRs, benchmarking,
  forecasting, optimization, or any other net-new product module;
- new third-party connectors and live Microsoft 365 production consent;
- broad observability, backup/RTO, infrastructure, session, dependency, or
  architecture modernization unless a small change is essential to a selected
  functional slice;
- large service/component rewrites that do not change a selected user outcome.

The detailed findings remain a complete audit record. “Active” in the tables
below means the item is explicitly referenced by a functional package in
section 8; all other findings are deferred without being dismissed.

## 5. Detailed findings

### 5.1 AI workflow functionality

| ID | Priority | Finding | Impact and required remediation |
|---|---|---|---|
| AI-01 | P1 | `ai_copilot_actions` is referenced and migrated in source but absent from development. #446 and #514 duplicate the same gap. | Consolidate on #514, apply the existing migration to `transmuter_dev`, and verify the complete tenant-scoped HITL proposal/approve/reject/execute/fail workflow. |
| AI-02 | P1 | AI minutes claim-level grounding remains open (#451). | Link material claims to transcript evidence, surface uncertainty, reject unsupported claims, retain evaluation evidence, and require Prahari/Aksha sign-off without expanding the AI feature set. |

### 5.2 Data and financial correctness

| ID | Priority | Finding | Impact and required remediation |
|---|---|---|---|
| DATA-01 | P1 | The clean migration removed `financial_entries`, but repositories/services still probe it and fall back to clean-model projections. | Missing-table exceptions are normal control flow and old/new financial vocabularies coexist. Characterize outputs, verify no required legacy data, remove probes/fallbacks, and rename clean projections. |
| DATA-03 | P1 | Backend money values are decimal strings, but Angular converts many to `Number`; Executive Control Tower calculates displayed variance in the browser. | Return authoritative deltas, ratios, rollups and statuses from the backend. Convert only bounded display values at chart-render boundaries; reconcile edge-scale decimals. |
| DATA-04 | P1 | Report consumers can depend on display identity instead of stable financial semantic role (#499). | Add tenant-scoped semantic bindings, uniqueness/dependency validation, catalogue migration, and visible failure when a required role is missing. |
| DATA-05 | P2 | `tenant_dashboard_config` governs dashboards and operations/navigation visibility. | Split navigation config from dashboard registry/layout, or version and rename the current cross-domain contract. |
| DATA-06 | P2 | Menus use three Operations domains while URLs retain `/progress`, `/financials`, `/pmo`, and legacy report paths. | Either declare these stable technical aliases or add canonical paths with redirects, telemetry, and deprecation. Avoid churn without user value. |
| DATA-07 | P2 | Legacy reports/payback views coexist with newer workbenches without consistent authority labels. | Classify each as authoritative entry, governed projection, drill-through, export, or deprecated; display provenance and “as of” context. |

### 5.3 UX and interaction consistency

| ID | Priority | Finding | Impact and required remediation |
|---|---|---|---|
| UX-03 | P1 | No platform-wide axe suite was found; focus-visible and reduced-motion coverage is sparse. | Establish WCAG 2.2 AA acceptance for navigation, dialogs, forms, tables, charts, drag/resize and meetings; combine axe with keyboard/screen-reader evidence. |
| UX-04 | P2 | Drag/resizable dashboards lack a complete documented keyboard/touch equivalence contract. | Add keyboard move/resize, announced position/size, responsive constraints, undo/reset, deterministic persistence, and cross-breakpoint tests. |
| UX-05 | P2 | Operational entry, dashboard summary, and report drill-through still overlap. | Apply one rule: operations own entry/workflow; dashboards summarize/link; reports reconcile/export. Show provenance and primary-action links. |
| UX-06 | P2 | Empty, filtered-empty, unauthorized, stale, integration-unavailable, and error states lack one governed pattern. | Define typed state semantics and common components; instrument each state so blank is never ambiguous. |

### 5.4 Functional acceptance evidence

| ID | Priority | Finding | Impact and required remediation |
|---|---|---|---|
| QA-01 | P1 | Real acceptance is concentrated in three API files; E2E often depends on local credentials or scratch fixtures. | Build isolated disposable tenants/users and deterministic seeded real entities through supported paths; expire/clean credentials automatically. |
| QA-02 | P1 | CI excludes `tests/acceptance`; without Supabase secrets it runs only three local backend tests without the normal coverage threshold. | Protected releases must require real integration/acceptance and fail explicitly when the environment is unavailable, not silently reduce assurance. |
| QA-04 | P1 | Twelve frontend specs cover 54 feature components; no broad accessibility/visual suite was found. | Prioritize behavior coverage for auth, layouts, roadmap, financial config/deletion, meetings, tenant deletion, navigation permissions, guides, a11y, and representative viewports. |
| QA-05 | P1 | Guide acceptance previously depended on stale shared credentials and needed an ad hoc token workaround. | Replace credential files with deterministic disposable identities and test-only governed token provisioning. |
| QA-06 | Resolved in development | The original audit found no meaningful committed eval datasets. | Four privacy-safe deterministic eval datasets now cover grounded minutes, summaries, nudges/proposed actions, privacy/refusal/correction behavior, and CI executes them. |

### 5.5 Existing incomplete functional promise

| ID | Class | Assessment and recommendation |
|---|---|---|
| CAP-01 | Existing promise | Complete pipeline sort, pagination and archive-state controls (#411) with large-data acceptance. |

### 5.6 Documentation and issue consistency

| ID | Priority | Finding | Impact and required remediation |
|---|---|---|---|
| DOC-01 | P1 | Many deployed dashboard, roadmap, operations, metric, guide, and tenant-deletion issues remain in progress/QA/review. | Vishwa reconciles evidence, closes completed work, opens only residual bugs, and consolidates #446/#514. |
| DOC-02 | P2 | Four guides are canonical while historical tenant-specific/remediation guides remain beside them. | Add a historical banner/front matter, archive where links permit, and validate links. |

## 6. Inconsistencies that require one decision

| Topic | Conflicting truths | Required decision |
|---|---|---|
| AI actions | Development now has the ledger and verified HITL transitions; production intentionally does not. | Keep the environment delta explicit until separately authorized promotion. |
| Finance | Clean model is canonical; active removed-table probes were retired. | Keep compatibility-shaped outputs derived from clean metric values until clients migrate. |
| Precision | Backend owns authoritative Control Tower variance/status results. | Keep browser number conversion limited to chart geometry. |
| Navigation | Menus use three Operations domains; routes/config retain older taxonomy. | Keep stable route aliases; change only broken user behavior. |
| Reports | New and legacy views coexist. | Label source-of-truth, projection, drill-through and deprecated views. |
| CI | Workflow may be green; acceptance may be excluded or reduced to three tests. | Protected releases require deterministic real acceptance. |
| Issues | Features are deployed; issue states remain active. | Vishwa closes against evidence and records residuals separately. |
| Guides | Four guides are canonical; historical guides remain searchable. | Banner/archive historical content and automate link/status checks. |

## 7. Target operating architecture

```text
User intent
  -> Angular task component
  -> typed feature facade/state
  -> authenticated FastAPI route
  -> use-case service
  -> domain policy/calculation
  -> tenant-scoped repository
  -> RLS-protected PostgreSQL

Development artifact
  -> exact commit
  -> explicit dev-only migration where required
  -> real seeded API + browser acceptance
  -> public development deployment evidence
  -> guide and issue reconciliation
```

Backend domain/services own authorization, calculations, state transitions and
dependency rules. Angular owns interaction and presentation. Dashboards
summarize and drill through; operations own entry/workflow; reports reconcile
and export. Service-role access is a reviewed exception. Every environment can
state exactly which code, schema and evidence it runs.

### 7.1 Binding implementation contracts

These contracts turn the audit findings into narrow changes. They preserve
stable routes and passing functionality rather than introducing a parallel
dashboard, finance engine, or AI workflow.

#### AI action ledger

- A proposed action is persisted as `draft`; no operational service is called
  while it remains a draft.
- Confirmation revalidates tenant, actor, expiry, capability, payload hash, and
  guardrails, then atomically changes `draft` to `confirmed` before executing.
  A second confirmer receives conflict and cannot execute the action twice.
- Execution success stores its result. Execution failure stores `failed` and a
  non-sensitive reason. Rejection atomically changes `draft` to `cancelled` and
  executes nothing.
- Ledger reads remain tenant-and-user scoped. Browser credentials cannot insert
  or update ledger rows; only the reviewed backend service-role path can do so.

#### Grounded meeting minutes

- Model-produced decisions, actions, risks, assumptions, parking items, and
  discussion summaries survive only when the cited evidence is found in a
  single captured source segment and the segment supports the claim's critical
  facts.
- Critical facts include numbers, money, percentages, dates, owners, priority,
  status, negation, and approval/commitment language. Evidence from unrelated
  sentences cannot be combined into a stronger claim.
- Deterministic meeting records captured by the platform remain trusted inputs;
  unsupported model output is removed without blocking manual minutes.

#### Authoritative finance

- `financial_metric_values`, active tenant metric definitions, and financial
  scenarios are the reporting source. Consumers resolve meaning through unique
  `semantic_role` values, never labels and only through keys as an explicit
  legacy import boundary.
- A missing or ambiguous required semantic role is a visible configuration
  error. It is never silently replaced with the first matching display metric.
- The intentionally removed `financial_entries` table is not queried by active
  reporting, dashboard, AI-snapshot, or demo-seed paths. Compatibility-shaped
  projections may keep their API field names until clients migrate, but must be
  derived directly from the clean model.
- Backend `Decimal` calculations return money, ratios, deltas, and rollups as
  strings. Angular may convert bounded values only to render chart geometry;
  displayed financial results use backend values.

#### Dashboard, roadmap, and operations

- Operations pages own create/edit/approve/archive actions. Dashboards contain
  summaries, layout controls, and drill-through links, not duplicate ledgers.
- Every changed surface distinguishes loading, true empty, filtered empty,
  forbidden, dependency-unavailable, and request failure where applicable.
- Widget move, resize, hide, restore, save, publish, and reset have keyboard or
  touch-equivalent controls. Move/resize results announce the widget position
  and size through a polite live region.
- Roadmap bars and milestone markers remain native keyboard-activatable
  controls. Partial/missing dates and invalid dependencies produce explicit
  alternatives instead of a blank chart.

#### Initiative pipeline

- Server-side filters, sorting, and pagination use a stable secondary `id`
  order so equal primary values cannot skip or repeat between pages.
- Archive/restore remains tenant scoped and capability checked. URL state is
  the browser source for filters, sort, page, page size, and archived inclusion.
- Active operational selectors and summaries exclude archived initiatives by
  default; explicit archive-management views may include them.

## 8. Development-first functional implementation roadmap

Each package is a vertical user outcome that can be implemented, migrated where
needed, verified through the real API and Angular application, documented, and
deployed independently to development. Production promotion is not part of any
package. Effort is relative, not a calendar promise.

### Functional package F0 — Establish the development baseline

**Priority:** first · **Effort:** Medium · **Runtime change:** none unless a test exposes a defect

Revalidate the capabilities already reported as deployed:

- Operational and Financial Dashboard widgets, personal/default layouts,
  drag/reorder, accessible move, resize, hide, save, publish, and reset;
- Roadmap Explorer full Gantt, dependency connectors, filters, milestone
  selection, and navigation to milestone details;
- Transformation, Financial, and Governance Operations navigation and RBAC;
- tenant-owned canonical metrics, formula dependencies, hide/delete,
  non-resurrection, and exact-key confirmation;
- Platform Admin tenant-deletion preview/confirm using a disposable tenant only;
- platform-admin-only guide visibility and the four canonical guides.

Use seeded development data and real users for all supported roles. Record each
journey as passed, failed, or intentionally unavailable. Do not rewrite a
feature that passes; create a focused residual bug for each failure.

Exit criteria:

- one repeatable browser/API run produces evidence for every listed journey;
- protected `ishirock` and `qa-e2e-20260712-acme-global-manufacturing` tenants
  are never deletion targets;
- broad parent issues are ready for Vishwa closure or have a linked residual;
- F1–F5 start from observed failures rather than stale issue status.

### Functional package F1 — Restore AI action-ledger behavior

**Priority:** high · **Effort:** Medium · **Primary issue:** consolidate #446 into #514

- apply the existing canonical `ai_copilot_actions` migration to
  `transmuter_dev` through the normal development deployment path;
- verify tenant RLS, actor identity, proposal payload, approval/rejection,
  execution outcome, timestamps, failure state, and audit visibility;
- ensure unavailable AI/provider behavior degrades without blocking the core
  meeting/action workflow;
- verify grounded meeting-minutes behavior covered by #451 where it uses the
  existing minutes feature; do not add new AI modules;
- update administration and operations guidance with a real proposed-action,
  approval, rejection, and failure example.

Exit criteria:

- a real tenant user can create an AI proposal without a missing-table error;
- nothing writes to the operational database before HITL approval;
- approval executes exactly once and rejection executes nothing;
- another tenant cannot read or act on the ledger row;
- a disabled or failed provider leaves manual meeting/action functions usable;
- the exact development commit and migration evidence are recorded.

### Functional package F2 — One authoritative financial result

**Priority:** high · **Effort:** Large · **Primary issue:** #499 plus focused child slices

- bind reporting consumers to explicit tenant-scoped semantic metric roles
  rather than display labels or incidental keys;
- return authoritative deltas, ratios, rollups, thresholds, and statuses from
  the backend as decimal strings;
- stop Executive Control Tower and other user-facing components from deriving
  authoritative financial values with JavaScript `Number`;
- characterize and then remove runtime probes/fallbacks for the intentionally
  absent `financial_entries` table where the clean financial model provides
  the canonical result;
- give ledger, workbench, dashboard, report, bridge, payback, and export views
  consistent period, scenario, currency, provenance, and “as of” semantics;
- show a clear configuration error when a required semantic role is missing or
  ambiguous instead of silently selecting a metric.

Exit criteria:

- a deterministic seeded portfolio reconciles exactly across API, initiative
  financials, Financial Dashboard, control tower, bridge, payback, and export;
- high-precision and large-value cases retain decimal correctness;
- renaming a metric label does not change report meaning;
- deleting/hiding a bound metric is blocked or explicitly re-bound;
- no active functional path queries a table deliberately removed by the clean
  financial migration;
- all changed user guides use the same worked values and formulas.

### Functional package F3 — Consistent operations, dashboards, and reports

**Priority:** high · **Effort:** Medium/Large

Apply the following functional contract without broad route churn:

- operational pages own entry, editing, approval, and maintenance;
- dashboards summarize decisions and link to the responsible operation;
- reports reconcile, explain, drill through, and export;
- Initiative Portfolio remains unchanged except for verified bug fixes;
- retain existing URLs as stable technical aliases unless a route itself is
  broken; do not perform a cosmetic URL migration;
- separate dashboard-layout behavior from operations-navigation behavior at the
  API/domain boundary only where the current shared configuration causes an
  observable functional defect;
- standardize loading, true empty, filtered empty, forbidden, stale,
  dependency-unavailable, and error states;
- show data source, scenario/period, refresh/as-of context, and the operational
  destination on key dashboard/report widgets;
- preserve role-aware menu visibility and API enforcement.

Exit criteria:

- ledger entry and every other data-entry action is reachable from Operations,
  not presented as a dashboard maintenance function;
- each key chart drills to the correct filtered operational/report context;
- a user can distinguish no data, no filter matches, no permission, stale data,
  and API failure;
- all supported roles see the right menus and receive matching API outcomes;
- saved dashboard layouts survive refresh and do not alter tenant navigation;
- desktop/mobile and light/dark behavior pass real browser acceptance.

### Functional package F4 — Dashboard and roadmap interaction hardening

**Priority:** medium/high · **Effort:** Medium

- provide keyboard-equivalent widget move and resize, announced position/size,
  undo/reset, responsive constraints, and deterministic persistence;
- retain mouse/touch drag and resize without allowing overlap or inaccessible
  controls;
- ensure required widgets cannot be lost and optional widgets can be restored;
- verify Roadmap Explorer renders for no dates, partial dates, full ranges,
  cross-year ranges, dependency cycles, missing predecessors, and large sets;
- keep milestone bars/markers clickable and keyboard activatable, with detail
  navigation preserving the selected initiative and filter context;
- provide accessible table/list alternatives for chart-only information.

Exit criteria:

- mouse, keyboard, and touch-equivalent dashboard layouts persist identically;
- every layout has a reliable reset path;
- Roadmap never renders an unexplained blank state;
- dependency errors are visible and do not prevent unrelated milestones from
  rendering;
- milestone navigation works from chart and accessible alternative;
- automated axe plus manual keyboard checks pass for the affected surfaces.

### Functional package F5 — Complete initiative pipeline controls

**Priority:** medium · **Effort:** Medium · **Primary issue:** #411

- add server-side sorting with a documented stable secondary order;
- add server-side pagination, total count, page-size limits, and filter
  preservation;
- add active/archived filter semantics and role-authorized archive/restore;
- preserve current search, workstream, owner, stage, health, and other filters;
- retain selection/context when navigating to a record and back where feasible;
- ensure dashboards and selectors exclude/include archived initiatives according
  to an explicit business rule rather than accident.

Exit criteria:

- deterministic large seeded data proves no duplicates/skips across pages;
- concurrent equal-sort values have stable ordering;
- archive/restore is tenant scoped, permission checked, audited, and reversible;
- filters/sort/page are represented in the URL and survive refresh/back;
- empty and filtered-empty states are distinct;
- downstream dashboard, roadmap, meeting, and finance behavior follows the
  documented archive rule.

### Functional package F6 — Consolidated acceptance and guides

**Priority:** continuous, final consolidation · **Effort:** Medium

This is not a late testing phase. Each package adds its acceptance evidence;
F6 assembles it into one repeatable development release candidate:

- disposable test tenant/users and deterministic initiatives, meetings,
  agendas, attendees, sessions, actions, metrics, values, costs, milestones,
  dependencies, dashboard layouts, and archived initiatives;
- real API tests against the running development API;
- real browser tests against the deployed Angular application and API;
- role and cross-tenant negative coverage;
- canonical Administration, User Operations, Dashboard/Reporting, and Platform
  Design guide updates with one consistent worked example;
- Vishwa reconciliation of completed, duplicate, and residual issues.

Exit criteria:

- all F0–F5 acceptance matrices pass on the exact development commit;
- test setup/reset requires no manually prepared browser state;
- no protected tenant is mutated destructively;
- every changed user behavior has an accurate guide example;
- release manifest records development evidence and explicitly states
  “production not promoted”; and
- the resulting development build is a candidate for a future, separately
  reviewed and explicitly authorized production promotion.

### Functional dependency map

```text
F0 observed development baseline
  ├──> F1 AI action ledger
  ├──> F2 authoritative financial results
  ├──> F3 operations/dashboard/report consistency
  │      └──> F4 dashboard + roadmap interaction hardening
  └──> F5 pipeline controls

F1–F5 evidence ──> F6 consolidated dev acceptance and guides

F6 ──> development-ready candidate only
     ──x production promotion (separate future authorization)
```

## 9. Issue strategy

Use this document as the audit record; do not create one untestable mega-issue.
Reuse existing issues and create vertical, independently verifiable slices.

| Existing issue(s) | Disposition |
|---|---|
| #446/#514 | Consolidate into F1, with #514 as the canonical action-ledger issue. |
| #451 | Include only existing AI-minutes grounding behavior in F1; do not expand AI scope. |
| #499 | Use as the F2 semantic financial-role parent. |
| #411 | Use as the F5 pipeline-controls parent. |
| #397/#398 | Reuse the deterministic fixtures for F0/F6 acceptance. |
| #462–#482 | F0 revalidates dashboard, roadmap, and operations navigation; Vishwa closes passing work and creates only focused residuals. |
| #454/#484–#497 | F0 revalidates metric catalogue/deletion; do not reimplement passing behavior. |
| #500, #506–#511, #513 | F0/F6 revalidate guides and tenant deletion, then reconcile issue state. |
| #220/#389/#390 and #505 | Deferred: connectors and deployment-platform remediation are outside this functional batch. |

Create only the missing functional slices when implementation is authorized:

1. F0 development functional baseline and issue reconciliation;
2. F2 legacy financial compatibility retirement;
3. F2 backend-authoritative financial presentation and reconciliation;
4. F3 operational-entry/dashboard/report responsibility and state semantics;
5. F4 accessible dashboard layout and Roadmap interaction hardening;
6. F6 consolidated real development acceptance and guide revalidation.

Each issue includes rollback, observability, real-data acceptance,
documentation impact, and security-review trigger.

## 10. Acceptance matrix

| Concern | Required evidence |
|---|---|
| Isolation | Cross-tenant negative API tests, non-service-role RLS, bypass tests, deletion/export manifest. |
| Finance | Decimal edge cases; formula/scenario/currency/period reconciliation; API/UI/export equality. |
| Dashboard | Real widgets; mouse/keyboard move/resize; responsive persistence/reset; permission, drill-through and error states. |
| Roadmap | Full Gantt, dependencies/cycles, missing dates, filters, click-through, keyboard/mobile. |
| Metrics | Catalogue provisioning, provenance, formulas/roles, dependency blockers, hide/delete/non-resurrection. |
| Meetings/AI | Real meeting data, grounded minutes, privacy masking, HITL, ledger audit, graceful outage. |
| Operations/navigation | Entry only in Operations, correct role menus/API results, dashboard/report drill-through, explicit state semantics. |
| Initiative pipeline | Stable sort/pagination, URL filters, archive/restore audit, downstream archive semantics. |
| Tenant deletion | Disposable preview/full deletion, protected-tenant denial, auth/provider policy, other-tenant preservation. |
| Accessibility | Axe plus keyboard, focus, screen-reader, contrast, motion, zoom/reflow and chart alternatives. |
| Development deployment | Exact commit and required dev-only migration, healthy public dev URL, real touched journeys, release record stating no production promotion. |
| Documentation | Route/table inventory, links, examples against deployed development, historical banners. |

## 11. Risk register

| Risk | Likelihood / impact | Mitigation |
|---|---|---|
| F0 becomes a rewrite of already passing features | Medium / High | Evidence first; create only focused residual bugs. |
| AI ledger migration affects the wrong schema | Low / High | Explicit `transmuter_dev` target, schema preflight, migration verification, no production connection. |
| Financial cleanup changes totals | Medium / High | Golden portfolios and parallel API/UI/export reconciliation. |
| Semantic-role migration leaves tenant metrics unbound | Medium / High | Preview binding report, deterministic canonical mapping, explicit unresolved state, no silent fallback. |
| Dashboard/navigation cleanup changes permissions | Medium / High | Role matrix API/browser tests before and after each vertical slice. |
| Pipeline pagination skips or duplicates initiatives | Medium / High | Stable secondary key and deterministic large-data/concurrency tests. |
| Test identities leak | Low / High | Disposable least-privilege identities, secret manager, expiry and cleanup. |
| Issue cleanup hides defects | Medium / Medium | Close only with evidence; open focused residual before broad parent closure. |
| Dev-only fixes accumulate into one risky release | Medium / Medium | Deploy F1–F5 independently to development and record exact evidence per slice. |

## 12. Do now, next, later, and not yet

### Completed functional packages

- F0–F6 were implemented, accepted in development, and merged through PR #525.
- AI ledger/HITL, financial authority/semantic roles, operational versus
  dashboard responsibility, keyboard-capable dashboard/Roadmap interactions,
  pipeline controls, deterministic five-tenant acceptance, guides, and stale
  issue reconciliation are complete.
- The original dashboard, roadmap, operations, metrics, guide, tenant-deletion,
  and remediation issues have been reconciled against implementation evidence.

### Residual hardening now

- Publish a secret-free Microsoft 365 readiness contract and operator panel;
  live Entra registration and organizer consent remain external environment
  actions, and production consent remains excluded.
- Make Investments & Payback distinguish loading, API failure, successful empty,
  and populated states while showing source/scenario/year/currency/load time.
- Add a protected, credential-required real development accessibility workflow
  covering representative dashboards, Roadmap, pipeline, payback, Microsoft
  readiness, and keyboard interactions. Automated axe evidence supplements,
  but does not replace, manual keyboard/screen-reader/zoom review.

Reconciliation evidence (10 August 2026): the residual implementation is on PR
`#535` and deployed to development. The real seeded-browser suite passed all
five representative pages with zero configured axe violations, browser errors,
or HTTP 5xx and passed the dashboard, Roadmap, and pipeline keyboard journeys.
The real API returned seven exact Microsoft scopes, eleven governed payback
rows, and denied a viewer with `403`. Microsoft correctly remains disconnected
until an environment administrator completes the external Entra registration
and tenant organizer consent; that external action and every production action
remain outside this delivery.

### Deferred from this plan

- all production work and promotion;
- capacity/resource planning and other product expansion;
- connector expansion and production Microsoft 365 consent;
- broad infrastructure, security, observability, dependency, or architecture
  modernization not required for F0–F6.

### Do not build yet

- another dashboard for data belonging in an operational ledger/workbench;
- a second financial engine in frontend or reporting;
- more connectors before Microsoft 365 isolation/audit/token operations;
- opaque AI writes without HITL, provenance, and evaluation;
- route churn without evidence aliases are insufficient;
- a broad financial or meeting rewrite.

## 13. Governance and definition of done

For each remediation slice:

1. Vishwa syncs/reuses an issue and sets `status:in-progress`.
2. Netra records outcome, non-goals, boundary, failure states and acceptance.
3. Vastu records architecture, migration, compatibility, rollback and
   observability.
4. Chitra defines affected interaction, responsive, theme, empty/error and
   accessibility states.
5. Karya/Rupa implement thin routes/components over service/domain behavior.
6. Prahari reviews auth, JWT, RLS, service role, AI tools, connectors and
   security-sensitive configuration.
7. Aksha verifies real API and browser behavior with isolated deterministic
   sample data; smoke/mock-only evidence is insufficient.
8. Sthira proves development deployment, migration, health, rollback,
   monitoring and documentation readiness.
9. Vishwa reconciles evidence, residual risk, docs and issue state.
10. Production remains a separate explicit founder decision.

Done means implementation, schema, authorization, tests, observability,
rollback, documentation, and deployed development evidence all agree.

## 14. Limitations and refresh policy

- Runtime and schema observations are point in time; recheck before acting.
- No production mutation occurred, so authenticated production journeys could
  not be assessed while unavailable.
- Large file/count findings indicate concentration, not defects by themselves.
- Index changes require production-like data and query plans.
- Advisory severity requires reachability analysis; it is not proof of exploit.
- This audit does not replace Prahari threat modeling, Aksha accessibility
  testing, controller-led financial reconciliation, or disaster recovery.

Refresh the active functional status after F1–F3 and again after F6 development
acceptance. The deferred full-platform findings can be reprioritized only by a
later explicit scope decision. Resolved findings retain evidence and resolution
date rather than disappearing.

## 15. Conclusion

Transmuter is feature-rich enough to support a credible transformation office.
The selected next phase is functional consolidation and proof in development,
not production work or product expansion. F0–F6 make existing user journeys,
financial results, dashboards, operational entry, reports, roadmap interactions,
AI actions, pipeline controls, issue state, and guides tell the same story. The
outcome is a development-validated release candidate that can be considered for
production only through a later, explicit decision.
