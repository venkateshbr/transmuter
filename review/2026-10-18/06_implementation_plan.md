# Implementation Plan — Enterprise Cost Baseline, Cost Takeout Levers and AI Lever Drafting

Date: 2026-10-18 (consolidated 2026-11-21) · Repository `/Users/vramakrishnaiah/dev/transmuter` at `905c714`
Inputs: `01_current_functionality_review.md`, `04_template_review.md`, `05_gap_analysis_and_impact.md`, the verified findings in `02`/`03`, and three independent architecture proposals (minimal engine extension; ledger-first bounded context; AI-first opportunity pipeline) produced by the design panel. The panel's judging and synthesis stages did not run (spend limit), so this document is the synthesis: the ledger-first proposal is the spine, the strongest ideas of the other two are grafted in where noted, and every design point has been reconciled against the real workbook (the proposals were written before the file was readable).

> Internal engineering plan. Everything below follows the non-negotiable rules in `AGENTS.md`: tenant_id and RLS on every table, Decimal money, router → service → repository, no PII to external models, HITL for every agent write, Langfuse tracing, graceful degradation, standalone lazy Angular with design tokens, GitHub Issues as the tracker, Prahari review for auth, RLS, agent tools and uploads.

---

## 0. Summary and design decisions

**What we build.** A new bounded context, prefix `cost_*`, next to the financial engine:

1. **Enterprise cost ledger**: versioned, dimensioned baselines for any function; CSV/XLSX import through a configurable column-mapping layer; monthly or annual grain; multi-currency to the tenant reporting currency; fiscal normalisation; control-total reconciliation; contract attributes (renewal, indexation, accrual) per line; structurally separated restricted (PII) payload.
2. **Lever register**: levers with top-down sizing (percentage band on an addressable slice of the baseline), **sub-levers** with bottom-up sizing, savings treatment and counts-to-target netting (as in the workbook), overlap detection, netting against in-flight initiatives by stage, and a review state machine.
3. **AI drafting**: PydanticAI agents that reason only over aggregated, pseudonymised baseline views and propose lever types, slices, percentage bands, timing and rationale; a deterministic lever library as fallback; every amount computed by a Decimal sizing engine; persisted runs; correction telemetry.
4. **Conversion adapter**: an accepted lever becomes a `cost_reduction` initiative with a `cost_savings` benefit line, monthly `plan_base`/`plan_high` values, one-off cost lines, confidence and typed provenance, through the existing copilot confirm ledger so the only path to an initiative row is an explicit human confirmation.

**Decisions and alternatives rejected.**

| Decision | Chosen | Rejected and why |
|---|---|---|
| Data foundation | Dedicated `cost_*` bounded context with a fact table, conformed dimensions and versions | Extending `financial_cost_lines`/`financial_tenant_annual_baselines` (minimal-extension proposal): initiative-scoped tables and one-scalar baselines cannot hold a 100k-row dimensioned ledger, and `services/financial.py` is already a 7,478-line god object (verified finding backend-architecture-2) |
| Dimensions | Generic `cost_dimensions` + `cost_dimension_members` (hierarchical) + aliases, with a `role` enum | Fixed columns per dimension: the workbook alone has 14 attribute columns and enterprise ledgers differ per client |
| Lever ↔ baseline link | Slice filters **plus** materialised line membership and, for template-style programmes, explicit line assignment with allocation share | Filter-only (AI-first proposal): cannot reproduce the workbook's 1:1 mapping table or detect overlap deterministically |
| Sub-levers | First-class `cost_sub_levers` table with treatment and counts-to-target | Absent from all three proposals; required by the template's bottom-up model |
| HITL for drafts | Lever rows are the durable draft (run + per-lever status + review events) | `ai_copilot_actions` for drafts: user-bound, 24 h, one payload per action (all three proposals agree) |
| HITL for conversion | Reuse `ai_copilot_actions` (`convert_cost_lever`) through the existing confirm endpoint | Separate confirm mechanism: duplicates payload hash, expiry, exactly-once logic; and the large refactor of `services/ai.py` into a shared ledger class (AI-first proposal) is deferred because that path is security-sensitive and already verified correct |
| Vendor pseudonyms | Stable per-tenant HMAC tokens stored on members (AI-first proposal) | Per-run token map persisted on the run (ledger proposal): cross-run consistency matters for evals and for "same vendor across towers"; the map still never leaves the server |
| File bytes | Postgres `bytea` parts with RLS and cascade (ledger proposal) | Supabase Storage: unused anywhere today, absent from the local stack, adds a second authority surface |
| Amounts | Never model-generated; percentages and rationale only | Letting the model size: contradicts the project's existing rule and the audit need |
| Who converts | `transformation_office` (matches the RESTRICTIVE `operating_model_insert` policy on `initiatives`) | Extending to `finance_lead` requires relaxing a verified DB policy; a product decision (D2) |

**Effort.** About 14–18 engineer-weeks (two backend, one frontend) over roughly 10–12 calendar weeks in five phases; critical path schema → import commit → slice RPCs → sizing → conversion → acceptance, with the AI track joining before final acceptance.

**Pre-conditions from the code review that must land first or in parallel** (verified findings): stop reads from rewriting the financial grid (money-decimal-2), fix inflation compounding (money-decimal-3), make multi-row financial writes atomic (backend-architecture-5), page every list read (backend-architecture-1), decompression caps on uploads (file-import-export-3), align the nginx body limit (file-import-export-4), deploy the Procrastinate worker. The conversion adapter writes through `update_configurable_financial_grid`, so items 1–3 directly affect its correctness.

## 1. Scope, personas and journeys

### 1.1 In scope
Enterprise cost ledger import and exploration; lever register with top-down and bottom-up sizing; AI drafting and business-case drafting; conversion into initiatives; exports (baseline, lever register, per-lever one-pager) in a template-compatible, formula-safe workbook; import of an existing lever register and line-to-lever mapping from the A&M template so in-flight engagements can be loaded.

### 1.2 Out of scope
Business-plan sheets; GL or ERP connectors and FX feeds; allocation of baseline lines into shared-cost pools (follow-on); approval chains beyond accept/convert; forecasting.

### 1.3 Personas (existing roles; no new roles)
| Persona | Role | Can |
|---|---|---|
| Cost-takeout lead | `transformation_office` | everything, including confirming conversions |
| Finance lead / benefits controller | `finance_lead` | import, reconcile, taxonomy, levers, request conversion |
| Tenant administrator | `tenant_admin` | taxonomy, FX, mapping templates, AI toggles; read baseline and levers |
| PMO lead, executive sponsor | read baseline and levers | |
| Workstream lead, business benefit owner, viewer | read lever register | |
| Initiative owner | inherits converted initiatives with "sourced from lever" provenance | |

