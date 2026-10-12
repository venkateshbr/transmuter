# Transmuter Platform Design and Traceability Guide

Last reviewed: 2026-08-10

This is the comprehensive implementation-facing guide for Transmuter platform
administrators, product owners, architects, developers, testers, and support
engineers. It traces the shipped product from business capability and user
interface through FastAPI contracts, service and repository logic, PostgreSQL
records, integrations, security controls, and deployment. It is published only
under **Platform Admin → User Guides → Design**.

The guide is source-derived from the Angular route registry, all FastAPI
routers, service and repository modules, the canonical Supabase migrations,
the current `transmuter_dev` schema, deployment definitions, tests, and the
code knowledge graph. Counts describe the reviewed revision and are a drift
signal, not a permanent product limit:

| Surface | Reviewed inventory |
|---|---:|
| Angular feature components | 54 |
| FastAPI route operations | 308 |
| FastAPI router modules | 26 |
| Service modules | 37 |
| Repository modules | 19 |
| Canonical SQL migrations | 55 |
| Current application tables | 82 |
| True tenant-owned tables | 80 |
| Canonical table absent from deployed schemas | `ai_copilot_actions` |

## 1. How to use this guide

Use the feature traces when changing behavior or diagnosing a defect:

```text
Business outcome
  → Angular route and component
  → ApiService request with signed access token
  → FastAPI router and authorization dependency
  → service-layer rules and calculations
  → repository or explicitly tenant-scoped data access
  → PostgreSQL tables, functions, constraints, and RLS
  → audit, observability, integration, and acceptance evidence
```

A dashboard is a decision surface, not an entry form. Transaction entry,
approval, validation, allocation, locking, import, and maintenance live under
Transformation Management, Financial Operations, Governance & Cadence,
Initiatives, Meetings, People, or Admin.

The canonical source locations are:

| Layer | Source |
|---|---|
| Browser routes | `apps/web/src/app/app.routes.ts` |
| Browser features | `apps/web/src/app/features/` |
| Navigation and permissions | `apps/web/src/app/app.ts`, `apps/web/src/app/core/rbac/` |
| API composition | `apps/api/app/main.py` |
| API routes | `apps/api/app/routers/` |
| Request/response contracts | `apps/api/app/domain/` |
| Business rules | `apps/api/app/services/` |
| Data access | `apps/api/app/repositories/` |
| Database history | `supabase/migrations/` |
| Jobs | `apps/api/app/jobs/` |
| Hermes integration | `integrations/hermes/` |
| Runtime/deployment | `docker-compose.hostinger.yml`, `infra/hostinger/` |
| Design system | `team/DESIGN_SYSTEM.md` |

## 2. Runtime architecture

```text
Browser
  Angular 21 standalone SPA
  lazy routes, CSS-variable themes, auth/loading interceptors
        │ HTTPS; /api same-origin proxy
        ▼
FastAPI
  security middleware → JWT/RBAC dependencies → thin routers
  → services → repositories / tenant-scoped Supabase client
        │
        ├── Supabase Auth: identity, sessions, admin user lifecycle
        ├── PostgreSQL 15: transmuter_dev or transmuter schema, RLS
        ├── Stripe: checkout, webhook, portal, subscription state
        ├── Microsoft Graph: OAuth, calendar, online meetings, transcripts
        ├── OpenRouter/PydanticAI: optional AI reasoning
        ├── Hermes: optional private read orchestration
        ├── Resend: invitations, minutes, nudges
        └── Langfuse/Logfire/Sentry: traces, metrics, failures

Background: Procrastinate uses PostgreSQL for scheduled status-nudge jobs.
Deployment: isolated dev and production Docker Compose projects use the shared
self-hosted Supabase platform but separate application schemas and scoped auth
claims.
```

The frontend never supplies tenant authority. The API derives the current user,
tenant, and role from a signed token, validates that authority against the
canonical user record where required, and creates tenant-scoped services. Every
tenant query must include the active tenant. RLS is a second enforcement layer.

## 3. Roles and authorization

| Role | Business scope |
|---|---|
| `platform_admin` | Cross-tenant platform console, billing price configuration, tenant lifecycle, and published guides; not a tenant portfolio role |
| `transformation_office` | Full tenant setup, portfolio operations, governance, and financial configuration |
| `tenant_admin` | Users, access, tenant settings, dimensions, dashboard and governance configuration, billing portal |
| `pmo_lead` | Governance, meetings, actions, milestones, risks, KPIs, and cadence |
| `finance_lead` | Financial configuration, plans, actuals, benefits, costs, shared costs, and validation |
| `workstream_lead` | Assigned-workstream portfolio and execution evidence |
| `initiative_owner` | Owned-initiative master data and assigned execution/financial evidence |
| `business_benefit_owner` | Portfolio visibility and benefit-realization evidence |
| `executive_sponsor` | Read-only executive portfolio and financial decisions |
| `viewer` | Read-only management portfolio and dashboard access |

Angular route data hides or blocks unauthorized controls, but the API is the
authoritative permission boundary. `require_role` and operating-model
permissions guard routes; service methods apply ownership/workstream rules; RLS
and tenant predicates constrain data. Dev and production claims are namespaced
inside Supabase `app_metadata` so the shared Auth directory does not grant a
production role merely because the subject has a dev role.

## 4. Public site, onboarding, identity, and billing

### 4.1 Marketing and self-service onboarding

| Trace | Implementation |
|---|---|
| Business feature | Explain the platform, select a plan, pay, and provision a tenant exactly once |
| UI | `/`, `/get-started`, `/subscription/success`; `HomeComponent`, `GetStartedComponent`, `SubscriptionSuccessComponent` |
| API | `GET /billing/config`; `POST /billing/checkout-session`; `POST /billing/checkout-completion`; `POST /billing/webhook` |
| Logic | `BillingProvisioningService` validates server-owned plan data, creates/resumes signup intent, verifies Stripe state/signature, idempotently creates organization/subscription/admin, and runs `TenantBootstrapService` |
| Data | `signup_intents`, `subscription_plans`, `tenant_subscriptions`, `organizations`, `users`, plus Stripe IDs and status metadata |
| External | Stripe Checkout and webhook; Supabase Auth initial user; optional Resend messaging |

