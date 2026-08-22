# Architecture Guide Audit

Last reviewed: 2026-08-09  
Issue: #513

## Purpose

This audit records which architecture documents were checked against the
current Angular routes, FastAPI router composition, service/repository modules,
canonical migrations, live development schema, environment configuration, and
deployed-state context. It prevents a historical implementation plan from being
mistaken for the current architecture.

The comprehensive implementation trace is the platform-admin-only
[Transmuter Platform Design and Traceability Guide](../user-guides/transmuter-platform-design-guide.md).

## Review outcome

| Document | Classification | Review result |
|---|---|---|
| `ARCHITECTURE.md` | Living, canonical | Updated self-hosted Supabase topology, schema-scoped immutable authorization, service-role exceptions, tenant deletion, and current AI runtime |
| `CODEX_CONTEXT.md` | Living, operational | Current environment/deployment state retained; guide catalogue updated to four published guides |
| `DASHBOARD_OPERATIONS_REORGANIZATION.md` | Implemented architecture | Updated status and the three shipped operating menu groups; added the design guide to the publication contract |
| `CLEAN_CONFIGURABLE_FINANCIAL_ENGINE.md` | Canonical domain contract | Formula catalogue, tenant-owned defaults, governed deletion, and dependency behavior remain current; review date added |
| `TRANSMUTER_HERMES_AI_AGENT_ARCHITECTURE.md` | Implemented optional architecture | Runtime facade, encrypted context, read-only broker, fallback, and HITL write boundary remain current; review date added |
| `SHARED_COSTS_CONFIGURABLE_REVAMP_PLAN.md` | Implemented historical plan | Delivered architecture and promotion evidence remain accurate; review date added |
| `SAAS_ONBOARDING_SUBSCRIPTION_PLAN.md` | Historical product plan | Marked implemented-with-differences and linked to the source-derived current trace; clarified initial role and Billing Portal cancellation |
| `ACME_PLATFORM_IMPROVEMENT_IMPLEMENTATION_PLAN.md` | Implemented historical plan | Status and dev-validation evidence remain explicit; current feature traces live in the consolidated guides |
| `AI_COPILOT_V3_WRITE_TOOLS_PLAN.md` | Proposed future increment | Still not the shipped tool contract; marked with current review and the deployed `ai_copilot_actions` schema prerequisite |
| `BANKABLE_PLAN_SPRINT_PLAN.md` | Historical delivery plan | Sprint routing is historical; shipped bankable-plan behavior is traced in the financial architecture and Platform Design Guide |
| `RUNBOOK_E2E_FINDINGS_IMPLEMENTATION_PLAN.md` | Historical findings plan | Retained as finding/implementation history; current behavior and acceptance source are the code, current guides, and release evidence |
| `HOSTINGER_VPS_DEPLOYMENT.md` | Operational runbook | Deployment paths and environment boundaries are governed by `CODEX_CONTEXT.md`; no contradictory application architecture found in this review |
| `SDLC_PROTOCOL.md` | Canonical engineering process | Process document, not application architecture; intentionally unchanged |
| `DESIGN_SYSTEM.md` | Canonical UI contract | Visual contract remains current; intentionally unchanged |

## Staleness rules

- **Living/canonical** documents describe the current system and must change in
  the same issue when their contract changes.
- **Implemented architecture** documents preserve rationale but must clearly
  state deployment status and point to the current trace.
- **Historical plans** may retain original proposals, but must carry a status
  banner whenever shipped behavior differs.
- Release manifests and evidence logs are append-only historical records. Their
  older statements are not rewritten simply because the current platform has
  advanced.

## Resolved development drift and remaining production delta

The canonical migration `20260531000001_ai_copilot_actions.sql` defines the
tenant-scoped durable ledger used by `AIService` for hashed, expiring,
confirmation-gated write drafts. Issue `#514` / PR `#525` applied and verified
that migration only in `transmuter_dev`. Development now enforces an atomic
`draft -> confirmed` claim before execution, terminal failure evidence,
cancel-without-execution, tenant/actor scoping, expiry, and service-role-only
ledger mutation. Real API acceptance proved cross-tenant denial and that a
cancelled proposal cannot later execute.

The intentionally older production schema remains unchanged and does not yet
contain the table. This is an explicit environment delta, not permission to
promote it: production migration and code deployment require a later founder
instruction and a separate readiness review.

## Audit method

The review used:

1. `apps/web/src/app/app.routes.ts` and feature components for user-visible
   surfaces and navigation.
2. `apps/api/app/main.py`, all router modules, services, repositories, domain
   models, and integrations for API and business behavior.
3. `supabase/migrations/` plus the development `transmuter_dev` schema for the
   current database contract.
4. Auth/RLS helpers and tests for schema-scoped identity and role enforcement.
5. Docker/Hostinger deployment definitions and `CODEX_CONTEXT.md` for runtime
   topology.
6. Graphify queries for cross-file relationships, followed by source inspection
   where the generated graph did not expose enough detail.

## Required follow-up when the platform changes

| Change | Documents to review |
|---|---|
| Route, menu, page, or dashboard | Platform Design Guide, relevant operating guide, dashboard architecture, design system |
| API, service, repository, or state transition | Platform Design Guide and the owning domain contract |
| Table, RLS policy, migration, or deletion boundary | Platform Design Guide, `ARCHITECTURE.md`, deployment runbook if rollout changes |
| Auth, connector, billing, or AI boundary | Platform Design Guide, `ARCHITECTURE.md`, specialist architecture, Prahari evidence |
| Environment/deployment topology | `CODEX_CONTEXT.md`, `ARCHITECTURE.md`, Hostinger runbook, release manifest |
| Published guide catalogue | Guide registry, API/UI tests, user-guide README, consolidation review, and deployed browser acceptance |
