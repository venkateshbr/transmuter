# Transmuter — Enterprise Transformation Platform Gap Analysis

**Date:** 2026-08-24
**Scope:** Feature-level comparison of Transmuter against leading enterprise transformation / value-realization platforms (Shibumi, McKinsey Wave, EY Velocity, Planview AdaptiveWork/Portfolios, UMT360, Sievo, WorkBoard) and general PE/consulting-grade transformation-office expectations.
**Companion doc:** `productupgrade.md` (2026-06-11) — note that most of that document's "missing" list has since been **built**: `financial_metric_definitions`, `financial_scenarios`, `financial_bridge_rows`, fiscal-year/currency settings, and the tenant-owned metric catalog all exist in code today (verified below). This document supersedes its gap view and widens the lens from the financial engine to the full platform.

---

## 1. Methodology & Sources

Current-state claims were verified directly in this repository (migrations under `supabase/migrations/`, backend under `apps/api/app/`, frontend under `apps/web/src/app/`, and `docs/team/CODEX_CONTEXT.md` / `docs/team/TRANSMUTER_HERMES_AI_AGENT_ARCHITECTURE.md`). Market comparison draws on internal knowledge of the category plus limited live web research performed 2026-08-24 (confirming, e.g., Shibumi's continued inclusion in the [2026 Gartner Magic Quadrant for SPM](https://shibumi.com/blog/shibumi-included-in-the-2026-gartner-magic-quadrant-for-strategic-portfolio-management-for-the-sixth-consecutive-year/) and the emphasis in [Gartner's 2026 SPM critical capabilities coverage](https://www.gartner.com/en/documents/5468995) on adaptive funding, scenario planning, resource capacity, and OKR/Jira integration as evaluation axes). Detailed vendor feature claims that could not be re-verified live are asserted from market knowledge and flagged in §5. Web sources consulted: [Shibumi MQ announcement](https://shibumi.com/blog/shibumi-included-in-the-2026-gartner-magic-quadrant-for-strategic-portfolio-management-for-the-sixth-consecutive-year/), [Gartner Critical Capabilities for SPM](https://www.gartner.com/en/documents/5468995), [Planview SPM materials](https://info.planview.com/gartner-spm-cc-_report_sp_en_reg.html), [Planisware on OKR/scenario integration](https://planisware.com/resources/strategic-planning-alignment/okr-platform-selection-strategy-execution).

**Priority key:** P1 = must-have to credibly sell/deploy at large-enterprise or PE-portfolio scale. P2 = competitive differentiator or frequent RFP line item. P3 = nice-to-have / deal-specific.

---

## 2. Current Capability Inventory (verified in code)

| Capability | Status | Evidence |
|---|---|---|
| Multi-tenant isolation (RLS on every table, schema-scoped auth claims) | ✅ Strong | `supabase/migrations/20260523000001_supabase_user_metadata_rls_claims.sql`, `20260711000001_harden_rls_identity_claims.sql`, `docs/team/CODEX_CONTEXT.md` |
| RBAC — 9 tenant roles + platform admin, capability helpers, API-enforced | ✅ Strong | `docs/team/CODEX_CONTEXT.md` (roles), `apps/api/app/core/rbac` usage per `apps/api/CLAUDE.md` |
| Portfolio/initiative management (pipeline, matrix, create flow, tags, business units, workstreams) | ✅ | `apps/web/src/app/app.routes.ts`, `supabase/migrations/20260430000001_core_schema.sql` (initiatives, workstreams, business_units) |
| Configurable financial engine v2 — tenant metric definitions, scenarios, benefit lines, metric values, bridge rows | ✅ Built (post-dates `productupgrade.md`) | `supabase/migrations/20260611000002_clean_configurable_financial_engine.sql`; models in `apps/api/app/domain/financials.py` (`FinancialMetricDefinition`, `FinancialScenarioDefinition`, `FinancialBridgeRow`, `FinancialBenefitLine`) |
| Fiscal year start month + reporting currency (per tenant) | ✅ Built | `FinancialReportingSettings` in `apps/api/app/domain/financials.py` (lines ~100–110) |
| Tenant-owned starter metric catalog, dependency-aware metric deletion | ✅ | `20260808000004_tenant_owned_financial_metric_catalog.sql`, `20260808000003_financial_metric_deletion.sql`, `apps/api/app/services/financial_metric_catalog.py` |
| Annual baselines (tenant + initiative) | ✅ | `20260615000001_annual_financial_baselines.sql` |
| Bankable plans — immutable versioned snapshots, lock-on-gate-approval, governed rebaseline | ✅ Ahead of most rivals | `20260608000001_bankable_plans.sql`, `20260622000001_governed_bankable_rebaseline.sql` |
| Benefit realization ledger + benefit validation register (finance sign-off) | ✅ | `20260608000002_benefit_realization_ledger.sql`, `20260617000003_benefit_validation_register.sql` |
| Waterline & workstream target locks, run-rate semantics | ✅ Distinctive | `20260608000003_workstream_targets_and_forecasts.sql`, `/financials/waterline` route |
| Shared-cost configurable allocation engine (pools, periods, weights, exceptions, audit events, locked runs) | ✅ Distinctive | `20260620000001_shared_cost_configurable_allocation_engine.sql` |
| Investments & payback, executive control tower, value bridge/waterfall | ✅ | `apps/api/app/services/executive_control.py`, `investments-payback.component.ts`, control-tower route |
| Governance stage gates — tenant-defined gate definitions, criteria, submissions, approvals | ✅ | `stage_gate_definitions` in `20260611000002_…`, `stage_gates`/`gate_criteria`/`gate_submissions` in core schema |
| Meetings — native sessions, agendas, series, action items; Microsoft 365 Graph connector with tenant-native consent, encrypted tokens; AI meeting minutes grounded to transcript segments | ✅ | `20260810000001_tenant_native_microsoft_graph.sql`, `apps/api/app/services/meeting_integrations.py`, `meeting_artifacts.py` router, `docs/team/CODEX_CONTEXT.md` |
| Milestones (+ checklist, dependencies), risks, KPIs (+ entries, pulse), status updates + email nudges | ✅ | `20260430000001_core_schema.sql`, `apps/api/app/services/nudge_delivery.py` (Resend) |
| Roadmap Explorer Gantt with initiative dependencies | ✅ | `20260808000001_roadmap_gantt.sql`, `roadmap-gantt.component.ts` |
| Dashboards — 10 registered dashboards, per-tenant enablement, role defaults, personal drag/reorder layouts | ✅ | `apps/api/app/services/dashboard_config.py` (10 `DashboardDefinition`s), `20260808000001_dashboard_operations_and_layouts.sql` |
| AI copilot — Transmuter AI + optional Hermes agent runtime; read-only tool allowlist, PII masking, HITL confirmation for writes, Langfuse tracing, tenant-scoped action cancellation | ✅ Governance ahead of market | `docs/team/TRANSMUTER_HERMES_AI_AGENT_ARCHITECTURE.md`, `20260531000001_ai_copilot_actions.sql`, `apps/api/app/services/transmuter_ai_runtime.py` |
| Billing — Stripe checkout, webhooks, tier catalog, platform admin console, atomic tenant deletion | ✅ | `apps/api/app/routers/billing.py`, `20260630000001_platform_stripe_price_config.sql`, `20260809000001_atomic_tenant_deletion.sql` |
| Exports — XLSX board pack, initiative/portfolio workbook import/export with dry-run | ✅ | `apps/api/app/services/financial_workbook.py`, `initiative_workbook.py`, `portfolio_workbook.py` |
| Global search | ✅ | `apps/api/app/routers/search.py` |
| Audit logs (general, AI-agent, shared-cost allocation) | ✅ (in-app) | `audit_log`, `agent_audit_log` in core schema; `shared_cost_allocation_audit_events` |
| Accessibility — axe/Playwright WCAG gates on key screens | ✅ | residual hardening PR #535 per `docs/team/CODEX_CONTEXT.md` |
| Money correctness (`NUMERIC(15,4)` / `Decimal` / string JSON) | ✅ | enforced repo-wide per `apps/api/CLAUDE.md` |

**Confirmed absent (verified by search, not assumption):** SAML/OIDC SSO and SCIM (only Supabase email/password + invites; the sole OAuth is Microsoft Graph for meetings), Jira/Azure DevOps/Slack integrations, outbound webhooks or public API keys (the only webhook is inbound Stripe), PowerPoint export (no `pptx` anywhere), resource/FTE capacity model (`apps/api/app/domain/people.py` covers users/invites/workstream assignment only), OKR objects, comments/@mentions (`20260502000001_collaboration.sql` creates only `initiative_team`), document storage, i18n framework, program layer above initiatives, monthly period close.

---

## 3. Gap Analysis by Domain

### 3.1 Idea/demand intake & pipeline scoring — **P2**
- **Market:** Shibumi and Wave-class tools offer idea capture portals (often open to non-licensed submitters), configurable scoring models (impact × effort × confidence), stage-based idea funnels feeding the initiative pipeline, and duplicate detection.
- **Transmuter:** A solid initiative create flow with financial scoping (step 3 metric/cost selection), pipeline and matrix views, stages, and tags. No separate "idea" object, no scoring model, no lightweight intake for non-privileged users (creation requires `initiatives.manage_all`).
- **Gap:** Ideation funnel ahead of the pipeline: idea object with configurable scoring rubric, triage workflow, convert-to-initiative, and value-funnel reporting (identified → validated → in-execution → realized). The benefit validation register gives a head start on the "validated" stage.
- **Priority: P2** — frequently demoed, rarely a hard blocker for a transformation office that already has a hopper.

### 3.2 Program/portfolio hierarchies — **P1**
- **Market:** Programs > initiatives > workstreams/epics with multi-level financial and status rollups is table stakes in Shibumi (arbitrary configurable hierarchies), Planview, and UMT360. PE buyers additionally want portfolio-of-portfolios (fund > portco > program).
- **Transmuter:** Two grouping dimensions — `business_units` and `workstreams` (decoupled per `20260613000001`) — with initiatives as the single work object; rollups computed at portfolio and workstream level. No program object, no nesting, no cross-tenant/fund rollup (correctly excluded by tenancy design).
- **Gap:** A program layer (or generic parent-child initiative hierarchy) with recursive financial/status rollups and drill-down. Within a single tenant a portco-level rollup exists; a fund-level view across tenants is a deliberate architectural non-goal today and should be scoped separately if ever pursued.
- **Priority: P1** — large transformations are organized as programs; its absence surfaces in the first enterprise demo.

### 3.3 Resource & capacity management — **P1**
- **Market:** FTE allocation per initiative, role-based demand vs. capacity, capacity heatmaps, and what-if resourcing are core Planview/AdaptiveWork strengths and a standard Gartner SPM critical capability. Transformation offices use them to prove delivery feasibility.
- **Transmuter:** Absent. People exist only as users with roles and workstream assignments; initiative teams exist (`initiative_team`) without allocation percentages, effort, or availability.
- **Gap:** Allocation model (person × initiative × period × %FTE), capacity vs. demand rollup, over-allocation flags, and a heatmap view. Even a simple version (named + unnamed "role" demand, monthly grain) covers most transformation-office needs — full skills-based scheduling is not required.
- **Priority: P1** — a top-3 RFP item for enterprise PMO buyers; currently a hard "no" answer.

### 3.4 OKR / strategy cascade & alignment — **P2**
- **Market:** WorkBoard, Shibumi, and Jira Align cascade strategy → objectives → key results → initiatives, with contribution rollups and check-in cadences; Gartner treats strategy-to-execution alignment as the SPM core.
- **Transmuter:** KPIs with entries and a pulse summary (`apps/api/app/domain/kpis.py`), attachable to initiatives, plus strategic parameters in Admin. No objective hierarchy, no cascade, no KR-to-initiative contribution model, no check-in workflow.
- **Gap:** An objectives layer linking tenant strategy pillars → OKRs → initiatives/KPIs with alignment views ("orphan initiatives", "unsupported objectives"). Transmuter's value-first framing (benefit lines, bankable plans) is arguably a stronger spine than OKRs for PE work; position OKRs as an overlay, not a replacement.
- **Priority: P2** — differentiating in corporate-transformation deals; less demanded in PE value-creation deals.

### 3.5 Scenario planning & what-if modeling (portfolio level) — **P1**
- **Market:** Portfolio-level reprioritization sandboxes — pull initiatives in/out, shift timing, compare funding envelopes, and see value/cost/capacity impact side-by-side before committing — are a headline capability for Shibumi, Planview, and UMT360, and a 2026 Gartner evaluation axis.
- **Transmuter:** Strong *initiative-level* scenarios (tenant-definable `financial_scenarios`, base/high/actual seeds) and strong *commitment* machinery (bankable locks, governed rebaseline, waterline). No portfolio sandbox: no way to model "defer these 5, accelerate these 3, cut budget 20%" and diff outcomes against the plan of record.
- **Gap:** Portfolio scenario workspace: named draft scenarios over initiative inclusion/timing/funding, computed value-bridge and payback deltas vs. plan of record, promote-to-plan workflow that respects bankable-lock governance. The existing scenario + bridge engine is the right substrate — this is a composition layer, not a rebuild.
- **Priority: P1** — the question every SteerCo asks ("what if we cut X?"); rivals demo it hard.

### 3.6 Benefits dependency mapping / P&L account mapping / multi-currency consolidation — **P1 (P&L + FX), P2 (dependency maps)**
- **Market:** Wave/Sievo-grade platforms map each benefit line to a G/L or P&L account (so finance can reconcile realized benefits to actuals), model benefit dependencies (initiative A enables B's benefit), and consolidate portfolios across currencies with governed FX rate sets.
- **Transmuter:** Benefit lines with validation/finance-handoff workflow (`financial_benefit_lines`, validation register) — genuinely strong; initiative dependencies exist for scheduling (roadmap Gantt). No benefit-to-P&L/G-L account mapping, no benefit-level dependency semantics (double-count guard), and currency is single per tenant (`reporting_currency`) with no per-initiative currency or FX conversion at consolidation.
- **Gap:** (a) Optional P&L/account dimension on metric definitions or benefit lines + a reconciliation view; (b) per-initiative currency + tenant FX rate sets converting at rollup (the roadmap item G11 in `productupgrade.md`, still open); (c) benefit dependency links with overlap/double-count warnings.
- **Priority: P1** for FX consolidation and P&L mapping in any multinational deployment; **P2** for dependency maps.

### 3.7 Integrations & ecosystem — **P1**
- **Market:** Jira/Azure DevOps sync (milestone/epic status), ERP feeds (SAP actuals into benefit tracking), data-warehouse export (Snowflake/BigQuery), a documented public REST API with API keys, outbound webhooks, and iPaaS connectors (Workato/Zapier/Power Automate) are standard enterprise checklists.
- **Transmuter:** One excellent, deep connector — Microsoft 365 Graph for meetings (tenant-native consent, encrypted tokens, 7 governed scopes) — plus Stripe (billing) and Resend (email). The API is real and consistent but has no external-consumer story: no API keys/PATs, no rate-limited public surface, no outbound webhooks, no Jira/ADO/ERP connectors, no warehouse export.
- **Gap:** In order of leverage: (1) public API with tenant-scoped API keys + OpenAPI docs; (2) outbound webhooks (initiative/gate/benefit events); (3) Jira/ADO one-way status sync into milestones; (4) scheduled warehouse/CSV export of the financial star (initiatives × metrics × periods); (5) ERP actuals import (start with governed CSV/XLSX template — the workbook import infra in `apps/api/app/services/portfolio_workbook.py` is reusable).
- **Priority: P1** — "does it integrate with Jira/SAP?" is asked in every enterprise evaluation; the Microsoft connector proves the team can build this well.

### 3.8 Identity & enterprise readiness — **P1**
- **Market:** SAML 2.0 + OIDC SSO, SCIM 2.0 provisioning, session policies, IP allowlisting, tamper-evident audit export (SIEM/CSV), data-residency options, and SOC 2 Type II / ISO 27001 attestation are procurement gate items, not features.
- **Transmuter:** Supabase Auth email/password with an app-owned invite/forced-password lifecycle (`202606010003_user_password_lifecycle.sql`), immutable schema-scoped authorization claims, strong RLS, in-app `audit_log`, single-region self-hosted deployment (Hostinger VPS + Supabase). Security review discipline exists (Prahari reviews, `docs/team/SECURITY_AUDIT.md`). No SAML/OIDC, no SCIM, no audit export, no formal compliance attestation, dev and prod share one Supabase Auth directory (flagged in `docs/team/CODEX_CONTEXT.md`).
- **Gap:** (1) OIDC/SAML SSO (Supabase Auth supports SAML SSO — moderate lift); (2) SCIM or at minimum directory-driven deprovisioning; (3) audit-log export API + retention policy; (4) separate Auth projects per environment; (5) SOC 2 readiness program (org effort, but the RLS/audit/HITL posture is a good starting point); (6) documented data-residency/deployment options (the self-host story can be a positive here).
- **Priority: P1** — without SSO + attestation the platform cannot pass most enterprise security reviews regardless of features.

### 3.9 Reporting / BI — **P1 (board pack + scheduling), P2 (embedded BI/report builder)**
- **Market:** One-click PowerPoint board packs (Wave's signature), scheduled email report distribution, embedded BI (Power BI/Tableau connectors or built-in), and custom report builders.
- **Transmuter:** Strong live dashboards (10, role-default + personal layouts), control tower, XLSX board-pack export/import with dry-run validation. No PPTX generation, no scheduled/emailed reports, no BI connector, no ad-hoc report builder.
- **Gap:** (1) PPTX board pack (python-pptx over the same data the XLSX pack uses; templated per tenant branding); (2) scheduled report delivery (Procrastinate worker exists — note the IPv6 pooler blocker in `docs/team/CODEX_CONTEXT.md` must be resolved first); (3) read-only BI export/connector (overlaps warehouse export in §3.7); (4) report builder is P3 — dashboards + exports cover most needs.
- **Priority: P1** for PPTX + scheduling — consultants live in PowerPoint; this is the most-used output of Wave-class tools.

### 3.10 Collaboration — **P2**
- **Market:** Contextual comments with @mentions on any object, notification center + email/Teams/Slack delivery, document attachments per initiative/gate, and external guest/reviewer access.
- **Transmuter:** Cell-level financial assumptions/comments (`20260503000001_financial_cell_assumptions.sql`), status updates with email nudges, meeting agendas/actions, lessons learned (`20260502000004`). No general comment threads, no @mentions, no in-app notification center, no Teams/Slack delivery, no document management (no file attachments on initiatives or gate submissions), no guest access.
- **Gap:** (1) Comments + @mentions on initiatives/milestones/gates/benefit lines with an in-app notification inbox; (2) email + Teams notification delivery (Graph connector foundation already exists); (3) evidence file attachments on gate submissions and benefit validations (Supabase Storage); (4) guest access is P3.
- **Priority: P2** — attachments-on-gates is the sharpest sub-gap: governance without evidence documents feels incomplete to auditors.

### 3.11 Workflow automation — **P2**
- **Market:** Configurable approval chains (multi-step, role- or person-routed), SLA timers with reminders and escalation, field-change triggers ("when status = red for 2 weeks, notify sponsor"), and no-code automation rules.
- **Transmuter:** Excellent fixed-purpose workflows: tenant-configurable stage gates with criteria and approvals, benefit validation with finance handoff, bankable lock/rebaseline governance, status-update nudges (`nudge_log`, `nudge_delivery.py`). No generic rule engine, no SLA/escalation timers, no configurable multi-step approval outside gates/validation.
- **Gap:** (1) SLA reminders + escalation on action items, gate submissions, and overdue actuals (highest value, smallest scope — extends the existing nudge service); (2) a modest trigger-action rule engine later. A full BPM engine is not needed for this category.
- **Priority: P2** — the governed workflows that exist are better than most rivals'; the gap is breadth, not depth.

### 3.12 AI — **P2 (extend), parity-or-better today on governance**
- **Market (2026):** Agentic copilots that draft status updates from underlying signals, predict initiative risk/slippage, forecast benefits (confidence-adjusted), summarize portfolios in natural language, and meeting intelligence. Governance of AI actions is often weak.
- **Transmuter:** Transmuter AI + Hermes agent runtime with an unusually strong safety architecture — read-only tool allowlist, encrypted context refs, PII masking, canonical role recheck per tool call, HITL confirmation with exactly-once semantics (`ai_copilot_actions`), Langfuse tracing, graceful fallback. AI meeting minutes grounded to transcript segments. This governance posture **beats** typical market offerings and is a sellable differentiator for regulated buyers.
- **Gap:** Breadth of AI value on top of the safe rails: (1) AI-drafted status updates and SteerCo narratives from real telemetry (HITL-confirmed — the rails exist); (2) risk/slippage prediction (start heuristic: milestone slip + red KPIs + stale updates → watchlist); (3) benefit forecast suggestions vs. ledger trajectory; (4) portfolio Q&A is partially there via Hermes read packs — extend the read-pack catalog.
- **Priority: P2** — differentiator, not gate; lead with "governed AI" in positioning.

### 3.13 Mobile / responsive readiness — **P3**
- **Market:** Responsive web for executives (status consumption, approvals on the go); native apps are rare and rarely decisive in this category.
- **Transmuter:** Desktop-dense executive layouts by design (`docs/team/CODEX_CONTEXT.md` design direction); known small-viewport defect (#125 platform modal overflow); no mobile-specific testing gate; Handsontable grids are inherently desktop.
- **Gap:** A responsive pass on the consumption + approval surfaces only (dashboards, status updates, gate approvals, action items) plus a viewport test gate. Data-entry grids can remain desktop-only, as they are for most competitors.
- **Priority: P3** (P2 if targeting executive sponsors as daily users).

### 3.14 Localization / i18n & portfolio-level multi-currency/multi-calendar — **P2 (FX), P3 (i18n)**
- **Market:** UI localization (at minimum FR/DE/ES/PT/JP for global rollouts), per-entity currency with consolidation FX, and mixed fiscal calendars across business units.
- **Transmuter:** English-only UI, no i18n framework in the Angular app (verified — no translation pipeline). Per-tenant fiscal year start month and reporting currency exist (`FinancialReportingSettings`); everything below tenant level is single-currency, single-calendar.
- **Gap:** (a) Initiative/BU-level currency + FX rate sets consolidating to the tenant reporting currency (same item as §3.6 — count it once in the roadmap); (b) mixed fiscal calendars per BU is genuinely rare — defer; (c) Angular i18n extraction is best done before the surface area grows further, but is not sales-blocking for English-speaking PE/consulting deployments.
- **Priority:** FX consolidation **P2→P1** for multinational tenants; i18n **P3**.

### 3.15 Data lifecycle: archiving, snapshots/time-travel, period close — **P2**
- **Market:** Monthly close/locking of actuals ("period 2026-07 is closed"), point-in-time portfolio snapshots ("show the portfolio as reported at last SteerCo"), initiative archiving, and retention policies.
- **Transmuter:** Bankable-plan snapshots are immutable and versioned (genuine strength — better than several rivals), workstream target locks freeze targets, shared-cost runs lock. But there is no monthly close on actuals (ledger/actual values remain editable), no whole-portfolio time-travel snapshots, and archive states exist only partially (pipeline archive states per PR #525).
- **Gap:** (1) Period close: per-tenant close of month N locking actual-scenario values and ledger entries, with governed reopen (mirrors the bankable-lock pattern — the governance machinery exists); (2) scheduled portfolio snapshots for as-reported comparisons; (3) initiative archive lifecycle + retention.
- **Priority: P2**, with period close the P1-adjacent piece for finance credibility.

---

## 4. Prioritized Roadmap Recommendation

Where Transmuter already leads (do not dilute): governed bankable locks + rebaseline, waterline/target locks, shared-cost allocation engine, benefit validation register, tenant-native Microsoft consent, HITL AI governance, RLS/tenancy rigor, money correctness. These are the spine of the sales story; the roadmap below closes the gates that stop enterprise deals.

**Wave 1 — Enterprise admission tickets (next 1–2 quarters)**
1. **SSO (OIDC + SAML via Supabase Auth) + env-separated Auth projects** — **M**. Blocks security review otherwise.
2. **Public API keys + OpenAPI docs + outbound webhooks** — **M**. Unlocks every integration conversation; API surface already exists.
3. **PPTX board-pack export + scheduled report delivery** — **M** (PPTX **S–M**, scheduling **S** once the Procrastinate worker's Postgres connectivity is fixed).
4. **Program layer / initiative hierarchy with recursive rollups** — **L**. Touches schema, financial rollups, dashboards; sequence early because everything reports through it.
5. **Audit export + retention + SOC 2 readiness kickoff** — **S** (export) + org program.

**Wave 2 — Competitive parity (following 2 quarters)**
6. **Portfolio scenario workspace (what-if reprioritization vs. plan of record)** — **L**. Builds on existing scenarios/bridge; highest demo impact of the wave.
7. **Resource & capacity module (allocations, demand vs. capacity, heatmap)** — **L**.
8. **Multi-currency consolidation (initiative/BU currency + FX rate sets)** — **M**.
9. **Jira/ADO status sync (one-way first) + warehouse/CSV scheduled export** — **M**.
10. **Period close on actuals + benefit-to-P&L account mapping** — **M**. Reuses lock governance; big finance-credibility win.

**Wave 3 — Differentiation & polish**
11. Comments/@mentions + notification center + gate-evidence attachments — **M**.
12. SLA reminders/escalations on actions, gates, overdue actuals — **S**.
13. AI extensions on existing rails: drafted status updates, risk watchlist, benefit-forecast suggestions — **M**.
14. Idea intake + scoring funnel — **M**. | OKR overlay — **M**. | Responsive consumption surfaces — **S–M**. | i18n extraction — **M**.

(T-shirts: S ≈ ≤2 weeks, M ≈ 2–6 weeks, L ≈ 6–12 weeks of focused single-team effort, given this codebase's demonstrated velocity and SDLC gates.)

---

## 5. Verified in Code vs. Asserted from Market Knowledge

**Verified in this repository (2026-08-24):** every row of §2, including the existence of the v2 financial engine tables/models, fiscal/currency settings, 10 dashboard definitions, 26 routers, 9-role RBAC, Microsoft Graph tenant-native connector, Stripe billing, XLSX workbooks, audit tables, nudge email service, WCAG gates — and every "confirmed absent" item (SSO/SCIM, public API/webhooks, PPTX, capacity model, OKRs, comments, document storage, i18n, program layer, period close), each checked by targeted search rather than assumed.

**Asserted from market knowledge (limited live re-verification):** specific feature attributions to Shibumi, McKinsey Wave, EY Velocity, Planview, UMT360, Sievo, and WorkBoard in §3. Live web checks on 2026-08-24 confirmed the category framing (Gartner 2026 SPM critical-capability axes: scenario planning, adaptive funding, resource capacity, OKR alignment, Jira integration; Shibumi's 2026 MQ inclusion), but per-vendor feature matrices were not exhaustively re-verified and vendors evolve quarterly. Before using competitive claims in client-facing or sales material, refresh against current vendor documentation and the 2026 Gartner MQ/Critical Capabilities reports.

Priorities and t-shirt sizes are the author's judgment, informed by the codebase's demonstrated patterns (e.g., lock governance reuse for period close) and typical enterprise procurement behavior; they are recommendations, not commitments.

⚠ DRAFT ONLY — Requires review and approval by a qualified Alvarez and Marsal professional before use.