Self-service signup collects and confirms the initial administrator password.
After verified provisioning, that administrator signs in with the chosen
password; this flow does not rely on a generated or mailed password. People
invitations are a separate setup lifecycle.

Pricing IDs are controlled in the platform console. Browser-supplied price IDs
are never trusted. Checkout completion and webhooks converge on the same
idempotent provisioning rules. A new tenant receives reporting defaults,
dashboard registry entries, governance/config shells, and the versioned
tenant-owned financial metric catalogue.

### 4.2 Authentication and profile

| Trace | Implementation |
|---|---|
| Business feature | Login, refresh, invite acceptance, password change, current profile |
| UI | `/auth/login`, `/auth/register`, `/auth/accept-invite`, `/auth/change-password`, `/profile` |
| API | `/auth/login`, `/auth/register`, `/auth/refresh`, `/auth/accept-invite`, `/auth/me`, `/auth/change-password` |
| Logic | Auth router validates Supabase identity, canonical tenant authorization, account status, namespaced metadata, password-change requirement, and token minting; `PeopleInviteAcceptanceService` completes invitations |
| Data | Supabase `auth.users`; application `users`, `user_invites`, `user_workstreams`, `organizations` |
| Controls | Rate limits on auth writes, JWT algorithm/secret validation, scoped claims, disabled-user checks, no authorization in user-editable metadata |

The Angular auth interceptor adds the access token, handles expiration, and
clears invalid sessions. The auth guard protects lazy routes and evaluates role
or permission metadata before activation.

### 4.3 Tenant billing administration

Tenant admins read subscription state and open the Stripe Billing Portal through
`GET /admin/billing` and `POST /billing/portal-session`. Platform administrators
manage the four launch Price IDs under `/platform/billing/stripe-prices`.
Provider status is stored locally for product decisions, while Stripe remains
the payment system of record.

## 5. Platform administration

| Trace | Implementation |
|---|---|
| Business feature | Cross-tenant readiness, billing overview, price configuration, safe tenant deletion, design and operating guides |
| UI | `/platform`, `/platform/guides`, `/platform/guides/:slug`; `PlatformConsoleComponent`, `PlatformGuidesComponent` |
| API | `GET /platform/overview`; platform price GET/PUT; tenant delete-preview/DELETE; guide list/detail |
| Logic | `stripe_price_configuration`; `PlatformTenantDeletionService`; `PlatformTenantRepository`; `platform_guides` Markdown renderer |
| Data | `organizations`, `users`, `tenant_subscriptions`, `signup_intents`, `platform_billing_price_config`, and dynamic inventory of every tenant table |
| Authorization | Router-wide `platform_admin`; service-role-only deletion RPC; platform pseudo-tenant rejected |

Complete tenant deletion locks and confirms the organization, captures a dynamic
table count, and deletes the aggregate in one PostgreSQL transaction. All true
tenant tables have a direct cascade ownership constraint. Supabase Auth cleanup
occurs after the database commit and has an explicit incomplete-cleanup result
because external identity deletion cannot participate in the database
transaction.

## 6. Tenant administration and master data

### 6.1 Administration workbench

| Trace | Implementation |
|---|---|
| Business feature | Configure organization, strategic dimensions, finance, governance, dashboards, integrations, billing, audit, and controlled cleanup |
| UI | `/admin`; `AdminComponent` with setup, organization, strategic parameters, financial configuration, governance, dashboards, Microsoft 365, billing, audit, and cleanup tabs |
| API | `/admin/settings`, `/admin/setup-status`, `/admin/launch-readiness`, dashboard configuration, gate criteria, audit logs, cleanup preview/actions; financial/governance endpoints described below |
| Logic | `AdminService`, `DashboardConfigService`, `FinancialService`, `GovernanceService`, `MeetingIntegrationService` |
| Data | `organizations.settings`, master-data tables, configuration tables, `tenant_dashboard_config`, `audit_log`, integration tables |

Setup status is derived from real configuration rather than a manually checked
list. Initiative creation is blocked when mandatory tenant foundations are
missing. Strategic-reference reset and portfolio cleanup expose previews and
guarded operations rather than silently breaking linked records.

### 6.2 Business units and workstreams

| Trace | Implementation |
|---|---|
| UI | Admin strategic parameters and initiative selectors |
| API | CRUD `/business-units`; CRUD `/workstreams` |
| Logic | `BusinessUnitService`/`BusinessUnitRepository`; `WorkstreamService`/`WorkstreamRepository`; dependency checks before delete |
| Data | `business_units`, `workstreams`, `initiative_business_units`, `user_workstreams`, `initiatives.workstream_id` |

Organization settings also hold tenant-defined markets, themes, tags, fiscal
calendar, reporting currency, nudge policy, and governance/financial policies.

### 6.3 People and invitations

| Trace | Implementation |
|---|---|
| Business feature | Manage users, roles, workstream assignments, invitations, deactivation, ghost users, password recovery |
| UI | `/people`; `PeopleComponent` |
| API | `/people`, `/users`, `/users/{id}`, user lifecycle actions, `/invites` actions |
| Logic | `PeopleService`, `PeopleInviteAcceptanceService`, `PeopleRepository`, `EmailDeliveryService`; protects last-admin and assignment integrity |
| Data | `users`, `user_invites`, `user_workstreams`, `initiative_team`; Supabase Auth identities |

Ghost users allow historical ownership without active login. Deactivation does
not rewrite historical evidence. Invitations store only a hash of the acceptance
token and have expiry, delivery, resend, revoke, and acceptance states.

## 7. Initiatives and portfolio management

### 7.1 Pipeline, matrix, create/import, and archive