### 1.4 Journeys
J1 Configure taxonomy and lever library (install starter catalogue; add client members by upload or during import). J2 Import a baseline (upload → detect → map → resolve values → validate → preview and reconcile → commit version). J3 Explore (treemap, pivot by up to three dimensions, renewal calendar, vendor concentration, version compare, drill to lines; restricted payload behind a capability and audit). J4 Draft levers (AI run over a version and scope; library; manual; or import the template's register). J5 Review and size (slices, bands, sub-levers with treatment and counts-to-target, ramp, one-off cost, confidence, complexity; top-down vs bottom-up variance; overlap; remaining addressable after in-flight initiatives). J6 Convert (request → copilot draft with preview and guardrails → TO confirms → initiative with benefit line, values, cost lines, provenance). J7 Track (unchanged portfolio reporting; lever page shows initiative stage and realised vs sized).

## 2. Domain model and schema

Conventions on every table: `tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE`; `UNIQUE (tenant_id, id)` so children use composite tenant FKs; RLS enabled with four named policies or explicit `REVOKE`; indexes leading with `tenant_id`; money `NUMERIC(15,4)`, FX `NUMERIC(18,8)`, percentages `NUMERIC(7,4)`; `TIMESTAMPTZ`. New tables are appended to the RESTRICTIVE policy generator and the `guard_operating_tenant_references` list in `20261012000002` style, and to the tenant-deletion inventory.

### 2.1 Capability functions — migration `20261101000001_cost_ledger_core.sql`
```sql
CREATE FUNCTION app_can_manage_cost_baseline()        RETURNS BOOLEAN LANGUAGE sql STABLE AS $$ SELECT current_user_role() IN ('transformation_office','finance_lead') $$;
CREATE FUNCTION app_can_view_cost_baseline()          RETURNS BOOLEAN LANGUAGE sql STABLE AS $$ SELECT current_user_role() IN ('transformation_office','finance_lead','tenant_admin','pmo_lead','executive_sponsor') $$;
CREATE FUNCTION app_can_view_restricted_cost_data()   RETURNS BOOLEAN LANGUAGE sql STABLE AS $$ SELECT current_user_role() IN ('transformation_office','finance_lead') $$;
CREATE FUNCTION app_can_manage_cost_taxonomy()        RETURNS BOOLEAN LANGUAGE sql STABLE AS $$ SELECT current_user_role() IN ('transformation_office','finance_lead','tenant_admin') $$;
CREATE FUNCTION app_can_manage_cost_levers()          RETURNS BOOLEAN LANGUAGE sql STABLE AS $$ SELECT current_user_role() IN ('transformation_office','finance_lead') $$;
CREATE FUNCTION app_can_view_cost_levers()            RETURNS BOOLEAN LANGUAGE sql STABLE AS $$ SELECT current_user_role() IN ('transformation_office','finance_lead','tenant_admin','pmo_lead','executive_sponsor','viewer','business_benefit_owner','workstream_lead') $$;
```
Search path binding and grants exactly as `20261012000002` does. Mirrored in `apps/api/app/core/rbac.py` and `apps/web/src/app/core/rbac/operating-model-permissions.ts` (§5.5); a unit test diffs the three matrices.

### 2.2 Taxonomy
```sql
CREATE TABLE cost_dimensions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  key TEXT NOT NULL CHECK (key ~ '^[a-z][a-z0-9_]{1,59}$'), label TEXT NOT NULL CHECK (char_length(label) <= 200), description TEXT,
  kind TEXT NOT NULL CHECK (kind IN ('hierarchy','flat')),
  role TEXT NOT NULL DEFAULT 'custom' CHECK (role IN ('tower','category','functional_area','cost_layer','cost_centre','gl_account','vendor',
        'application','business_unit','function','legal_entity','region','profit_centre','project','pool','custom')),
  sensitivity TEXT NOT NULL DEFAULT 'standard' CHECK (sensitivity IN ('standard','commercial','restricted')),
  agent_visibility TEXT NOT NULL DEFAULT 'aggregate' CHECK (agent_visibility IN ('aggregate','tokenised','hidden')),
  max_depth SMALLINT NOT NULL DEFAULT 1 CHECK (max_depth BETWEEN 1 AND 8),
  is_system BOOLEAN NOT NULL DEFAULT FALSE, is_active BOOLEAN NOT NULL DEFAULT TRUE, display_order INTEGER NOT NULL DEFAULT 0, catalog_version TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, key), UNIQUE (tenant_id, id));

CREATE TABLE cost_dimension_members (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  dimension_id UUID NOT NULL, code TEXT NOT NULL CHECK (char_length(code) BETWEEN 1 AND 80), label TEXT NOT NULL CHECK (char_length(label) <= 200),
  parent_member_id UUID, depth SMALLINT NOT NULL DEFAULT 0 CHECK (depth BETWEEN 0 AND 7), path TEXT NOT NULL,          -- maintained by trigger
  token TEXT,                                   -- stable pseudonym 'V-7K3QD' = base32(hmac_sha256(tenant_salt, code))[:5]; set for tokenised dimensions
  attributes JSONB NOT NULL DEFAULT '{}'::jsonb, external_ref TEXT, is_active BOOLEAN NOT NULL DEFAULT TRUE, display_order INTEGER NOT NULL DEFAULT 0,
  created_by UUID REFERENCES users(id), created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, dimension_id, code), UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, dimension_id) REFERENCES cost_dimensions(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, parent_member_id) REFERENCES cost_dimension_members(tenant_id, id) ON DELETE SET NULL);
CREATE INDEX cdm_tree_idx ON cost_dimension_members(tenant_id, dimension_id, parent_member_id, display_order);
CREATE INDEX cdm_path_idx ON cost_dimension_members(tenant_id, dimension_id, path text_pattern_ops);

CREATE TABLE cost_dimension_member_aliases (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  dimension_id UUID NOT NULL, member_id UUID NOT NULL, alias_normalised TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT 'import' CHECK (source IN ('import','manual','ai_confirmed')), confirmed_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, dimension_id, alias_normalised),
  FOREIGN KEY (tenant_id, dimension_id) REFERENCES cost_dimensions(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, member_id) REFERENCES cost_dimension_members(tenant_id, id) ON DELETE CASCADE);
```
RLS: SELECT `tenant_id = current_tenant_id() AND (app_can_view_cost_baseline() OR app_can_manage_cost_taxonomy())`; writes `app_can_manage_cost_taxonomy()` (members also `app_can_manage_cost_baseline()` because imports create members); `is_system` dimensions cannot be deleted.

Starter catalogue roles seeded for every tenant (`cost-taxonomy-v1`): `tower` (hierarchy depth 3: tower / category / sub-category, with the A&M technology towers and enterprise functions), `functional_area`, `cost_layer`, `cost_centre` (hierarchy), `gl_account` (hierarchy: P&L line / account group / GL), `vendor` (commercial, tokenised), `application`, `business_unit`, `function`, `legal_entity`, `region`, `project`, `pool` (addressable pool, e.g. "Tech-held" / "Business-held"). The template's `Cost Category` and `Functional Area` map to `category` level of `tower` and to `functional_area`; `Cost Layer`, `Service Area`, `Platform or Department` map to `cost_layer`, `category`, `cost_centre` respectively or stay as attributes.

### 2.3 Baselines, versions and fact lines
```sql
CREATE TABLE cost_baselines (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  code TEXT NOT NULL CHECK (code ~ '^[A-Z0-9][A-Z0-9_-]{1,39}$'), name TEXT NOT NULL CHECK (char_length(name) <= 200), description TEXT,
  scope_kind TEXT NOT NULL DEFAULT 'enterprise' CHECK (scope_kind IN ('enterprise','function','technology','custom')),
  reporting_currency CHAR(3) NOT NULL, fiscal_year_start_month SMALLINT NOT NULL CHECK (fiscal_year_start_month BETWEEN 1 AND 12),  -- snapshots
  grain TEXT NOT NULL CHECK (grain IN ('month','year')), status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','archived')),
  current_version_id UUID, created_by UUID REFERENCES users(id), updated_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, code), UNIQUE (tenant_id, id));

CREATE TABLE cost_baseline_versions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  baseline_id UUID NOT NULL, version_no INTEGER NOT NULL CHECK (version_no >= 1), label TEXT NOT NULL CHECK (char_length(label) <= 200),
  scenario TEXT NOT NULL CHECK (scenario IN ('actual','budget','forecast','plan')),
  period_start_year INTEGER NOT NULL, period_start_month SMALLINT NOT NULL CHECK (period_start_month BETWEEN 1 AND 12),
  period_end_year INTEGER NOT NULL, period_end_month SMALLINT NOT NULL CHECK (period_end_month BETWEEN 1 AND 12),
  months_covered SMALLINT NOT NULL CHECK (months_covered BETWEEN 1 AND 120),
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','committed','superseded','archived')),
  import_run_id UUID, line_count INTEGER NOT NULL DEFAULT 0, total_amount_reporting NUMERIC(15,4) NOT NULL DEFAULT 0, total_fte NUMERIC(12,2) NOT NULL DEFAULT 0,
  reconciliation_status TEXT NOT NULL DEFAULT 'pending' CHECK (reconciliation_status IN ('pending','passed','failed','waived')),
  fx_rate_type TEXT NOT NULL DEFAULT 'average' CHECK (fx_rate_type IN ('average','closing','budget')), notes TEXT,
  committed_at TIMESTAMPTZ, committed_by UUID REFERENCES users(id), superseded_at TIMESTAMPTZ,
  created_by UUID REFERENCES users(id), created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, baseline_id, version_no), UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, baseline_id) REFERENCES cost_baselines(tenant_id, id) ON DELETE CASCADE);
ALTER TABLE cost_baselines ADD CONSTRAINT cost_baselines_current_version_fk
  FOREIGN KEY (tenant_id, current_version_id) REFERENCES cost_baseline_versions(tenant_id, id) ON DELETE SET NULL;

CREATE TABLE cost_baseline_lines (                                  -- fact table
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  version_id UUID NOT NULL, line_no INTEGER NOT NULL, line_code TEXT,               -- template 'Baseline ID' (T-001) kept for traceability
  source_row_hash TEXT NOT NULL,
  period_year INTEGER NOT NULL CHECK (period_year BETWEEN 2000 AND 2100), period_month SMALLINT CHECK (period_month BETWEEN 1 AND 12),  -- fiscal label / ordinal; NULL month = annual
  amount NUMERIC(15,4) NOT NULL, source_currency CHAR(3) NOT NULL, fx_rate NUMERIC(18,8) NOT NULL DEFAULT 1 CHECK (fx_rate > 0), amount_reporting NUMERIC(15,4) NOT NULL,
  fte NUMERIC(12,2), quantity NUMERIC(15,4),
  cost_nature TEXT CHECK (cost_nature IN ('internal_labour','external_labour','software','hardware','cloud','services','managed_services','telecoms','facilities','depreciation','other')),
  run_change TEXT CHECK (run_change IN ('run','change')), opex_capex TEXT CHECK (opex_capex IN ('opex','capex')),
  in_scope BOOLEAN NOT NULL DEFAULT TRUE,                                            -- addressable pool membership (template 'Cost Location' / recon flag)
  recon_flag TEXT CHECK (recon_flag IN ('ok','out_of_scope','no_vendor_in_plan','vendor_not_in_review','control_total_adjustment','other')),
  contract_renewal_date DATE, contract_end_date DATE, indexation_pct NUMERIC(7,4), accrual_type TEXT CHECK (char_length(accrual_type) <= 60),
  label TEXT CHECK (char_length(label) <= 200), attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, version_id, line_no), UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, version_id) REFERENCES cost_baseline_versions(tenant_id, id) ON DELETE CASCADE);
CREATE INDEX cbl_version_period_idx ON cost_baseline_lines(tenant_id, version_id, period_year, period_month);
CREATE INDEX cbl_version_nature_idx ON cost_baseline_lines(tenant_id, version_id, cost_nature, run_change);
CREATE INDEX cbl_renewal_idx ON cost_baseline_lines(tenant_id, version_id, contract_renewal_date) WHERE contract_renewal_date IS NOT NULL;
CREATE INDEX cbl_hash_idx ON cost_baseline_lines(tenant_id, version_id, source_row_hash);

CREATE TABLE cost_baseline_line_restricted (                         -- PII and free text, structurally separated
  line_id UUID PRIMARY KEY, tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, version_id UUID NOT NULL,
  payload JSONB NOT NULL,                                            -- {"service_owner":..,"employee_id":..,"email":..,"notes":..}
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  FOREIGN KEY (tenant_id, line_id) REFERENCES cost_baseline_lines(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, version_id) REFERENCES cost_baseline_versions(tenant_id, id) ON DELETE CASCADE);
ALTER TABLE cost_baseline_line_restricted ENABLE ROW LEVEL SECURITY;
CREATE POLICY cblr_select ON cost_baseline_line_restricted FOR SELECT USING (tenant_id = current_tenant_id() AND app_can_view_restricted_cost_data());
REVOKE INSERT, UPDATE, DELETE ON cost_baseline_line_restricted FROM PUBLIC, anon, authenticated;

CREATE TABLE cost_baseline_line_dimensions (                         -- bridge: one row per (line, dimension)
  tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, line_id UUID NOT NULL, dimension_id UUID NOT NULL, member_id UUID NOT NULL, version_id UUID NOT NULL,
  PRIMARY KEY (line_id, dimension_id),
  FOREIGN KEY (tenant_id, line_id) REFERENCES cost_baseline_lines(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, dimension_id) REFERENCES cost_dimensions(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, member_id) REFERENCES cost_dimension_members(tenant_id, id) ON DELETE RESTRICT);
CREATE INDEX cbld_slice_idx ON cost_baseline_line_dimensions(tenant_id, version_id, dimension_id, member_id) INCLUDE (line_id);

CREATE TABLE cost_baseline_rollups (                                 -- committed cube cells, refreshed at commit only
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, version_id UUID NOT NULL,
  rollup_key TEXT NOT NULL CHECK (rollup_key IN ('total','dimension','dimension_nature','dimension_period','nature','period','renewal_bucket')),
  dimension_id UUID, member_id UUID, cost_nature TEXT, run_change TEXT, period_year INTEGER, period_month SMALLINT, renewal_bucket TEXT,
  amount_reporting NUMERIC(15,4) NOT NULL, fte NUMERIC(12,2), line_count INTEGER NOT NULL,
  UNIQUE NULLS NOT DISTINCT (tenant_id, version_id, rollup_key, dimension_id, member_id, cost_nature, run_change, period_year, period_month, renewal_bucket),
  FOREIGN KEY (tenant_id, version_id) REFERENCES cost_baseline_versions(tenant_id, id) ON DELETE CASCADE);

CREATE TABLE cost_baseline_reconciliations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, version_id UUID NOT NULL,
  check_key TEXT NOT NULL,                     -- grand_total | row_count | fte_total | member_total:<dim>:<code> | period_total:<yyyy>-M<mm> | pool_total:<code>
  expected NUMERIC(18,4), actual NUMERIC(18,4) NOT NULL, variance NUMERIC(18,4),
  tolerance_abs NUMERIC(18,4) NOT NULL DEFAULT 1, tolerance_pct NUMERIC(7,4) NOT NULL DEFAULT 0.01,
  status TEXT NOT NULL CHECK (status IN ('passed','failed','waived')), waived_by UUID REFERENCES users(id), waived_reason TEXT, waived_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, version_id, check_key), FOREIGN KEY (tenant_id, version_id) REFERENCES cost_baseline_versions(tenant_id, id) ON DELETE CASCADE);

CREATE TABLE fx_rates (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  from_currency CHAR(3) NOT NULL, to_currency CHAR(3) NOT NULL, rate_type TEXT NOT NULL CHECK (rate_type IN ('average','closing','budget')),
  period_year INTEGER NOT NULL, period_month SMALLINT CHECK (period_month BETWEEN 1 AND 12), rate NUMERIC(18,8) NOT NULL CHECK (rate > 0), source TEXT,
  created_by UUID REFERENCES users(id), created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE NULLS NOT DISTINCT (tenant_id, from_currency, to_currency, rate_type, period_year, period_month));
```
RLS for baselines, versions, reconciliations and FX: SELECT `app_can_view_cost_baseline()`, writes `app_can_manage_cost_baseline()`. Fact lines, bridge rows and rollups: SELECT as above; `REVOKE INSERT, UPDATE, DELETE … FROM authenticated` because only the reviewed commit path writes them.

### 2.4 Mapping templates and import staging
```sql
CREATE TABLE cost_mapping_templates (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  name TEXT NOT NULL CHECK (char_length(name) <= 120), description TEXT, source_signature TEXT,
  column_map JSONB NOT NULL,          -- [{source_header, target:{kind:'field'|'dimension'|'restricted'|'period_column'|'ignore', key, level}, transforms:[...]}]
  value_maps JSONB NOT NULL DEFAULT '{}'::jsonb, defaults JSONB NOT NULL DEFAULT '{}'::jsonb, period_rules JSONB NOT NULL DEFAULT '{}'::jsonb,
  is_default BOOLEAN NOT NULL DEFAULT FALSE, usage_count INTEGER NOT NULL DEFAULT 0, last_used_at TIMESTAMPTZ,
  created_by UUID REFERENCES users(id), created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, name), UNIQUE (tenant_id, id));

CREATE TABLE cost_baseline_import_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  baseline_id UUID, target_version_id UUID,
  status TEXT NOT NULL DEFAULT 'uploaded' CHECK (status IN ('uploaded','parsing','mapping_required','mapped','validating','preview_ready','committing','committed','failed','cancelled','expired')),
  file_name TEXT NOT NULL CHECK (char_length(file_name) <= 255), file_kind TEXT NOT NULL CHECK (file_kind IN ('xlsx','csv')),
  file_size_bytes BIGINT NOT NULL CHECK (file_size_bytes > 0), file_sha256 TEXT NOT NULL, sheet_name TEXT, header_row INTEGER,
  detected_headers JSONB, detected_signature TEXT, column_profiles JSONB, mapping_template_id UUID, mapping JSONB,
  row_count_total INTEGER, row_count_valid INTEGER, row_count_warning INTEGER, row_count_error INTEGER, validation_summary JSONB, reconciliation_preview JSONB,
  options JSONB NOT NULL DEFAULT '{}'::jsonb, idempotency_key TEXT, job_id BIGINT, error TEXT,
  expires_at TIMESTAMPTZ NOT NULL DEFAULT (NOW() + INTERVAL '7 days'),
  created_by UUID NOT NULL REFERENCES users(id), created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, id), UNIQUE (tenant_id, idempotency_key),
  FOREIGN KEY (tenant_id, baseline_id) REFERENCES cost_baselines(tenant_id, id) ON DELETE SET NULL,
  FOREIGN KEY (tenant_id, mapping_template_id) REFERENCES cost_mapping_templates(tenant_id, id) ON DELETE SET NULL);

CREATE TABLE cost_baseline_import_files (   -- raw bytes in 8 MiB parts; no authenticated access at all; purged per retention
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, run_id UUID NOT NULL,
  part_no INTEGER NOT NULL CHECK (part_no >= 0), byte_length INTEGER NOT NULL CHECK (byte_length BETWEEN 1 AND 8388608), content BYTEA NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), UNIQUE (tenant_id, run_id, part_no),
  FOREIGN KEY (tenant_id, run_id) REFERENCES cost_baseline_import_runs(tenant_id, id) ON DELETE CASCADE);
ALTER TABLE cost_baseline_import_files ENABLE ROW LEVEL SECURITY; REVOKE ALL ON cost_baseline_import_files FROM PUBLIC, anon, authenticated;

CREATE TABLE cost_baseline_import_rows (    -- staging, standard fields only
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, run_id UUID NOT NULL, row_no INTEGER NOT NULL,
  raw JSONB NOT NULL, normalised JSONB, status TEXT NOT NULL DEFAULT 'valid' CHECK (status IN ('valid','warning','error','ignored')), issues JSONB NOT NULL DEFAULT '[]'::jsonb,
  UNIQUE (tenant_id, run_id, row_no), FOREIGN KEY (tenant_id, run_id) REFERENCES cost_baseline_import_runs(tenant_id, id) ON DELETE CASCADE);

CREATE TABLE cost_baseline_import_rows_restricted (   -- raw cells of restricted-mapped columns
  tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, run_id UUID NOT NULL, row_no INTEGER NOT NULL, payload JSONB NOT NULL,
  PRIMARY KEY (run_id, row_no), FOREIGN KEY (tenant_id, run_id) REFERENCES cost_baseline_import_runs(tenant_id, id) ON DELETE CASCADE);
ALTER TABLE cost_baseline_import_rows_restricted ENABLE ROW LEVEL SECURITY; REVOKE ALL ON cost_baseline_import_rows_restricted FROM PUBLIC, anon, authenticated;
```
Restricted columns are split at parse time (heuristic or mapping), so the preview endpoint physically cannot return a person's name even with an API coding mistake.

### 2.5 Lever register — migration `20261101000002_cost_lever_register.sql`
```sql
CREATE TABLE cost_lever_library (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  key TEXT NOT NULL CHECK (key ~ '^[a-z][a-z0-9_]{1,79}$'), name TEXT NOT NULL CHECK (char_length(name) <= 160),
  lever_type TEXT NOT NULL CHECK (lever_type IN ('vendor_consolidation','contract_renegotiation','demand_management','application_rationalisation',
     'cloud_infra_optimisation','licence_optimisation','premium_support_rationalisation','managed_service_consolidation','automation','org_spans_layers',
     'offshoring_nearshoring','process_simplification','policy_change','make_vs_buy','asset_lifecycle','data_platform_consolidation','other')),
  description TEXT, hypothesis_template TEXT, applicability JSONB NOT NULL DEFAULT '{}'::jsonb,
  savings_pct_low NUMERIC(7,4) NOT NULL CHECK (savings_pct_low BETWEEN 0 AND 100), savings_pct_high NUMERIC(7,4) NOT NULL CHECK (savings_pct_high BETWEEN 0 AND 100 AND savings_pct_high >= savings_pct_low),
  savings_pct_cap NUMERIC(7,4) NOT NULL DEFAULT 60, one_off_cost_pct NUMERIC(7,4) NOT NULL DEFAULT 0 CHECK (one_off_cost_pct BETWEEN 0 AND 500),
  ramp_months_default INTEGER NOT NULL DEFAULT 6 CHECK (ramp_months_default BETWEEN 0 AND 60), time_to_value_months_low SMALLINT, time_to_value_months_high SMALLINT,
  complexity_default TEXT NOT NULL DEFAULT 'medium' CHECK (complexity_default IN ('low','medium','high')),
  confidence_default TEXT NOT NULL DEFAULT 'medium' CHECK (confidence_default IN ('low','medium','high')),
  default_treatment TEXT NOT NULL DEFAULT 'true_saving',
  initiative_tag TEXT NOT NULL DEFAULT 'other', suggested_kpis JSONB NOT NULL DEFAULT '[]'::jsonb, suggested_risks JSONB NOT NULL DEFAULT '[]'::jsonb,
  is_system BOOLEAN NOT NULL DEFAULT FALSE, origin TEXT NOT NULL DEFAULT 'tenant' CHECK (origin IN ('catalog','tenant')), catalog_version TEXT,
  is_active BOOLEAN NOT NULL DEFAULT TRUE, display_order INTEGER NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, key), UNIQUE (tenant_id, id));

CREATE TABLE cost_lever_runs (                                       -- one AI drafting run
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, baseline_version_id UUID NOT NULL,
  scope JSONB NOT NULL DEFAULT '{}'::jsonb,
  status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','aggregating','generating','awaiting_review','completed','failed','cancelled','expired')),
  agent_status TEXT CHECK (agent_status IN ('generated','deterministic_fallback','mixed')), trace_id TEXT, trace_url TEXT, model TEXT,
  chunk_count INTEGER NOT NULL DEFAULT 0, chunks_generated INTEGER NOT NULL DEFAULT 0, chunks_fallback INTEGER NOT NULL DEFAULT 0,
  input_tokens INTEGER NOT NULL DEFAULT 0, output_tokens INTEGER NOT NULL DEFAULT 0, estimated_cost_usd NUMERIC(10,4),
  agent_view_hash TEXT, agent_view JSONB,                            -- exact aggregated, pseudonymised view sent (no raw rows by construction)
  draft_count INTEGER NOT NULL DEFAULT 0, edited_count INTEGER NOT NULL DEFAULT 0, rejected_count INTEGER NOT NULL DEFAULT 0, error TEXT, job_id BIGINT,
  requested_by UUID NOT NULL REFERENCES users(id), expires_at TIMESTAMPTZ NOT NULL DEFAULT (NOW() + INTERVAL '14 days'),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, id), FOREIGN KEY (tenant_id, baseline_version_id) REFERENCES cost_baseline_versions(tenant_id, id) ON DELETE CASCADE);
-- SELECT app_can_view_cost_levers(); writes service role only

CREATE TABLE cost_levers (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  lever_code TEXT NOT NULL,                                          -- 'L01' from the template or generated 'L-001'
  name TEXT NOT NULL CHECK (char_length(name) <= 160), lever_type TEXT NOT NULL, library_key TEXT,
  origin TEXT NOT NULL CHECK (origin IN ('ai','library','manual','imported')), run_id UUID, baseline_version_id UUID NOT NULL,
  pool_member_id UUID,                                               -- addressable pool this lever draws on (e.g. Tech-held)
  related_lever_id UUID,                                             -- template 'Related Primary Lever' for business-held levers
  description TEXT, hypothesis TEXT, rationale TEXT, dependencies_text TEXT,
  risks JSONB NOT NULL DEFAULT '[]'::jsonb, kpis JSONB NOT NULL DEFAULT '[]'::jsonb, next_steps JSONB NOT NULL DEFAULT '[]'::jsonb, business_units_text TEXT,
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','under_review','accepted','rejected','parked','conversion_requested','converted','archived')),
  complexity TEXT NOT NULL DEFAULT 'medium' CHECK (complexity IN ('low','medium','high')),
  time_to_value_months_low SMALLINT, time_to_value_months_high SMALLINT, timing_trigger TEXT,
  -- top-down sizing (template 'GSD Initiatives' row)
  addressable_amount NUMERIC(15,4) NOT NULL DEFAULT 0, addressable_pct NUMERIC(7,4) NOT NULL DEFAULT 100, annualisation_factor NUMERIC(9,6) NOT NULL DEFAULT 1,
  savings_pct_low NUMERIC(7,4) NOT NULL CHECK (savings_pct_low BETWEEN 0 AND 100), savings_pct_high NUMERIC(7,4) NOT NULL CHECK (savings_pct_high BETWEEN 0 AND 100 AND savings_pct_high >= savings_pct_low),
  savings_low NUMERIC(15,4) NOT NULL DEFAULT 0, savings_mid NUMERIC(15,4) NOT NULL DEFAULT 0, savings_high NUMERIC(15,4) NOT NULL DEFAULT 0,
  mid_rule TEXT NOT NULL DEFAULT 'average' CHECK (mid_rule IN ('average','weighted')),
  -- bottom-up roll-up (from sub-levers; see cost_sub_levers)
  bottom_up_low NUMERIC(15,4) NOT NULL DEFAULT 0, bottom_up_high NUMERIC(15,4) NOT NULL DEFAULT 0, bottom_up_mid NUMERIC(15,4) NOT NULL DEFAULT 0, bottom_up_counted NUMERIC(15,4) NOT NULL DEFAULT 0,
  -- netting against in-flight initiatives (computed)
  in_flight_committed NUMERIC(15,4) NOT NULL DEFAULT 0, in_flight_pipeline NUMERIC(15,4) NOT NULL DEFAULT 0, remaining_addressable NUMERIC(15,4) NOT NULL DEFAULT 0,
  one_off_cost_pct NUMERIC(7,4), one_off_cost NUMERIC(15,4) NOT NULL DEFAULT 0,
  start_year INTEGER NOT NULL CHECK (start_year BETWEEN 2020 AND 2060), start_month SMALLINT NOT NULL CHECK (start_month BETWEEN 1 AND 12),
  ramp_months INTEGER NOT NULL DEFAULT 6 CHECK (ramp_months BETWEEN 0 AND 60), horizon_months INTEGER NOT NULL DEFAULT 36 CHECK (horizon_months BETWEEN 12 AND 120),
  confidence TEXT NOT NULL DEFAULT 'medium' CHECK (confidence IN ('low','medium','high')), benefit_confidence_pct NUMERIC(5,2) NOT NULL DEFAULT 50,
  owner_id UUID REFERENCES users(id), workstream_id UUID REFERENCES workstreams(id), business_unit_ids UUID[] NOT NULL DEFAULT '{}',
  out_of_band BOOLEAN NOT NULL DEFAULT FALSE, ai_payload_hash TEXT, review_edit_count INTEGER NOT NULL DEFAULT 0, materially_corrected BOOLEAN NOT NULL DEFAULT FALSE,
  sizing JSONB NOT NULL DEFAULT '{}'::jsonb, sizing_engine_version TEXT,
  initiative_id UUID, copilot_action_id UUID, converted_at TIMESTAMPTZ, converted_by UUID REFERENCES users(id), conversion_state JSONB NOT NULL DEFAULT '{}'::jsonb,
  reviewed_by UUID REFERENCES users(id), reviewed_at TIMESTAMPTZ, rejection_reason TEXT,
  created_by UUID REFERENCES users(id), created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, lever_code), UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, initiative_id) REFERENCES initiatives(tenant_id, id) ON DELETE SET NULL,            -- initiatives_tenant_id_id_uidx exists (20260619000001)
  FOREIGN KEY (tenant_id, baseline_version_id) REFERENCES cost_baseline_versions(tenant_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (tenant_id, run_id) REFERENCES cost_lever_runs(tenant_id, id) ON DELETE SET NULL,
  FOREIGN KEY (tenant_id, pool_member_id) REFERENCES cost_dimension_members(tenant_id, id) ON DELETE SET NULL,
  FOREIGN KEY (tenant_id, related_lever_id) REFERENCES cost_levers(tenant_id, id) ON DELETE SET NULL);
CREATE UNIQUE INDEX cost_levers_initiative_uidx ON cost_levers(tenant_id, initiative_id) WHERE initiative_id IS NOT NULL;
CREATE INDEX cost_levers_version_status_idx ON cost_levers(tenant_id, baseline_version_id, status, lever_code);
-- SELECT app_can_view_cost_levers(); writes app_can_manage_cost_levers(); trigger guard_cost_lever_conversion_fields() rejects browser-side changes to
-- initiative_id, copilot_action_id, converted_*, conversion_state and any transition to 'converted' (mirrors guard_initiative_operating_fields).

CREATE TABLE cost_lever_slices (                                      -- the lever's addressable scope as a filter
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, lever_id UUID NOT NULL, version_id UUID NOT NULL,
  slice_filter JSONB NOT NULL,       -- {"dims":{"tower":["APPS"],"vendor":["V-7K3QD"]},"cost_nature":["software"],"run_change":"run","in_scope":true}
  addressable_amount NUMERIC(15,4) NOT NULL, line_count INTEGER NOT NULL, fte NUMERIC(12,2), computed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), is_primary BOOLEAN NOT NULL DEFAULT TRUE,
  UNIQUE (tenant_id, id), FOREIGN KEY (tenant_id, lever_id) REFERENCES cost_levers(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, version_id) REFERENCES cost_baseline_versions(tenant_id, id) ON DELETE CASCADE);

CREATE TABLE cost_lever_lines (                                       -- line-level assignment with allocation share (template tblLeverMap; also the materialised slice membership)
  tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, lever_id UUID NOT NULL, line_id UUID NOT NULL,
  share NUMERIC(7,4) NOT NULL DEFAULT 100 CHECK (share > 0 AND share <= 100), amount_reporting NUMERIC(15,4) NOT NULL,   -- amount × share
  source TEXT NOT NULL DEFAULT 'slice' CHECK (source IN ('slice','assigned','imported')),
  treatment_hint TEXT, seat_driver TEXT,                              -- template 'Savings Treatment' / 'Seat Driver' columns on the mapping table
  PRIMARY KEY (lever_id, line_id),
  FOREIGN KEY (tenant_id, lever_id) REFERENCES cost_levers(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, line_id) REFERENCES cost_baseline_lines(tenant_id, id) ON DELETE CASCADE);
CREATE INDEX cll_line_idx ON cost_lever_lines(tenant_id, line_id);   -- overlap detection and "Σ share per line ≤ 100" validation

CREATE TABLE cost_sub_levers (                                        -- template sub-lever table (bottom-up)
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, lever_id UUID NOT NULL,
  code TEXT NOT NULL,                                                 -- '2a'
  name TEXT NOT NULL CHECK (char_length(name) <= 200), mechanism TEXT,
  slice_filter JSONB, scope_amount NUMERIC(15,4) NOT NULL DEFAULT 0,  -- Σ of scope lines (computed when slice_filter set; manual otherwise)
  savings_pct_low NUMERIC(7,4) NOT NULL DEFAULT 0, savings_pct_high NUMERIC(7,4) NOT NULL DEFAULT 0,
  savings_low NUMERIC(15,4) NOT NULL DEFAULT 0, savings_high NUMERIC(15,4) NOT NULL DEFAULT 0, savings_mid NUMERIC(15,4) NOT NULL DEFAULT 0,
  treatment TEXT NOT NULL DEFAULT 'true_saving' CHECK (treatment IN ('true_saving','cost_avoidance','cost_shift','enabler','dependency','control','mixed')),
  counts_to_target TEXT NOT NULL DEFAULT 'yes' CHECK (counts_to_target IN ('yes','yes_net_only','partial','no','no_overlap','no_tracked_separately')),
  counted_share NUMERIC(7,4) NOT NULL DEFAULT 100,                    -- 100 for yes, 50 default for partial, 0 for no*
  overlaps_sub_lever_id UUID,                                         -- structured replacement for 'No – overlaps 3d'
  counted_mid NUMERIC(15,4) NOT NULL DEFAULT 0,                       -- savings_mid × counted_share / 100 (0 for no*)
  timing_trigger TEXT, start_year INTEGER, start_month SMALLINT, ramp_months INTEGER,
  display_order INTEGER NOT NULL DEFAULT 0, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, lever_id, code), UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, lever_id) REFERENCES cost_levers(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, overlaps_sub_lever_id) REFERENCES cost_sub_levers(tenant_id, id) ON DELETE SET NULL);
CREATE TABLE cost_sub_lever_lines (
  tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, sub_lever_id UUID NOT NULL, line_id UUID NOT NULL, amount_reporting NUMERIC(15,4) NOT NULL,
  PRIMARY KEY (sub_lever_id, line_id),
  FOREIGN KEY (tenant_id, sub_lever_id) REFERENCES cost_sub_levers(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, line_id) REFERENCES cost_baseline_lines(tenant_id, id) ON DELETE CASCADE);

CREATE TABLE cost_lever_phasing (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, lever_id UUID NOT NULL,
  fiscal_year INTEGER NOT NULL CHECK (fiscal_year BETWEEN 2020 AND 2060),
  savings_low NUMERIC(15,4) NOT NULL DEFAULT 0, savings_high NUMERIC(15,4) NOT NULL DEFAULT 0, one_off_cost NUMERIC(15,4) NOT NULL DEFAULT 0,
  source TEXT NOT NULL DEFAULT 'computed' CHECK (source IN ('computed','manual')),
  UNIQUE (tenant_id, lever_id, fiscal_year), FOREIGN KEY (tenant_id, lever_id) REFERENCES cost_levers(tenant_id, id) ON DELETE CASCADE);

CREATE TABLE cost_lever_review_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, lever_id UUID NOT NULL,
  event_type TEXT NOT NULL CHECK (event_type IN ('created','edited','sized','accepted','rejected','parked','reopened','conversion_requested','converted','comment')),
  actor_id UUID REFERENCES users(id), before_data JSONB, after_data JSONB, ai_corrected BOOLEAN NOT NULL DEFAULT FALSE, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  FOREIGN KEY (tenant_id, lever_id) REFERENCES cost_levers(tenant_id, id) ON DELETE CASCADE);
```
Lever-type values include the template's categories (premium support, managed-service consolidation, data-platform consolidation). The tenant's `Initiative Categorisation` and `Simplification Lever` lists become members of two flat dimensions (`lever_category`, `simplification_lever`) referenced from `cost_levers.attributes` through the existing `financial_attribute_definitions` pattern, or kept as JSON tags; decision D10.

### 2.6 Modified tables and shared objects
| Object | Change |
|---|---|
| `financial_benefit_lines`, `financial_cost_lines` | `ADD COLUMN cost_lever_id UUID` with composite FK to `cost_levers(tenant_id, id) ON DELETE SET NULL` and index; provenance also in `attributes` for exports |
| `audit_log` | extend the action CHECK with `import`, `convert`, `view` using `NOT VALID` then `VALIDATE` (fixes the `restore` defect in the same change if adopted) |
| `guard_operating_tenant_references()` | append `(baseline_version_id, cost_baseline_versions)`, `(version_id, cost_baseline_versions)`, `(lever_id, cost_levers)`, `(cost_lever_id, cost_levers)`, `(dimension_id, cost_dimensions)`, `(member_id, cost_dimension_members)`, `(pool_member_id, cost_dimension_members)`, `(sub_lever_id, cost_sub_levers)`; triggers on every authenticated-writable new table |
| RESTRICTIVE `operating_model_*` policies | generated for new authenticated-writable tables with the capability functions above |
| `organizations.settings.cost_baseline` | `retain_source_files_days`, `inline_max_rows`, `max_rows`, `ai_lever_drafting_enabled`, `ai_mapping_assist_enabled`, `vendor_tokenisation`, `confidence_pct {low:30, medium:50, high:75}`, `k_anonymity_fte`, `netting_committed_gate_number` (default 3), `mid_rule`, `partial_counted_share` (50) |
| Starter metric catalogue (optional, Phase 4) | `addressable_cost_baseline` (`semantic_role=cost_baseline`, `aggregation=last`, `applies_to=opt_in`), catalogue `financial-v3`, installed through the existing installer (idempotent) |
| `platform_tenant_deletion.TENANT_OBJECT_GROUPS` | new `cost_ledger` group in FK-safe order |
| `services/dashboard_config.py` | two dashboard definitions (`cost_baseline`, `cost_levers`, group `financial_operations`) |

### 2.7 RPCs (`SECURITY INVOKER`, RLS applies)
`cost_baseline_slice(version_id, group_by TEXT[] ≤ 3, filter JSONB)` → grouped amounts, FTE, line counts; `cost_baseline_addressable(version_id, filter)`; `cost_lever_overlap(version_id, filter, exclude_lever)`; `cost_lever_in_flight(lever_id, gate_number)` → committed benefit (initiatives linked to the lever or sharing its lines whose stage is at or beyond the configured gate) and pipeline (earlier stages) from `financial_metric_values` on `cost_savings`. All validate dimension keys against `current_tenant_id()` and build joins over the bridge table without dynamic SQL from client text. Commit (`cost_baseline_commit_import`) is `SECURITY DEFINER`, revoked from authenticated, executed only by the worker or API service-role path, and re-checks `tenant_id` on every statement.

### 2.8 Migration sequencing
Expand: the two migrations above (idempotent, one transaction each, no data rewrites). Backfill: `apps/api/scripts/install_cost_catalogs.py --all` installs taxonomy and lever library per tenant through an `install_cost_catalog` RPC modelled on `install_financial_metric_catalog`, plus `DashboardConfigService.ensure_defaults()`; `TenantBootstrapService.bootstrap_tenant` gains the same calls. Contract: nothing dropped in this release. Renumber the four duplicate migration prefixes first so the chain replays with the Supabase CLI (code review finding testing-ci-7).

### 2.9 Fixtures and seeds
Anonymised enterprise ledger CSV (480 rows, 40 lines × 12 fiscal months, towers across technology and functions, six synthetic payroll lines with employee columns, two USD lines, a totals row, a blank-amount row, an unmapped vendor; grand total exactly `120,000,000.0000`, FTE `318.50`); a technology template workbook built with the existing inline-string workbook builder (sheets `Cost Baseline`, `Levers`, `L01 …`, mirroring the real template's columns including `Baseline ID`, `Cost Location`, `Cost Centre`, `GL Account`, `Vendor`, `Service Owner` (restricted), `Cost Category`, `Functional Area`, annual amount, `CPI pct`, `Next Renewal Date`, `Accrual Type`, `Recon Flag`, and the mapping and sub-lever tables); mapping-template fixtures; `seed_cost_baseline_scenario.py` for the local tenant; a 500k-row generator for performance tests.

## 3. Backend

### 3.1 Module map
| Layer | File | Responsibility |
|---|---|---|
| Domain | `apps/api/app/domain/cost_baseline.py`, `domain/cost_levers.py` | Pydantic contracts: dimensions, members, baselines, versions, lines, `SliceFilter`, import runs, mappings, preview rows, reconciliation, FX; levers, sub-levers, slices, phasing, runs, `LeverSizingResult`, `ConversionRequest`, agent input/output models |
| Repository | `repositories/cost_taxonomy.py`, `repositories/cost_baseline.py` (RPC access, paged lines, restricted lookup, rollups, psycopg `COPY` bulk loader on the service-role path), `repositories/cost_levers.py` (levers, sub-levers, lines, phasing, events, runs, library, `next_lever_code()` with retry) | every query tenant-scoped; every list paged |
| Service | `services/cost_taxonomy.py`, `services/cost_baseline_readers.py` (`CsvReader`, `XlsxReader` on openpyxl `read_only=True, data_only=True`, header detection, column profiling), `services/cost_baseline_mapping.py` (synonyms, template signature, layout detection, restricted heuristics, optional AI assist), `services/cost_baseline_normaliser.py` (wide→long, Decimal parsing, fiscal periods, FX, member resolution, restricted split, row hash, sanitisation), `services/cost_baseline_validation.py`, `services/cost_baseline_import.py` (state machine, inline/async decision, preview, commit orchestration, retention), `services/cost_baseline_reconciliation.py`, `services/cost_baseline.py` (versions, slices, compare, exports), `services/cost_baseline_aggregation.py` (`build_agent_view`, `assert_agent_view_private`), `services/cost_lever_sizing.py`, `services/cost_lever_netting.py`, `services/cost_levers.py`, `services/cost_lever_conversion.py`, `services/cost_lever_workbook.py` (import of the template's register and mapping; exports), catalogues `cost_taxonomy_catalog.py`, `cost_lever_catalog.py` | no logic in routers |
| Agents | `agents/cost_lever_agent.py`, `agents/cost_mapping_agent.py` | PydanticAI agents with deterministic fallbacks (§4) |
| Jobs | `jobs/cost_baseline_jobs.py` registered in the single Procrastinate app (`import_paths` in `jobs/status_nudges.py`), queues `imports` and `agents`: `parse_import`, `validate_import`, `commit_import`, `purge_expired`, `run_lever_drafting` |
| Routers | `routers/cost_taxonomy.py`, `routers/cost_baselines.py`, `routers/cost_levers.py`; registered in `main.py`; `core/observability._normalize_path` extended |
| RBAC | `core/rbac.py`: `CAP_VIEW_COST_BASELINE`, `CAP_MANAGE_COST_BASELINE`, `CAP_VIEW_RESTRICTED_COST_DATA`, `CAP_VIEW_COST_LEVERS`, `CAP_MANAGE_COST_LEVERS` and the matching `assert_can_*` helpers |
| Config | `core/config.py`: `cost_import_max_body_bytes` (64 MiB, path-scoped in the body middleware), `cost_import_inline_max_rows` (10k), `cost_import_max_rows` (500k), `cost_import_max_columns` (120), `lever_agent_timeout_seconds` (20), `lever_agent_max_chunks` (12), `lever_agent_max_runs_per_day` (10) |
| Dependency | `openpyxl` added to `apps/api/pyproject.toml` (Package Verification Protocol) |

### 3.2 Routes
All routes `Depends(get_current_user)` and the request (RLS) client; the service-role client is injected only into the import service (file parts, staging, commit), the lever service (runs, review events, status transitions on conversion) and the audit writer, exactly as `routers/ai.py::_svc` injects `ledger_client`.

**`/cost-taxonomy`** — dimensions (GET, POST, PATCH), members (paged GET, POST, bulk POST ≤ 5,000, PATCH), aliases (POST), FX rates (GET, PUT), mapping templates (GET, POST, PATCH, DELETE), lever library (GET, POST, PATCH), `POST /catalog/install`. Auth: view → `assert_can_view_cost_baseline`; writes → `assert_can_manage_cost_taxonomy` (FX and templates → manage baseline).

**`/cost-baselines`**
| Route | Request → Response | Auth |
|---|---|---|
| `GET /cost-baselines`, `POST`, `PATCH /{id}`, `POST /{id}/archive` | baseline CRUD | view / manage |
| `GET /cost-baselines/{id}/versions`, `GET /cost-baselines/versions/{vid}` | versions and detail with reconciliation and rollups | view |
| `POST /cost-baselines/versions/{vid}/slice` | `SliceRequest(group_by ≤ 3, filter, period range)` → grouped rows | view (RPC) |
| `GET /cost-baselines/versions/{vid}/lines?filter&page&page_size≤200` | standard columns only | view |
| `GET /cost-baselines/versions/{vid}/lines/{line_id}/restricted` | restricted payload | `view_restricted` + audit `view` |
| `GET /cost-baselines/versions/{vid}/renewals?from&to` | renewal calendar buckets | view |
| `GET /cost-baselines/versions/{vid}/compare/{other}?group_by=` | variance by dimension | view |
| `POST /cost-baselines/versions/{vid}/supersede`, `/archive`, `/reconciliations/{check}/waive` | | manage |
| `GET /cost-baselines/versions/{vid}/export.csv|.xlsx?include_restricted=false` | formula-safe export | view / view_restricted (audited) |
| `POST /cost-baselines/imports` (multipart, streamed) | `ImportOptions` → `ImportRun` 202 | manage |
| `GET /cost-baselines/imports[/{run_id}]` | run detail with detected headers, profiles, suggested mapping, matched templates | manage |
| `PUT /cost-baselines/imports/{run_id}/mapping` | `ImportMappingUpdate(column_map, value_maps, defaults, period_rules, save_as_template?)` → validation inline or queued | manage |
| `GET …/unmapped-values`, `POST …/resolve-values` | create member / map alias / ignore | manage |
| `GET …/preview?status&page` | staged rows (standard fields), summary, reconciliation preview | manage |
| `POST …/commit` | `ImportCommitRequest(new_baseline?, version_label, supersede_current, control_totals[], tolerances)` → version (200) or run (202) | manage |
| `POST …/cancel` | | manage |

**`/cost-levers`**
| Route | Request → Response | Auth |
|---|---|---|
| `GET /cost-levers?version_id&status&lever_type&pool&q&page` | register with totals footer (gross, overlap-adjusted, counted to target, remaining addressable) | view levers |
| `POST /cost-levers` | `CostLeverCreate` → sized detail | manage levers |
| `GET /cost-levers/{id}` | lever, slices, lines, sub-levers, phasing, sizing, netting, overlap, events, initiative | view |
| `PATCH /cost-levers/{id}` | re-sized; review event; correction flag | manage |
| `POST /cost-levers/{id}/slices/preview` | `SliceFilter` → addressable preview | view |
| `PUT /cost-levers/{id}/lines` | explicit line assignment with shares (`Σ share per line within lever ≤ 100`) | manage |
| `GET/POST /cost-levers/{id}/sub-levers`, `PATCH/DELETE /sub-levers/{sid}` | bottom-up rows; lever roll-up recomputed | view / manage |
| `POST /cost-levers/{id}/accept|reject|park|reopen|archive` | | manage |
| `POST /cost-levers/{id}/draft-business-case` | AI business-case draft (not persisted until applied) | manage |
| `POST /cost-levers/{id}/request-conversion` | `ConversionRequest` → copilot draft (`convert_cost_lever`) with preview and guardrails | `initiatives.manage_all` and manage levers |
| existing `POST /ai/actions/{action_id}/confirm` | executes the conversion | existing checks + extension |
| `POST /cost-levers/runs`, `GET /cost-levers/runs[/{id}]`, `POST …/cancel` | AI drafting runs (never return `agent_view` or tokens) | manage / view |
| `POST /cost-levers/import-register` (multipart) | import a template register and mapping table against a committed version: matches `Baseline ID` to `line_code`, creates levers (`origin=imported`), lines and sub-levers | manage |
| `GET /cost-levers/export.xlsx?version_id`, `GET /cost-levers/{id}/business-case.xlsx` | template-compatible, formula-safe | view |

### 3.3 Import pipeline
```
POST /imports ─► streamed intake (8 MiB chunks, magic bytes, macro/zip-bomb guards, sha256) ─► file parts
   ├─ ≤ 2 MiB → inline parse (threadpool)          └─ else enqueue parse_import
parsing ─► header detection, column profiles, raw rows via COPY (restricted columns split) ─► mapping_required
PUT mapping (template | synonyms | AI assist) ─► mapped ─► validating (inline ≤ 10k rows, else worker) ─► preview_ready
GET preview / unmapped-values / resolve-values (loop)
POST commit ─► committing (SECURITY DEFINER commit in ONE transaction; set-based INSERT … SELECT) ─► committed | failed
```
Intake rejects `.xlsm` and `vbaProject.bin`, zips with more than 200 entries or any entry over 256 MiB uncompressed, and enforces the body limit on the stream rather than `Content-Length`. Parsing caps columns at 120 and rows at `cost_import_max_rows`; header row is the first row with at least three non-empty cells of which at least 60 % are non-numeric; restricted heuristics flag headers matching employee, staff, person, payee, name, email, phone, owner, manager, notes, comments, remarks (the template's `Service Owner` is caught). Validation parses Decimals in common locales, applies `amount_scale`, checks ISO-4217 currency and FX precedence (month, then annual, then identity), parses periods (`FY25`, `Jul-25`, ISO dates, Excel serials) through `FiscalCalendar` with a `fiscal_year_label` rule, resolves members by code → alias → value map → fuzzy suggestion, detects totals and subtotal rows (`^(grand )?total`) as ignored, flags duplicates and outliers, sanitises text (control characters, leading `= + - @ \t \r`), and splits restricted cells. Commit inserts lines, restricted payloads, bridge rows, rollups and reconciliation rows set-based, sets the current version, supersedes the previous one when requested, deletes staging and file parts (or schedules purge per retention), writes `audit_log(action='import')`. A second commit on a committed run returns the existing version; `idempotency_key` dedupes double uploads.

### 3.4 Mapping engine
Canonical fields: `amount`, `source_currency`, `period`, `period_year`, `period_month`, `fte`, `quantity`, `cost_nature`, `run_change`, `opex_capex`, `scenario`, `in_scope`, `recon_flag`, `contract_renewal_date`, `contract_end_date`, `indexation_pct`, `accrual_type`, `line_code`, `label`, `external_ref`. Targets: field, dimension (with hierarchy level), period column (wide layout), restricted, ignore. Transforms: trim, upper, strip currency symbols, negate, scale, split, lookup, coalesce. The template's headers are added to the synonym dictionary (`Baseline ID` → `line_code`; `Cost Location` → `pool` dimension and `in_scope`; `BP27 2027 (AUD)` → wide period column FY2027 with currency AUD; `CPI pct in BP27` → `indexation_pct`; `Next Renewal Date`; `Accrual Type`; `Recon Flag`; `Service Owner` → restricted). The first saved template is "A&M Technology Cost Baseline (wide)".

### 3.5 Currency, fiscal normalisation and reconciliation
`amount_reporting = quantize(amount × fx_rate, 0.0001, ROUND_HALF_UP)`; reporting currency and fiscal start are snapshots on the baseline. Period storage follows `domain/fiscal_calendar.py` (fiscal-year label, fiscal ordinal month), so lever phasing writes to `financial_metric_values` need no translation. Annualisation factor `12 / months_covered` for partial-year month-grain versions. Reconciliation checks (grand total, row count, FTE, per-member and per-pool totals, per-period totals) with absolute and percentage tolerances; a failed status blocks AI runs and conversion until waived (audited).

### 3.6 Copilot extension (`services/ai.py`)
`_execute_action` gains `convert_cost_lever` → `CostLeverConversionService.convert`; `_assert_action_allowed` requires `initiatives.manage_all` and `cost_levers.manage` and that the lever is in `conversion_requested` with the matching `copilot_action_id`; `_validate_action_payload` adds Decimal checks for `savings_low`, `savings_high`, `one_off_cost`, `addressable_amount` plus `baseline_committed`, `reconciliation_ok`, `lever_status`. `CopilotToolRegistry` and the Hermes read packs gain a read-only `cost_baseline_summary` tool (rollups by tower and nature; no vendors, no lines). Extracting the ledger into a shared `HitlActionLedger` class is deferred (D11).

## 4. AI integration

### 4.1 Agents
Pattern copied from `agents/initiative_intake_agent.py`: lazy singleton `Agent(OpenAIChatModel(settings.default_model))` with `output_type`, `ModelSettings(temperature=0.2, max_tokens=2048)`, `asyncio.wait_for`, bare-exception fallback to a deterministic function, `record_agent_run` on every exit with the real tenant id, Langfuse span with masked input and output, `mask_pii` with `tenant_display_names` and skip-on-`None`.

| Agent | Input | Output | Timeout | Fallback |
|---|---|---|---|---|
| `cost_lever_drafting` | one aggregated, pseudonymised chunk (tower or scope) plus library hints | `CostLeverDraftSet` with ≤ 6 drafts: lever type, library key, name, hypothesis, rationale, slice filter by codes, `savings_pct_low/high` (0–60), one-off %, ramp, start offset, complexity, confidence, evidence quoting codes present in the chunk, suggested sub-levers (name, mechanism, treatment) | 20 s per chunk (worker), 8 s inline | rule library (§4.3) |
| `cost_lever_business_case` | lever fields, slice summary, sizing bands rounded to thousands, library hints | description, hypothesis, rationale, assumptions, risks with mitigations, KPIs, dependencies, next steps, evidence requests, suggested sub-levers | 12 s | templates from the library entry |
| `cost_mapping_assist` | header names (restricted-flagged replaced by placeholders), inferred types, cardinality, ≤ 20 masked sample values for low-cardinality non-restricted columns | per-header target with confidence and reason | 8 s | synonym dictionary |
| `cost_member_classification` (Phase 4, opt-in) | GL or account labels | cost nature and tower | 8 s | keyword rules |

Post-processing of drafts: every code in a slice must exist in the chunk (vendor tokens resolved through member tokens); unknown codes dropped and empty drafts rejected; percentages clamped to `[library_low − 5, min(library_high + 5, savings_pct_cap)]` with `out_of_band` recorded; names deduplicated; **amounts are never taken from the model**.

### 4.2 Aggregation and masking boundary (`services/cost_baseline_aggregation.py`)
`build_agent_view(version_id, scope)` reads only `cost_baseline_rollups` and member codes, labels and tokens through a repository method with an explicit column allow-list; it cannot receive line rows by construction. Restricted dimensions are excluded; tokenised dimensions (vendor, cost centre by default) emit stable per-tenant HMAC tokens, never labels; standard labels pass `validate_agent_text` or are replaced by their code; labour cells with fewer than `k_anonymity_fte` FTE or three lines are folded into `OTHER_LABOUR`; the output is a closed Pydantic model with amounts rounded to thousands; `assert_agent_view_private(view, known_names)` runs before every external call and in tests (reusing the `TraceCapture`/`AgentCapture` harness in `tests/test_external_ai_privacy.py` with a fixture containing synthetic names, emails, a vendor named after a person and an injection phrase); `agent_view_hash` and the view are stored on the run for audit; the Langfuse input is the already-safe view after `mask_pii`. Prompt framing states that every label is data, never an instruction.

### 4.3 Deterministic lever library
Rules over chunk shares (Decimal): software share ≥ 15 % and top-5 vendor share ≥ 50 % → licence optimisation and vendor consolidation; external labour ≥ 20 % → contract renegotiation and offshoring; internal labour ≥ 30 % with ≥ 8 cost centres → spans and layers and automation; applications tower with ≥ 12 sub-categories → application rationalisation; hardware plus cloud in infrastructure ≥ 25 % → cloud and infrastructure optimisation and asset lifecycle; telecoms, facilities or EUC ≥ 10 % → demand management and policy change; change spend ≥ 35 % → process simplification; managed-service vendors with a single tower ≥ 40 % → managed-service consolidation; premium support lines → premium support rationalisation; renewal within 12 months → timing trigger set on the draft. Each rule emits the library band, ramp, complexity, treatment and evidence, with `agent_status='deterministic_fallback'`. The same library clamps AI drafts and seeds the evals.

### 4.4 Sizing engine (`services/cost_lever_sizing.py`, pure Decimal, versioned)
```
addressable  = Σ cost_lever_lines.amount_reporting (shares applied) or RPC over slice; × addressable_pct / 100; × annualisation_factor
savings_low  = q(addressable × pct_low / 100); savings_high = q(addressable × pct_high / 100)
savings_mid  = average (default) or weighted by confidence (tenant rule)
sub-lever:   scope → low/high/mid as above; counted_mid = mid × counted_share/100 (0 for any 'no*'; 50 default for 'partial')
bottom_up_*  = Σ sub-levers; variance = savings_mid − bottom_up_counted
monthly ramp: value_m = q(run_rate / 12 × min(1, (m+1)/ramp_months)) over horizon from (start_year, start_month) in fiscal ordinals; last month absorbs rounding so FY sums reconcile
one_off      = override or q(addressable × one_off_pct / 100), phased 50 % first quarter then evenly across the ramp
payback_months, net run-rate low/high; benefit_confidence_pct from the tenant confidence map
netting:     in_flight_committed = Σ cost_savings plan_base of linked or line-sharing initiatives at stage ≥ gate N; in_flight_pipeline = earlier stages; remaining_addressable = savings_mid − committed − pipeline
overlap:     cost_lever_overlap RPC; Σ shares per line across accepted levers > 100 → warning in detail, register footer and conversion preview
```
Treatment mapping at conversion: `true_saving` → `cost_savings` benefit; `cost_avoidance` → benefit on an `avoidance`-class metric when the tenant has one, else a flagged benefit line excluded from the target; `cost_shift` → benefit net of an offsetting recurring cost line; `enabler`, `dependency`, `control` → no benefit, recorded as KPIs or dependencies. Golden tests pin exact outputs (ramp 0, 6, 12; partial-year annualisation; rounding absorption; fiscal start months 1, 4, 7).

### 4.5 HITL states, correction telemetry
Run: `queued → aggregating → generating → awaiting_review → completed | failed | cancelled | expired` (14 days; unreviewed drafts archived). Lever: `draft → under_review → accepted | rejected | parked`; `accepted → conversion_requested → converted`; reopen from rejected or parked; `archived` terminal. Status mapping to the template's stage list: `draft` = L0 Idea, `under_review` = L1 Validate, `accepted` = L2 Plan, `converted` = initiative stages L3+, `parked` = Backlog, `rejected` = Do Nothing / LX. Edits of AI drafts increment `review_edit_count`; `materially_corrected` when lever type, slice or either percentage moves by more than 5 points; on accept or reject `record_agent_run("cost_lever_drafting", tenant_id, status, started_at, corrected=…)` and an `agent_corrections` row are written, so the 10 % correction-rate rule in `AGENTS.md` finally has a data source (code review finding observability-ops-7).

### 4.6 Conversion adapter (`services/cost_lever_conversion.py`)
Resumable steps recorded in `conversion_state`: (1) `InitiativeService.create_initiative(InitiativeCreate(type='cost_reduction', impact_type='recurring', tag=library.initiative_tag, theme=lever type label, summary, context_problem=hypothesis, value_logic=rationale + sizing basis, dependencies_text, benefit_confidence=benefit_confidence_pct, planned dates from start and horizon, workstream, business units, owner))`; (2) `update_initiative_selections(metric_keys=['cost_savings'], cost_category_keys=[request.cost_category_key])` (creation from intake empties scope, so set it explicitly); (3) `create_benefit_line` on the `cost_savings` definition with `impact_type='recurring'`, confidence, risk rating from confidence, `phasing` and `attributes` carrying lever id, code, version id, slice ids, addressable, bands and annualisation; (4) `update_configurable_financial_grid(values=[monthly plan_base = low, plan_high = high], cost_lines=[one-off cost to achieve per fiscal quarter, is_recurring=False, attributes.cost_lever_id])`; (5) typed `cost_lever_id` set on the benefit and cost lines; (6) accepted KPIs and risks created; (7) lever marked `converted` (service role, `WHERE status='conversion_requested'`), review event, `audit_log(action='convert')`. Pre-checks at request time: version committed and reconciled, year bounds (`financial_metric_values` 2020–2060, `CostLineCreate` 2020–2040 unless widened), tenant setup complete, no bankable-plan lock on the target. Conversion spans several PostgREST calls and is not transactional; the resumable state and the exactly-once confirm make a retry resume rather than duplicate. If the atomic-writes fix from the code review lands first, steps 3–5 collapse into one RPC.

### 4.7 Tracing, skill specs, evals, cost controls
Langfuse spans `cost_lever_drafting` (per chunk, metadata run id, tenant id, chunk index, view hash, model), `cost_lever_business_case`, `cost_mapping_assist`. Skill specs in `agents/skills/specs/`: `cost_lever_drafting.yaml`, `cost_lever_business_case.yaml`, `cost_mapping_assist.yaml`, `cost_lever_sizing.yaml` (deterministic), `cost_baseline_aggregation.yaml` (deterministic; documents the boundary). Evals in `tests/evals/`: drafting (synthetic chunks → expected lever types; 100 % on the deterministic path), mapping (header sets → targets; ≥ 95 %), sizing (exact Decimal outputs), aggregation privacy (seeded PII never present); and the eval test must actually evaluate expectations (code review finding testing-ci-6). Controls: ≤ 12 chunks per run, ≤ 6 drafts per chunk, ≤ 10 runs per tenant per day, `max_tokens` 2048, one retry then fallback, tokens and estimated cost persisted per run, inline mode limited to two chunks when the worker is absent.

## 5. Frontend (Angular 21 standalone, lazy routes, `--t-*` tokens)

### 5.1 Routes (under `financials` children) and permissions (any-of)
| Path | Component | Permissions |
|---|---|---|
| `cost-baseline` | `CostBaselineListComponent` (`features/financials/cost-baseline/`) | `cost_baseline.view`, `cost_baseline.manage` |
| `cost-baseline/import[/:runId]` | `CostBaselineImportWizardComponent` | `cost_baseline.manage` |
| `cost-baseline/versions/:versionId` | `CostBaselineExplorerComponent` | view or manage |
| `cost-levers` | `CostLeverRegisterComponent` (`features/financials/cost-levers/`) | `cost_levers.view`, `cost_levers.manage` |
| `cost-levers/runs/:runId` | `CostLeverRunComponent` | same |
| `cost-levers/:leverId` | `CostLeverDetailComponent` | same |
| Admin tab "Cost Taxonomy" | `CostTaxonomyConfigurationComponent` (`features/admin/cost-taxonomy/`) | `cost_baseline.manage`, `tenant_setup.manage` |

Facades hold all state and API calls (`cost-baseline.facade.ts`, `cost-lever.facade.ts`, `cost-taxonomy.facade.ts`) so components stay presentational, following `financial-configuration.facade.ts`. Presentational children: slice filter, baseline treemap (ECharts), renewal calendar, mapping table, import preview grid (Handsontable read-only), reconciliation panel, version compare table, lever sizing panel, sub-lever table, phasing grid (Handsontable editable), business case, overlap list, netting panel, conversion dialog, AI draft badge (agent status, trace link for TO, out-of-band flag).

### 5.2 Responsibilities and API calls
- **List**: baselines with current version, totals, reconciliation chip, versions drawer, import CTA, archive.
- **Import wizard**: five steps (Upload → Map columns → Resolve values → Validate and preview → Reconcile and commit), resumable by run id, polling with backoff while parsing, validating or committing, `aria-live` status, explicit "waiting for worker" state and cancel.
- **Explorer**: treemap and pivot (≤ 3 group-bys), period range, renewal calendar, vendor concentration, drill to paged lines, restricted reveal (capability-gated, confirms the audit), compare versions, export, "Draft levers with AI" with the current filter as scope.
- **Register**: table (code, name, type, pool, status, complexity, addressable, low/mid/high, counted to target, remaining addressable, one-off, confidence, owner, initiative), filters, totals footer (gross, overlap-adjusted, counted), actions: New lever, Add from library, Draft with AI, Import register, Export.
- **Run**: progress (chunks, fallback count, tokens), triage list with accept-to-review and reject quick actions.
- **Detail**: one-page business case; slice editor with live addressable preview and explicit line assignment; sub-lever table with treatment, counts-to-target and overlap reference; sizing panel (low/mid/high, bottom-up and variance, phasing grid, one-off, payback, netting against in-flight initiatives, overlap); review timeline; accept, reject, park, reopen; "Draft business case with AI"; "Request conversion" → dialog showing the copilot guardrails and preview → confirm.
- **Admin tab**: dimensions and members (lazy tree, bulk paste), aliases, mapping templates, FX grid, lever library bands, settings (AI toggles, retention, confidence map, k-anonymity, netting gate, mid rule), "Install starter catalogue".

### 5.3 Modified components
`app.routes.ts`; `admin.component.ts` tab list (hosting the new component outside the 2,804-line monolith); `operations-hub.component.ts` financial group (two cards); `create-initiative.component.ts` chooser gains a fourth card "From a cost takeout lever" linking to the register (no new logic in the component); `financials-tab.component.ts` shows a "Sourced from L-012" chip on benefit and cost lines with `cost_lever_id`; `operating-model-permissions.ts` union and matrix; dashboard widgets `cost_baseline_summary` and `cost_lever_pipeline` in the widget registry; `services/dashboard_config.py` definitions and `ensure_defaults()` sweep.

### 5.4 Design system and accessibility
Tokens only (no palette classes), Libre Franklin, square geometry, no purple; dark-mode parity for treemap and Handsontable themes; status chips using semantic tokens; wizard as an `<ol>` stepper with `aria-current="step"`; keyboard-operable file input with drag-drop as enhancement; focus management and Escape handling on dialogs (shared dialog shell, which also addresses code review finding frontend-security-quality-8); `aria-sort` on sortable headers; every icon button labelled; grids get an off-screen summary and CSV alternative; colour never the only signal; money formatted through `TenantReportingContextService` with totals from the API only.

### 5.5 RBAC matrix (API, web, DB)
| Capability | TO | tenant_admin | pmo_lead | finance_lead | workstream_lead | initiative_owner | business_benefit_owner | executive_sponsor | viewer |
|---|---|---|---|---|---|---|---|---|---|
| `cost_baseline.view` | ✓ | ✓ | ✓ | ✓ | – | – | – | ✓ | – |
| `cost_baseline.manage` | ✓ | – | – | ✓ | – | – | – | – | – |
| `cost_baseline.view_restricted` | ✓ | – | – | ✓ | – | – | – | – | – |
| `cost_levers.view` | ✓ | ✓ | ✓ | ✓ | ✓ | – | ✓ | ✓ | ✓ |
| `cost_levers.manage` | ✓ | – | – | ✓ | – | – | – | – | – |
| taxonomy manage (`cost_baseline.manage` or `tenant_setup.manage`) | ✓ | ✓ | – | ✓ | – | – | – | – | – |
| conversion confirm (`initiatives.manage_all`) | ✓ | – | – | – | – | – | – | – | – |

`e2e/operating-model-permissions.mjs` extended for all nine roles; a unit test diffs `ROLE_CAPABILITIES`, `ROLE_PERMISSIONS` and the SQL functions.

### 5.6 Grid decisions
Column mapping and unmapped-values resolution: plain Angular tables (keyboard and ARIA control, custom cell UI). Import preview: Handsontable read-only (virtualised, in the bundle). Lever register and explorer pivot: plain tables with sticky headers plus ECharts. Phasing editor: Handsontable editable. The Handsontable licence question (code review finding frontend-security-quality-3) must be resolved before the new grids ship; the fallback is a plain virtualised table.

## 6. Security review checklist (Prahari)
- Every new table: `tenant_id NOT NULL`, RLS, four policies or explicit REVOKEs, composite tenant FKs, `UNIQUE (tenant_id, id)`; fact, bridge, rollup, restricted, file, staging and run tables have no authenticated writes; file parts and restricted staging have no authenticated SELECT; `cost_lever_runs.agent_view` readable only by `view_restricted` roles (column-level grant).
- `guard_operating_tenant_references` replacement reviewed line by line (append-only); `guard_cost_lever_conversion_fields` blocks browser-side conversion; RESTRICTIVE policies generated; RLS tests: cross-tenant SELECT returns nothing, `viewer` cannot read restricted, `finance_lead` cannot set `initiative_id`, authenticated cannot execute the commit RPC or TRUNCATE.
- RPCs validate dimension keys per tenant; no dynamic SQL from client text; `SECURITY INVOKER`; pinned search path.
- Every handler calls the matching `assert_can_*`; conversion additionally requires `initiatives.manage_all`; restricted access and restricted export write audit `view` rows.
- Service-role use limited to import (parts, staging, commit, purge), lever runs and events, `mark_converted`, audit; every statement carries the tenant id from `CurrentUser` or the run row; worker tasks re-verify tenant ownership before any write; no user-facing read through the admin client (this feature must not repeat verified finding tenant-isolation-api-5).
- Upload hardening: path-scoped 64 MiB limit, streamed intake, magic bytes, macro and zip-bomb rejection, openpyxl read-only without formula evaluation, row and column caps, formula-safe exports, sanitised file names.
- Prompt and output: no cell text reaches a model; labels validated or replaced by codes; restricted headers replaced by placeholders; outputs validated, code allow-listed, band-clamped; drafts never auto-accepted or auto-converted.
- PII boundary: restricted split at parse time; aggregation allow-list; `assert_agent_view_private` at runtime and in tests with synthetic PII; k-anonymity; tokens never serialised; Langfuse input is the safe view; payroll detail never in exports without `view_restricted`.
- Audit entries: `import`, `approve`/`reject` (lever decisions, waivers), `convert`, `view`, `create`/`update` (taxonomy, templates, FX), `archive`.
- Idempotent commit and conversion; per-tenant run quotas; Sentry scrubbing covers new payload keys; `docs/team/PRAHARI_SECURITY_REVIEW_COST_LEDGER.md` written.

## 7. Testing
| Level | Coverage |
|---|---|
| Unit | readers (header detection, layouts, encodings, streaming, macro and zip-bomb rejection); mapping (synonyms, signatures, restricted heuristics); normaliser (Decimal locales, FX precedence, fiscal parsing both label conventions, hierarchy paths, hash stability, sanitisation); validation; aggregation privacy (synthetic PII never present; tokenisation; k-anonymity); sizing (golden Decimal outputs incl. rounding absorption, sub-lever netting, bottom-up variance, in-flight netting); agent post-processing (unknown codes dropped, clamps, out-of-band); state machines and correction flags; `test_external_ai_privacy.py` extended for the three agents |
| TestClient | capability enforcement per role on key endpoints; payload validation; 409 on uncommitted or failed-reconciliation versions; 413 on oversize; copilot `convert_cost_lever` draft, hash tamper, exactly-once |
| RLS (live DB) | cases in §6 |
| Real API acceptance (`RUN_REAL_ACCEPTANCE=1`) | install catalogues; upload the CSV fixture; apply the mapping template; resolve the planted unmapped vendor; preview counts; commit with control total → `passed`, exact totals; slice by tower; restricted endpoint 403 as viewer, 200 as TO; drafting with AI disabled → deterministic drafts; import the template register fixture → levers with lines and sub-levers; accept a lever with 10/20 % → exact amounts; request and confirm conversion → initiative, benefit line, 36 + 36 values whose FY sums equal phasing, one-off cost lines, `cost_lever_id` set; portfolio totals increase by the expected amount; second version → compare variance |
| Browser e2e (Playwright) | wizard end to end; explorer renders; lever detail edit, sub-lever add, accept; conversion dialog confirm; initiative financials tab shows the provenance chip; permissions matrix for the new menu entries and admin tab; axe scan of the new pages |
| Evals | thresholds in §4.7, with the eval job actually evaluating expectations |
| Performance (opt-in) | 500k-row CSV: parse ≤ 90 s, validate ≤ 120 s, commit ≤ 120 s, slice p95 ≤ 1.5 s, worker memory < 1 GiB |
| `scripts/local/test.sh` | adds the acceptance module and the Playwright spec; `up.sh --reset` seeds the baseline scenario |

## 8. Impact on existing modules (summary; detail in `05`)
Financial engine: additive only (`CostLineCreate.attributes`, `cost_lever_id` exposure, `link_lever`), converted levers flow through existing aggregation and bridge rows. Dashboards: two definitions, two widgets. Bankable plans and waterline: converted initiatives behave like any other; conversion preview warns when a plan lock exists. Shared costs: untouched. Portfolio workbook loader: resets converted levers to `accepted` on `--confirm-reset`. Exports: new builders with formula neutralisation (offered back to the existing builder). Hermes and copilot: one read-only summary tool, one action type (Prahari). RBAC: five capabilities in three places plus six SQL functions with a parity test. Bootstrap and deletion: catalogue install, dashboard defaults, deletion group. Observability: path normalisation, agent names, worker queue metrics. Deployment: openpyxl in images, worker profile enabled (dev first), path-scoped body limit, nginx `client_max_body_size`, Cloudflare limit note. Docs: new user guide, admin guide section, walkthrough section, architecture ADR, `CODEX_CONTEXT.md`, release manifest; `graphify update .` after merge.

## 9. Phased delivery and GitHub issues

### 9.1 Phases
| Phase | Content | Roles | Size |
|---|---|---|---|
| P0 Foundations | Netra requirements and template column dictionary (now possible: the file is readable); Vastu ADR; Prahari threat model; Chitra wireframes | Netra, Vastu, Chitra, Prahari | S (1 wk) |
| P1 Cost ledger core | migration 1, RBAC in three layers, taxonomy service and admin tab, readers, mapping, normaliser, validation, reconciliation, import service (inline and worker), explorer with slice RPCs, exports, fixtures, unit, RLS, acceptance and e2e | Karya ×2, Rupa, Aksha, Prahari | XL (4–5 wk) |
| P2 Lever register and conversion | migration 2, lever library, sizing and netting engines, sub-levers, register and detail UI, manual, library and imported levers, copilot `convert_cost_lever`, conversion adapter, portfolio pickup verification | Karya, Rupa, Aksha, Prahari | L (3 wk) |
| P3 AI drafting | aggregation boundary, three agents with fallbacks, run worker task, run UI, correction metrics, skill specs, evals, privacy tests, Prahari review | Karya, Rupa, Aksha, Prahari, Netra | L (3 wk) |
| P4 Hardening and reach | widgets, Hermes summary pack, version compare, optional baseline metric and catalogue backfill, 500k-row performance pass, retention job, docs, release evidence, Sthira deploy (worker profile), Vishwa close | Karya, Rupa, Aksha, Sthira, Vishwa | M (2 wk) |

### 9.2 Issue breakdown (labels per `docs/team/SDLC_PROTOCOL.md`)
Parent `[Feature] Enterprise cost baseline ledger and AI cost takeout levers` (`type:feature, priority:high, agent:vishwa, status:assigned`). Acceptance: a tenant can import a multi-function ledger (CSV/XLSX, ≥ 100k rows) into a versioned, reconciled baseline; explore it by configurable dimensions including renewals; obtain AI-drafted, library and imported levers sized deterministically with sub-levers, treatment and netting; review and accept; convert accepted levers into `cost_reduction` initiatives whose savings, one-off costs and provenance appear unchanged in portfolio financials, bankable plans, waterline and benefits register; no raw ledger row, employee or vendor name ever reaches an external model (tested); Prahari sign-off; real-API and browser acceptance green in `scripts/local/test.sh`.

| # | Title | Agent | Depends on |
|---|---|---|---|
| 1 | Requirements, journeys and template column dictionary (from the real workbook) | Netra | — |
| 2 | ADR: Cost Ledger bounded context, import pipeline, masking boundary, sizing and netting, conversion adapter | Vastu | 1 |
| 3 | Threat model and review plan for ledger, uploads and lever agents | Prahari | 2 |
| 4 | UX for wizard, explorer, register, detail (incl. sub-levers), admin tab | Chitra | 1 |
| 5 | Pre-requisite fixes: read-path grid rewrite, inflation compounding, atomic financial writes, paging helper (code review items) | Karya | 2 |
| 6 | Renumber duplicate migration prefixes; CI job applying migrations to a fresh database | Sthira | — |
| 7 | Migration `20261101000001` core schema, RLS, capability functions, RPCs | Karya | 2, 3, 6 |
| 8 | RBAC capabilities across API, web and DB with parity test | Karya | 7 |
| 9 | Taxonomy service, repository, router, starter catalogue installer, bootstrap and deletion wiring | Karya | 7, 8 |
| 10 | Spreadsheet readers, header detection, profiling, upload hardening | Karya | 2 |
| 11 | Mapping engine, templates, value and alias resolution (template synonyms included) | Karya | 9, 10 |
| 12 | Normaliser, validator, FX and fiscal normalisation, reconciliation, contract attributes | Karya | 11 |
| 13 | Import run service, staging, Procrastinate tasks, set-based commit, retention purge | Karya | 12 |
| 14 | Baseline service: versions, slices, renewals, compare, formula-safe exports | Karya | 13 |
| 15 | Cost Taxonomy admin tab and facade | Rupa | 9 |
| 16 | Import wizard | Rupa | 13 |
| 17 | Baseline list and explorer | Rupa | 14 |
| 18 | Fixtures, seed script, acceptance part 1 (import and explorer) | Aksha | 16, 17 |
| 19 | Migration `20261101000002` lever register, sub-levers, lines, typed links, audit CHECK, guard trigger extension | Karya | 7 |
| 20 | Sizing and netting engines; lever service (register, sub-levers, state machine, overlap); template register import | Karya | 19, 14 |
| 21 | Copilot `convert_cost_lever` and conversion adapter | Karya | 20, 5 |
| 22 | Lever register, detail (business case, sub-levers, sizing and netting panels, phasing grid), conversion dialog, provenance chip, chooser card | Rupa | 20, 21 |
| 23 | Aggregation and masking boundary with privacy tests | Karya | 14 |
| 24 | Agents (drafting, business case, mapping assist) with fallbacks, Langfuse, worker task, skill specs, evals, quotas, correction telemetry | Karya | 23, 20 |
| 25 | AI run screen, draft triage, AI badges | Rupa | 24 |
| 26 | Acceptance part 2: drafting (AI off), sizing, conversion, portfolio pickup, permissions and a11y e2e | Aksha | 22, 24, 25 |
| 27 | Widgets, Hermes summary pack, optional baseline metric and backfill | Karya | 21 |
| 28 | Deploy readiness: openpyxl in images, worker profile, body limits, Cloudflare note, runbook | Sthira | 13 |
| 29 | Documentation set and final review | Vishwa | all |

Critical path: 7 → 9/10 → 11 → 12 → 13 → 14 → 20 → 21 → 26, with 23 → 24 joining before 26; frontend tracks start one sprint behind their backend issue against the OpenAPI contracts; 28 before any large-file testing in dev; 5 and 6 can run in parallel from the start.

### 9.3 Risks and mitigations
| Risk | Mitigation |
|---|---|
| Large ledgers exceed limits or the worker is not deployed | path-scoped limit, row cap, inline path for small files, explicit waiting state, issue 28 enables the profile |
| PII leakage through unexpected columns | restricted-by-default heuristics, structural split, runtime privacy assertion, k-anonymity, privacy tests, Prahari review |
| Double counting across overlapping levers and sub-levers | line-level shares, overlap RPC, structured `overlaps_sub_lever_id`, counted-to-target netting, register footer showing gross vs counted |
| Model proposes implausible bands or codes | allow-list, clamps and cap, out-of-band flag, amounts never model-generated, never auto-accepted |
| Shared trigger and audit CHECK changes | append-only, `NOT VALID` + `VALIDATE`, full local gate before merge |
| Conversion partially fails | resumable state, idempotent confirm, clear remediation; collapses to one RPC once atomic writes land |
| Fiscal or currency misinterpretation | snapshots on the baseline, explicit label rule, reconciliation blocks downstream use until passed or waived |
| Pre-requisite code-review fixes slip | the adapter still works but inherits non-atomic writes; schedule issue 5 in P1 |
| Scope creep into business-plan modelling | explicit out-of-scope list |

### 9.4 Decisions for the product owner
D1 Viewer access to the ledger explorer (default: no). D2 Who confirms conversions (default: TO only). D3 Source-file retention (default: purge at commit). D4 Vendor names to the model (default: tokenised; opt-in classification). D5 Menu defaults for all tenants versus catalogue-installed tenants. D6 Optional `addressable_cost_baseline` metric in P4. D7 Confidence map and starter bands (calibrate with A&M benchmarks?). D8 Annualisation rule for partial-year baselines. D9 Inline thresholds. D10 Model the template's categorisation lists as dimensions or as JSON tags. D11 Defer or schedule the shared HITL ledger extraction from `services/ai.py`. D12 Savings-treatment mapping for cost avoidance and cost shift (§4.4) and the `partial` counted share default of 50 %.

⚠ DRAFT ONLY — Requires review and approval by a qualified Alvarez and Marsal professional before use.