| Trace | Implementation |
|---|---|
| Business feature | Capture, classify, search, filter, import/export, archive, and restore the transformation portfolio |
| UI | `/initiatives/pipeline`, `/initiatives/matrix`, `/initiatives/new`, `/initiatives/:id/edit` |
| API | `/initiatives` CRUD; export/template/import preview/import; archive/restore; intake suggestions/extraction/create |
| Logic | `InitiativeService` orchestrates validation, codes, assignments, audit, financial setup, and related domain services; `InitiativeRepository`; workbook parsers/builders |
| Data | `initiatives`, `initiative_business_units`, `initiative_team`, `business_units`, `workstreams`, `users`, `initiative_intake_workflow_runs` |

Initiative codes are tenant-scoped and stable. Archive is the normal
non-destructive lifecycle action; hard delete is restricted and dependency
aware. The matrix and pipeline use the same role-scoped initiative population
as dashboard drill-throughs.

### 7.2 Initiative detail

`/initiatives/:id` composes independently maintained tabs while keeping one
authoritative initiative identity.

| Tab | API/service | Principal tables |
|---|---|---|
| Overview and summary | initiative GET/PUT and summary GET/PATCH; `InitiativeService` | `initiatives`, `initiative_business_units` |
| Team | initiative-team GET/POST/DELETE | `initiative_team`, `users` |
| Financials | `FinancialService` route family | financial tables in section 8 |
| Milestones | `MilestoneService` | `milestones`, `milestone_checklist`, `milestone_dependencies` |
| Risks | `RiskService` | `risks` |
| KPIs | `KPIService` | `kpis`, `kpi_entries` |
| Governance | `GovernanceService` | `stage_gate_definitions`, `gate_criteria`, `stage_gates`, `gate_submissions` |
| Dependencies | `ExecutiveControlService` | `initiative_dependencies` |
| Status updates | `StatusUpdateService` | `status_updates`, `nudge_log`, context records |

### 7.3 AI-assisted intake and context

Narrative intake can extract a draft, suggest KPIs, scan risk patterns, and
create an initiative only after the user approves the proposed fields. Workflow
runs store the original text, extracted draft, suggestions, state, expiry, and
resulting initiative. The initiative context service builds bounded context from
portfolio records and `portfolio_rag_documents`; it does not grant additional
record access.

## 8. Financial configuration and operations

### 8.1 Configuration engine

| Trace | Implementation |
|---|---|
| Business feature | Define tenant financial language, formulas, scenarios, cost taxonomy, bridge presentation, attributes, annual baselines, and reporting policy |
| UI | `/admin` Financial Configuration; initiative financial-scope route |
| API | `/admin/financial-configuration`; `/financial-configuration`; `/financial-engine-configuration`; metric/scenario/category/bridge/attribute CRUD; annual baseline and reporting-setting endpoints |
| Logic | `FinancialService`, `FinancialRepository`, `FinancialMetricCatalogInstaller`, formula parser/evaluator, dependency-impact checks |
| Data | `financial_metric_definitions`, `financial_metric_formula_dependencies`, `financial_metric_catalog_installations`, `financial_scenarios`, `financial_cost_categories`, `financial_bridge_rows`, `financial_bridge_metric_memberships`, `financial_attribute_definitions`, `financial_config_groups`, `financial_config_items`, `financial_tenant_annual_baselines` |

Metrics are tenant-owned—even installed defaults. Formula expressions resolve
immutable metric keys, are cycle checked, and store normalized dependency rows.
Percentage formulas evaluate from aggregated numerator and denominator inputs;
they are not summed row-by-row. Missing inputs and zero denominators produce an
explicit calculation status rather than a misleading zero. Financial values use
PostgreSQL `NUMERIC(15,4)`, Python `Decimal`, and JSON strings.

Deletion first computes dependency impact across formulas, values, benefit
lines, scope, bridge membership, baselines, and shared-cost drivers. A used
metric is blocked and can be hidden. An unused metric requires exact-key
confirmation. Deleted starter metrics are not automatically reinstalled.

### 8.2 Initiative financial planning

| Trace | Implementation |
|---|---|
| UI | `/initiatives/:id/financial-scope` and Financials tab |
| API | initiative financial grid GET/PUT; selections/scope; benefit lines; metric values; cost lines; assumptions; forecasts; baseline; scenario summary; value bridge; break-even; Excel import/export |
| Logic | `FinancialService` validates enabled scope, fiscal periods, formulas, value types, phasing, inflation, plan locks, actual-entry permissions, and rollups |
| Data | `initiative_financial_scope`, `initiative_financial_selections`, `financial_metric_values`, `financial_benefit_lines`, `financial_cost_lines`, `financial_cell_assumptions`, `financial_forecasts`, `financial_initiative_annual_baselines` |

The financial grid is a projection over configured metrics, scenarios, periods,
benefit lines, costs, and formulas—not a spreadsheet table stored verbatim.
Workbook import uses the same validation as UI writes. Once a plan is locked,
plan inputs remain immutable while permitted actuals and forecasts continue in
their own records.

### 8.3 Benefit validation and realization

| Trace | Implementation |
|---|---|
| UI | `/financials/benefits-register`, `/financials/benefit-tracking`, initiative Financials |
| API | benefit-line submit/validate/reject/handoff/events; benefit ledger CRUD/import/summary |
| Logic | Finance validation state machine, evidence and commentary rules, accountable owner handoff, risk adjustment, ledger reconciliation |
| Data | `financial_benefit_lines`, `financial_benefit_line_validation_events`, `benefit_realization_ledger`, `initiative_value_realization_notes`, `users` |

A benefit definition, its Finance validation history, and period realization
ledger are separate records. This preserves who asserted the benefit, who
validated it, the approved evidence, and what was later realized.

### 8.4 Bankable plans, forecasts, target locks, and waterline

| Trace | Implementation |
|---|---|
| UI | `/financials/bankable-plan`, `/financials/waterline` |
| API | bankable-plan current/history/rebaseline; forecast GET/PUT; workstream target-lock preview/current/create |
| Logic | approved gate triggers immutable versioned snapshot; rebaseline creates a new version; target lock freezes included initiatives and value basis; waterline compares locked commitment with current outlook |
| Data | `bankable_plans`, `gate_submissions`, `financial_forecasts`, `workstream_target_locks`, initiative financial tables |

Snapshots are versioned JSON contracts with schema version and provenance; they
are never silently recomputed as if historical approval used today's
configuration.

### 8.5 Shared costs

| Trace | Implementation |
|---|---|
| Business feature | Allocate central transformation costs transparently and reconcile them before reporting/posting |
| UI | `/shared-costs`; `SharedCostsComponent` |
| API | shared-cost config/reporting settings; pool, period, rule, target, weight, run, preview, approve, lock, void, allocation routes |
| Logic | `ExecutiveControlService`/`ExecutiveControlRepository`; rule versioning; candidate filtering; metric/manual/equal drivers; missing-basis policy; caps/floors; Decimal allocation and rounding; reconciliation; optional posting |
| Data | `shared_cost_pools`, `shared_cost_pool_periods`, `shared_cost_allocation_rules`, `shared_cost_allocation_targets`, `shared_cost_allocation_weights`, `shared_cost_allocation_runs`, `shared_cost_allocations`, `shared_cost_allocation_exceptions`, `shared_cost_allocation_audit_events`, `shared_cost_reporting_settings`, optional posted `financial_cost_lines` |

The state flow is pool → policy → preview → approved run → locked allocation
ledger → optional initiative posting/reporting. A locked run is evidence; a
correction uses a new/voided run rather than rewriting the approved mathematics.

## 9. Dashboards and reporting

### 9.1 Operational Dashboard

| Trace | Implementation |
|---|---|
| UI | `/dashboard`; `DashboardComponent`; configurable widget grid |
| API | `GET /dashboard`, configuration, layout GET/PUT/DELETE, executive PDF |
| Logic | `DashboardService`/`DashboardRepository`, `DashboardConfigService`, `DashboardLayoutService`; role-scoped portfolio, filters, required-widget constraints, personal/role layouts |
| Data | initiatives, milestones, risks, KPIs, actions, status, governance, financial rollups, `tenant_dashboard_config`, `dashboard_layouts` |

The decision rail and required widgets surface intervention needs first.
Supporting widgets can be reordered by drag or keyboard controls and resized to
approved presets. Layout changes never change data authorization.

### 9.2 Financial Dashboard and analytical views

| Route | Business question | API projection |
|---|---|---|
| `/financials` | Is committed value being realized and at what cost? | `/portfolio/financials`, value bridge, value ramp, contributors |
| `/financials/initiative-portfolio` | How does value compare across initiatives? | `/portfolio/initiative-portfolio` |
| `/financials/investments-payback` | Which investments pay back and when? | `/portfolio/investments-payback` |
| `/financials/benefits-register` | Which benefits exist and are validated? | `/portfolio/benefits-register` |
| `/financials/bankable-plan` | Which commitments are approved/versioned? | bankable-plan route family |
| `/financials/benefit-tracking` | How do actual benefits compare with plan? | benefit ledger summaries |
| `/financials/waterline` | How does pipeline/outlook compare with locked workstream targets? | target-lock route family |

`FinancialService` and `FinancialRepository` are the authoritative calculation
path. Dashboard, board pack, workbook, contributor drawer, and control-tower
numbers must use the same semantic role, scenario, fiscal calendar, filter, and
shared-cost treatment.

### 9.3 Executive Control Tower and reports

`/reports/control-tower` uses `ExecutiveControlService` to combine dependency,
governance, direct benefit/cost, allocated shared cost, and burdened net-value
views. Report APIs also expose owner cockpit and investor summary projections.
Reports are read-only and drill back to source records.

### 9.4 Operations landing pages

`/operations`, `/operations/transformation`, `/operations/financial`, and
`/operations/governance` are navigation workbenches. They do not own business
data; they route users to Transformation Management, Financial Operations, and
Governance & Cadence source workflows according to role permissions and the
tenant dashboard/navigation registry.

## 10. Delivery controls

### 10.1 Milestones and Roadmap Explorer

| Trace | Implementation |
|---|---|
| UI | `/progress`, `/progress/roadmap`, initiative Milestones tab; `MilestonesComponent`, `RoadmapComponent`, `RoadmapGanttComponent` |
| API | milestone portfolio/initiative/detail CRUD, checklist, dependencies, pressure; `/portfolio/roadmap` |
| Logic | `MilestoneService`/`MilestoneRepository`; scheduling normalization, dependency type/lag validation, cross-tenant rejection, self/cycle rejection, pressure recalculation |
| Data | `milestones`, `milestone_checklist`, `milestone_dependencies`, `initiatives` |

The Gantt renders planned start-to-end bars and milestone diamonds, connects
dependencies, exposes unscheduled records separately, and navigates to the
initiative/milestone detail. It is a read-only portfolio visualization; editing
stays with the initiative milestone workflow.

### 10.2 Initiative dependencies

Initiative-level dependencies are distinct from milestone scheduling links.
`ExecutiveControlService` validates upstream/downstream initiatives, status,
severity, owner, due date, and optional linked milestone/action. Records live in
`initiative_dependencies` and appear in initiative detail and executive control.

### 10.3 Action items

`/progress/action-items` reads portfolio actions and updates status, assignment,
priority, and due date through `MeetingService`. `action_items` may originate
from a meeting session or be linked directly to an initiative. Meeting creation
and AI extraction use the same record model.

### 10.4 Status cadence and nudges

| Trace | Implementation |
|---|---|
| UI | `/progress/status-updates` and initiative Status Updates tab |
| API | portfolio/compliance/nudges; initiative draft/generate/create/update/submit/delete; manual and daily nudge routes |
| Logic | `StatusUpdateService`/`StatusUpdateRepository`; cadence due/overdue calculation; deterministic or AI-assisted drafts; submit updates headline status; `NudgeDeliveryService` |
| Data | `status_updates`, `nudge_log`, `initiatives`, `initiative_context` projections |

The Procrastinate job in `jobs/status_nudges.py` runs the due-status notification
workflow. Core status functionality remains available when email or AI is
unavailable.

## 11. Governance, risks, and KPIs

### 11.1 Stage gates

| Trace | Implementation |
|---|---|
| UI | `/pmo/governance`, Admin Governance, initiative Governance tab |
| API | stage-definition and criterion CRUD; initiative gate status/criteria/submit; portfolio submissions; decide aliases |
| Logic | `GovernanceService`/`GovernanceRepository`; required criteria snapshot, approver roles, submission state, audit, optional bankable-plan trigger |
| Data | `stage_gate_definitions`, `gate_criteria`, `stage_gates`, `gate_submissions`, `audit_log`, `bankable_plans` |

The submission stores the criteria snapshot used at the time. Later edits to
the tenant gate configuration do not rewrite historical approval evidence.

### 11.2 Risks

`/pmo/risks` and the initiative Risks tab call portfolio heatmap/list and
initiative CRUD APIs. `RiskService` derives rating from likelihood and impact,
validates ownership/status, records escalation/mitigation, and writes audit
evidence through `RiskRepository` and `AuditRepository`. Data lives in `risks`.

### 11.3 KPIs

`/pmo/kpis` and the initiative KPI tab call portfolio pulse/list and initiative
definition/entry APIs. `KPIService` validates metric unit, frequency, series,
and base/high/actual values. `kpis` holds the definition; `kpi_entries` holds
period values.

## 12. Meetings and Microsoft 365

### 12.1 Meeting series, sessions, and minutes

| Trace | Implementation |
|---|---|
| UI | `/meetings`, `/meetings/:id`, `/meetings/sessions/:id` |
| API | 38 meeting operations covering series, sessions, agendas, attendees, initiative links, artifacts, transcripts, minutes, external events, cancel/delete |
| Logic | `MeetingService`/`MeetingRepository`; timezone and recurrence validation; start creates session snapshots; end lifecycle; artifacts/action/risk conversion; minutes generation and delivery |
| Data | `meetings`, `meeting_attendees`, `meeting_initiatives`, `meeting_workstreams`, `agenda_items`, `meeting_sessions`, `meeting_session_agenda_items`, `meeting_session_attendees`, `meeting_artifacts`, `action_items`, `risks`, `meeting_notes_workflow_runs` |

The meeting series is a reusable cadence definition. A live session snapshots
agenda and attendees so later edits to the series do not rewrite what happened.
Minutes are generated from session notes/transcript and artifacts and can be
sent only through the governed workflow.

### 12.2 Microsoft 365 connector

| Trace | Implementation |
|---|---|
| UI | Admin Microsoft 365 tab with platform readiness, tenant-owned Entra Directory ID, connection/consent state and next action; meeting/session scheduling controls |
| API | integration status; readiness; tenant configuration PUT; OAuth start/callback/disconnect; meeting/session external-event creation; transcript sync |
| Logic | `MeetingIntegrationService`, `MeetingIntegrationRepository`, `MicrosoftGraphMeetingProvider`; platform-managed multitenant app credential; tenant-specific authority; PKCE/state/browser binding; deployment+directory fingerprint; encrypted tokens; generation and Graph-scope validation |
| Data | `microsoft_graph_tenant_configs`, `integration_connections`, `integration_oauth_states`, `meeting_external_events` |
| External | Microsoft Entra OAuth and Graph calendar/online meeting/transcript APIs |

Connector failure degrades only integration actions. Local meetings, agendas,
artifacts, minutes, and actions continue. Disconnect/delete removes Transmuter
tokens and mappings but does not claim to remove provider-retained calendar or
compliance records.

The Microsoft application/client credential belongs to the Transmuter
environment and remains in its secret store. Callback and scopes are derived or
code-owned. Each customer tenant configures only its Entra Directory ID; the
verified directory, organizer, actual granted scopes, consent context and
encrypted tokens remain tenant-scoped. Directory changes require disconnect and
fresh consent.

The shipped connector mode and the deferred enterprise option are deliberately
separate:

| Mode | Application ownership | Tenant isolation | Product status |
|---|---|---|---|
| Transmuter managed | One multitenant application/client credential per Transmuter environment | Customer-specific Directory ID, service principal, consent, authority, organizer, grants, OAuth state and encrypted tokens | Implemented and accepted in development |
| Customer managed (BYOA) | Separate customer-owned application registration and credential | All of the above plus a tenant-specific application identity and credential lifecycle | Not implemented; requirements tracked in GitHub #546 |

BYOA must be implemented as a distinct fail-closed connector mode. It requires
a managed secret vault, write-only credential onboarding, safe metadata and
expiry reporting, atomic rotation, app/tenant validation, fresh consent and no
fallback or token reuse between application registrations. A client secret must
never be added to `microsoft_graph_tenant_configs` or exposed by readiness.

## 13. AI architecture

### 13.1 Built-in Transmuter AI

`/pmo/ai-insights` calls `POST /ai/chat`, lists tools, and confirms proposed
actions. `AIService` composes tenant-scoped services for initiative, financial,
risk, milestone, and KPI tools. Read answers can be deterministic or
PydanticAI/OpenRouter-assisted. A write request creates a tenant/user-bound,
hashed, expiring draft in the canonical `ai_copilot_actions` ledger. The
business record is not changed until the same authorized user confirms it.
Audit, confidence, latency, review, and correction evidence uses
`agent_audit_log`, `agent_metrics`, and `agent_corrections`.

The `ai_copilot_actions` migration is now applied to development and remains
intentionally absent from production pending an explicit promotion. The service treats a
missing ledger as an optional-schema failure and does not let it block ordinary
portfolio use, but durable AI write drafts require that migration to be applied.

### 13.2 Optional Hermes runtime

`TransmuterAIRuntime` can send a PII-masked read prompt and encrypted short-lived
context reference to the private Hermes service. Hermes can call only allowlisted
read tools through `/ai-tools/execute`. `HermesToolBrokerService` decrypts the
context, rejects caller-supplied authority, rechecks the canonical user, and
returns PII-safe aggregate read packs. Write intent stays in built-in Transmuter
AI. Hermes failure falls back to the built-in runtime when configured.

## 14. Search, files, and exports

Global search uses `GET /search`, `SearchService`, and `SearchRepository` to
return role- and tenant-scoped results across initiatives, milestones, risks,
and users. Search is navigation, not a bypass around record permissions.

Initiative and financial workbook builders/parsers support templates, preview,
import validation, record updates, and exports. The portfolio board pack and
executive PDF are generated server-side from authoritative service projections.
Uploaded/imported content is size controlled by API middleware and validated
before database writes.

## 15. API module catalogue

The table maps all 26 router modules. A route family may contain multiple
method/path variants; the reviewed operation count totals 308.

| Router | Operations | Endpoint families | Primary logic |
|---|---:|---|---|
| `health` | 2 | `/health`, `/metrics` | runtime and SLO snapshots |
| `auth` | 7 | login, register, refresh, invite, profile, password | auth router, bootstrap/invite services |
| `billing` | 5 | config, checkout, completion, portal, webhook | `BillingProvisioningService` |
| `platform` | 7 | guides, overview, prices, tenant deletion | platform services/repository |
| `admin` | 17 | settings, readiness, dashboards, cleanup, criteria, audit | `AdminService`, dashboard config |
| `business_units` | 4 | business-unit CRUD | `BusinessUnitService` |
| `workstreams` | 4 | workstream CRUD | `WorkstreamService` |
| `people` | 15 | users, lifecycle, assignments, invites | `PeopleService` |
| `initiatives` | 22 | portfolio CRUD, archive, import/export, intake, summary/context | `InitiativeService` |
| `team` | 3 | initiative team links | tenant-scoped team data access |
| `financials` | 73 | planning, benefits, costs, formulas, baselines, plans, locks, reports | `FinancialService` |
| `executive_control` | 30 | initiative dependencies, shared costs, reports | `ExecutiveControlService` |
| `dashboard` | 6 | dashboard projection, layouts, PDF | dashboard services/repository |
| `milestones` | 14 | milestone/checklist/dependency/pressure/roadmap | `MilestoneService` |
| `dependencies` | 2 | milestone dependency lists | `MilestoneService` |
| `action_items` | 4 | initiative/portfolio actions | `MeetingService` |
| `status_updates` | 13 | cadence, drafts, submit, nudges | `StatusUpdateService` |
| `governance` | 18 | definitions, criteria, submissions, decisions | `GovernanceService` |
| `risks` | 6 | portfolio/heatmap/initiative CRUD | `RiskService` |
| `kpis` | 7 | portfolio pulse and initiative CRUD/entries | `KPIService` |
| `meetings` | 38 | series, sessions, agendas, attendees, artifacts, transcript, minutes | `MeetingService` |
| `meeting_artifacts` | 2 | artifact update/delete compatibility paths | `MeetingService` |
| `meeting_integrations` | 4 | Microsoft connection lifecycle | `MeetingIntegrationService` |
| `ai` | 3 | chat, tools, action confirmation | AI runtimes |
| `hermes_tools` | 1 | private tool execution | Hermes broker |
| `search` | 1 | global search | `SearchService` |

## 16. Database catalogue

Every tenant-owned child table carries `tenant_id`; the organization is the
tenant aggregate root and does not self-reference. The single platform-global
exception in the application schema is
`platform_billing_price_config`, which uses the reserved platform pseudo-tenant
as global operator configuration. All tenant-owned child tables have a direct
`ON DELETE CASCADE` organization FK, tenant-scoped indexes/policies, and are
included in dynamic platform deletion preview.

### 16.1 Tenant, people, dimensions, navigation, and evidence

| Table | Purpose |
|---|---|
| `organizations` | Aggregate root, name/slug, reporting defaults, tenant JSON settings |
| `users` | Canonical application user, tenant role/status/profile |
| `user_invites` | Hashed, expiring invitation and delivery lifecycle |
| `user_workstreams` | User-to-workstream authorization/assignment |
| `business_units` | Tenant strategic organization dimension |
| `workstreams` | Tenant transformation workstream dimension |
| `initiative_business_units` | Many-to-many initiative business-unit scope |
| `tenant_dashboard_config` | Enabled destinations, labels, roles, menu groups |
| `dashboard_layouts` | Personal and role-default widget layouts |
| `audit_log` | Tenant business mutation evidence; retained until explicit tenant deletion |
| `portfolio_rag_documents` | Tenant-scoped retrieval/search context documents |

### 16.2 Portfolio, delivery, governance, and cadence

| Table | Purpose |
|---|---|
| `initiatives` | Portfolio master record, classification, lifecycle, dates, RAG and pressure |
| `initiative_team` | Initiative role membership |
| `initiative_dependencies` | Initiative-level dependency control |
| `initiative_intake_workflow_runs` | AI-assisted intake draft/review state |
| `initiative_value_realization_notes` | Narrative/value realization evidence |
| `milestones` | Initiative schedule items and pressure components |
| `milestone_checklist` | Completion evidence supporting milestone pressure |
| `milestone_dependencies` | Typed schedule links and lag |
| `risks` | Initiative risk, rating, mitigation, escalation |
| `kpis` | KPI definitions |
| `kpi_entries` | Period base/high/actual observations |
| `status_updates` | Draft/submitted initiative heartbeat |
| `nudge_log` | Status reminder delivery evidence |
| `action_items` | Accountable actions from meetings or initiatives |
| `stage_gate_definitions` | Tenant lifecycle gate definitions and approver policy |
| `gate_criteria` | Tenant gate evidence requirements |
| `stage_gates` | Initiative gate instances/compatibility projection |
| `gate_submissions` | Versioned submission, criteria snapshot, decision, plan trigger |

### 16.3 Financial configuration, planning, and realization

| Table | Purpose |
|---|---|
| `financial_metric_definitions` | Tenant metric semantics, formula, aggregation, role, provenance |
| `financial_metric_formula_dependencies` | Normalized formula input graph |
| `financial_metric_catalog_installations` | Once-only starter catalogue version evidence |
| `financial_scenarios` | Plan/actual scenario definitions |
| `financial_cost_categories` | Cost taxonomy, behavior, attributes |
| `financial_attribute_definitions` | Typed custom fields for benefit/cost records |
| `financial_bridge_rows` | Configured value-bridge presentation rows |
| `financial_bridge_metric_memberships` | Bridge-to-metric membership |
| `financial_config_groups` | Legacy/configuration group compatibility |
| `financial_config_items` | Legacy/configuration item-to-metric compatibility |
| `financial_tenant_annual_baselines` | Tenant/company metric baselines by year |
| `financial_initiative_annual_baselines` | Initiative metric baselines and locks |
| `initiative_financial_scope` | Allowed metric/category scope per initiative |
| `initiative_financial_selections` | Selected configurable financial items |
| `financial_metric_values` | Initiative metric/scenario/month values |
| `financial_benefit_lines` | Named benefit, validation, evidence, handoff and risk adjustment |
| `financial_benefit_line_validation_events` | Append-only benefit review history |
| `financial_cost_lines` | Planned/actual initiative costs, category, phasing, inflation |
| `financial_cell_assumptions` | Cell-level planning commentary |
| `financial_forecasts` | Post-lock forward outlook |
| `bankable_plans` | Immutable versioned approved financial snapshot |
| `benefit_realization_ledger` | Period plan-versus-actual benefit realization |
| `workstream_target_locks` | Versioned locked workstream value commitment |

### 16.4 Shared costs

| Table | Purpose |
|---|---|
| `shared_cost_pools` | Central cost definition and reporting treatment |
| `shared_cost_pool_periods` | Periodized pool amounts by scenario |
| `shared_cost_allocation_rules` | Versioned driver/filter/missing-basis policy |
| `shared_cost_allocation_targets` | Dimension targeting rules |
| `shared_cost_allocation_weights` | Manual/percentage/initiative weights |
| `shared_cost_allocation_runs` | Preview/approved/locked/void allocation state |
| `shared_cost_allocations` | Reconciled initiative allocation ledger |
| `shared_cost_allocation_exceptions` | Data-quality and basis exceptions |
| `shared_cost_allocation_audit_events` | Rule/run approval and change evidence |
| `shared_cost_reporting_settings` | Tenant inclusion and posting policy |

### 16.5 Meetings and integrations

| Table | Purpose |
|---|---|
| `meetings` | Recurring/one-off meeting series |
| `meeting_attendees` | Series attendee template |
| `meeting_initiatives` | Series initiative scope |
| `meeting_workstreams` | Series workstream scope |
| `agenda_items` | Series agenda template |
| `meeting_sessions` | Actual occurrence, notes, transcript and minutes state |
| `meeting_session_agenda_items` | Session agenda snapshot |
| `meeting_session_attendees` | Session attendee snapshot |
| `meeting_artifacts` | Decision/action/risk/update evidence and record links |
| `meeting_notes_workflow_runs` | Transcript-to-artifact review workflow |
| `meeting_external_events` | Provider event/online meeting mapping and sync state |
| `microsoft_graph_tenant_configs` | Tenant-owned Entra Directory ID and configuration actor/timestamps; no client credential or token |
| `integration_connections` | Encrypted tenant connector credentials and environment fingerprint |
| `integration_oauth_states` | Expiring PKCE/state/browser-bound OAuth transaction |

### 16.6 Billing, platform, and AI evidence

| Table | Purpose |
|---|---|
| `subscription_plans` | Tenant plan snapshot/catalogue row |
| `tenant_subscriptions` | Tenant provider subscription and checkout status |
| `signup_intents` | Pre-provisioning organization/admin/checkout workflow |
| `platform_billing_price_config` | Reserved platform-level Stripe Price IDs; not normal tenant data |
| `ai_copilot_actions` | Canonical tenant/user-bound, hashed, expiring AI write draft ledger; migration exists but table is absent from the reviewed deployed schemas |
| `agent_audit_log` | Agent run, confidence, latency, review evidence |
| `agent_corrections` | Human correction and evaluation record |
| `agent_metrics` | Daily aggregate reliability/SLO evidence |

## 17. Critical business state machines

| Domain | State progression | Guardrail |
|---|---|---|
| Signup | pending → checkout created → paid/completed → provisioned | Stripe signature and idempotent intent/session IDs |
| Invitation | pending → delivered → accepted, or revoked/expired | hashed token, expiry, tenant and email binding |
| Initiative | active → archived → restored; restricted hard delete | dependency and role checks |
| Gate | draft/configured → submitted → approved/rejected | criteria snapshot, approver role, audit |
| Benefit | draft → submitted → validated/rejected → owner handoff | Finance authority, evidence, event history |
| Plan | editable → gate-approved bankable snapshot → rebaseline version | prior snapshot immutable |
| Target | preview → locked version | cutoff/basis/included initiative snapshot |
| Shared cost | draft pool/rule → preview → approved → locked/void | reconciliation, versioning, audit, no locked rewrite |
| Meeting | series → session started → session ended/minutes generated/sent | session snapshots, ownership, integration degradation |
| AI write | prompt → proposed draft → explicit confirmation → mutation | tenant/user binding, payload hash, expiry, permission recheck |
| Tenant delete | preview → exact slug → atomic database delete → Auth cleanup | platform role, row lock, service-role-only RPC |

## 18. Cross-cutting implementation rules

### Money and time

- PostgreSQL money uses `NUMERIC(15,4)`.
- Python calculations use `Decimal`, never binary float.
- Financial JSON values are strings.
- Fiscal reporting follows tenant fiscal-start configuration; storage timestamps
  are UTC and meeting timezones are explicit IANA values.

### Error and empty states

Dashboards distinguish a valid zero/empty portfolio from a failed request.
External AI, email, Microsoft, and Hermes failures degrade their optional
feature without blocking core portfolio work. API middleware applies request
size, error telemetry, and response security headers.

### Audit and observability

Business services write `audit_log` where a mutation needs accountable before/
after evidence. AI has dedicated audit/correction/metric tables. FastAPI records
request latency/status, emits P1/P2 notifications, and exposes health/metrics.
Langfuse traces AI calls; Sentry/Logfire integrations are environment controlled.

### Database functions and RLS

Security-sensitive functions have explicit grants. Tenant-facing functions use
the authenticated role where appropriate; platform deletion functions are
service-role only. Migrations must add tenant indexes, RLS policies, and direct
organization ownership. `supabase/migrations/` is the only canonical migration
tree.

## 19. Deployment and environment separation

| Environment | Public URL | Compose project | Application schema |
|---|---|---|---|
| Development | `https://transmuter-dev.ishirock.tech` | `transmuter-dev-hostinger` | `transmuter_dev` |
| Production | `https://transmuter.ishirock.tech` | `transmuter-hostinger` | `transmuter` |

The web container serves Angular through nginx and proxies `/api` to FastAPI.
API and optional Hermes join the private application network; API also joins the
self-hosted Supabase network. Database-changing releases apply reviewed SQL to
development first, sometimes with the app offline. Production promotion is a
separate explicit operation and may not be inferred from a dev deployment.

Dev and production currently share the Supabase Auth directory. Namespaced
`app_metadata` authorization and canonical `users` parity isolate application
access, but service-role identity administration remains a shared external
trust boundary.

## 20. Testing and change-impact checklist

Completion requires more than unit tests:

1. Trace the changed UI route to its real API and database records.
2. Verify the least-privileged allowed and denied roles.
3. Use deterministic seeded users, initiatives, meetings, agendas, attendees,
   sessions, actions, financial entries, benefits, and costs when touched.
4. Run real API acceptance against a running API.
5. Run browser acceptance against the real Angular app and API.
6. Verify tenant isolation and RLS for new/changed tables or functions.
7. Reconcile dashboard/report/export values with source entries.
8. Verify optional provider failure does not block core workflows.
9. Apply schema changes to development and verify runtime provenance.
10. Update this guide, the system architecture, relevant domain architecture,
    and the release manifest when a trace changes.

For a feature change, review these downstream consumers:

| Change | Mandatory impact review |
|---|---|
| Metric semantics/formula | financial grid, portfolio totals, bridge, dashboard, board pack, workbook, shared-cost drivers, deletion impact |
| Initiative visibility | pipeline, matrix, dashboard, reports, search, roadmap, AI read packs |
| Fiscal calendar/currency | every financial period, formatter, export, baseline, forecast, shared cost |
| Stage/gate | initiative create/edit, governance, bankable plan trigger, dashboard stage aggregation |
| Meeting artifact | session UI, action/risk/update records, minutes, audit, Microsoft sync |
| Role/permission | Angular affordance, guard, API dependency, service scope, RLS, seeded role matrix |
| New tenant table | `tenant_id`, organization cascade, RLS, indexes, deletion preview, seed/reset and acceptance |

## 21. Known boundaries

- Transmuter is the transformation-value and governance system of record; it is
  not a full ERP, CMDB, timesheet, workforce scheduling, or delivery-ticketing
  suite.
- Scenario planning and capacity optimization remain future capabilities until
  authoritative constraint/resource models exist.
- Microsoft and Stripe retain their own provider-side records under their
  policies; local connector/subscription deletion is not a provider erasure API.
- Cross-system Auth cleanup cannot be transactionally atomic with PostgreSQL and
  is therefore explicitly reported.
- `ai_copilot_actions` is declared canonically and the functional-remediation
  branch implements atomic confirm, cancel, failure, and exactly-once behavior.
  Development acceptance still requires the canonical migration and real
  tenant/RLS verification before the branch is promoted.
- Historical implementation plans remain useful evidence but do not override
  current routes, code, this guide, `ARCHITECTURE.md`, or `CODEX_CONTEXT.md`.

## 22. Documentation ownership and drift control

This guide is the platform-admin traceability view. The complementary sources
are:

- **Transmuter Administration Guide** for operating procedures.
- **Transmuter User Operations Guide** for daily work.
- **Transmuter Dashboard and Reporting Guide** for interpretation and layout.
- `docs/team/ARCHITECTURE.md` for accepted system decisions.
- domain architecture/implementation guides for finance, dashboards, shared
  costs, SaaS onboarding, and Hermes.

Review this document whenever routes, router composition, service/repository
boundaries, database tables, roles, integrations, deployment topology, or guide
publication changes. A review must use source inventory and real rendered-guide
tests; changing the reviewed date without checking the implementation is not a
valid update.

## 23. August 2026 functional trace additions

| Business feature | User interface | Backend/API | Database and rule |
|---|---|---|---|
| Confirm or reject Copilot proposal | Global assistant and PMO AI Insights proposed-action cards | `POST /ai/actions/{id}/confirm`; `POST /ai/actions/{id}/cancel`; `AIService.confirm_action`, `cancel_action`, `_transition_draft` | `ai_copilot_actions`; service-role writes; tenant/user RLS reads; atomic `status = draft` compare-and-set prevents duplicate execution. |
| Claim-grounded minutes | Meeting draft-minutes review | `meeting_minutes_agent._filter_ungrounded_model_items` before captured-record enrichment | Notes/transcript are segmented; unsafe instruction-like segments are ignored; critical facts, negation, and commitments must agree within one cited segment. |
| Semantic financial projection | Operational/Financial Dashboards, Control Tower, initiative context, AI context, portfolio financial grid | domain `financial_semantics.project_financial_entries`; reporting services return decimal-string variances and status | `financial_metric_definitions.semantic_role`, `financial_metric_values`, `financial_scenarios`; duplicate active roles fail; missing required roles are returned as configuration warnings; no active query targets removed `financial_entries`. |
| Pipeline scale/archive controls | `/initiatives/pipeline` | `GET /initiatives` filters/sort/page; archive/restore endpoints | Tenant query uses primary sort plus ascending `id`; archive is reversible, audited, capability checked, and excluded by default. |
| Accessible dashboard layout | Operational and Financial dashboard Customize layout | dashboard layout facade/service and existing layout APIs | Persisted tenant/user breakpoint layouts; keyboard/touch controls mirror drag, and live-region messages announce order/size. |
| Resilient Roadmap Explorer | `/progress/roadmap` Gantt, mobile list, accessible register, milestone dialog | `GET /portfolio/roadmap` and client-side safe visualization | Valid schedule ranges plot as bars, one-date milestones as points; missing dates, invalid ranges, unresolved links, and cycles produce explicit states without hiding valid milestones. |
