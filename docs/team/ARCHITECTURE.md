# Transmuter — System Architecture
**Owner**: Vastu (Chief Architect) | **Status**: Living Document | **Last Updated**: 2026-08-09

---

## System Overview

```
Angular 21 SPA
    ↕ HTTPS / REST
FastAPI 0.115+ (Python 3.12; router → service → repository)
    ↕ supabase-py (request JWT by default; narrowly scoped service role)
Self-hosted Supabase (PostgreSQL 15 + shared Auth + RLS)
    ├── transmuter_dev schema (development)
    └── transmuter schema (production)
    ↕ HTTP
OpenRouter LLM Gateway → Claude Sonnet 4.6 (default)
    ↕
Langfuse (trace + eval + prompt versioning)

Background: Procrastinate (async job queue over PostgreSQL)
```

---

## ADR-001: Supabase as primary database + auth
**Status**: Accepted, deployment topology amended | **Date**: 2026-04-30 | **Amended**: 2026-08-09

**Context**: The platform needs PostgreSQL with built-in identity and row-level
security. Hosted Supabase was the initial target; the current primary runtime is
self-hosted Supabase on Hostinger, with the cloud project retained only as a
fallback/demo target.

**Decision**: PostgreSQL 15+ and Supabase Auth remain the data and identity
platform. Development and production share one Auth directory but use separate
`transmuter_dev` and `transmuter` schemas. Normal tenant requests use a
request-JWT-scoped client. Service-role access is limited to explicitly reviewed
server-side operations such as onboarding, platform administration, Auth
coordination, connector callbacks, and services that reapply tenant and role
scope before every query.

**Consequences**:
- ✅ Request-JWT tenant paths retain a database enforcement layer in addition to API scope
- ✅ Environment data is separated by PostgreSQL schema and scoped authorization metadata
- ⚠️ Shared Auth means credentials and sessions are not environment-isolated
- ⚠️ Service-role paths bypass RLS and therefore require explicit tenant scope, API authorization, and Prahari review

---

## ADR-002: Auth architecture — JWT claims + RLS pattern
**Status**: Accepted | **Date**: 2026-04-30 | **Addresses**: Issue #25

### JWT Claims Structure
```json
{
  "sub": "<user_uuid>",
  "email": "<user_email>",
  "app_metadata": {
    "transmuter_authorization_transmuter_dev": {
      "tenant_id": "<org_uuid>",
      "role": "<tenant_role>"
    }
  },
  "exp": <unix_timestamp>,
  "iat": <unix_timestamp>
}
```

Issued by Supabase Auth. Tenant authorization is immutable and schema-scoped in
`app_metadata`: development uses
`transmuter_authorization_transmuter_dev`, while production uses
`transmuter_authorization_transmuter`. Authorization in `user_metadata` or in
legacy top-level `tenant_id`/`role` metadata is rejected. The API verifies the
Supabase token, reloads the canonical active `users` row, and requires exact
subject, tenant, and role parity. Platform administrators use separately
validated platform metadata and the configured email allowlist.

### RLS Policy Template (tenant-owned child tables)
```sql
-- Enable RLS
ALTER TABLE <table> ENABLE ROW LEVEL SECURITY;

-- SELECT: any authenticated user in the same tenant
CREATE POLICY "<table>_select" ON <table>
  FOR SELECT USING (
    tenant_id = current_tenant_id()
  );

-- INSERT: tenant_id auto-set from JWT (user cannot supply a different value)
CREATE POLICY "<table>_insert" ON <table>
  FOR INSERT WITH CHECK (
    tenant_id = current_tenant_id()
  );

-- UPDATE/DELETE: own tenant only
CREATE POLICY "<table>_update" ON <table>
  FOR UPDATE USING (
    tenant_id = current_tenant_id()
  );

CREATE POLICY "<table>_delete" ON <table>
  FOR DELETE USING (
    tenant_id = current_tenant_id()
  );
```

For capability-restricted tables (e.g., governance configuration and gate decisions):
```sql
CREATE POLICY "gate_decisions_governance" ON gate_submissions
  FOR UPDATE USING (
    tenant_id = (auth.jwt() ->> 'tenant_id')::uuid
    AND current_user_role() IN ('transformation_office', 'tenant_admin', 'pmo_lead')
  );
```

### FastAPI Dependency Design
```python
# apps/api/app/core/auth.py

async def get_current_user(credentials: HTTPAuthorizationCredentials) -> CurrentUser:
    payload = decode_token(credentials.credentials)
    return CurrentUser(id=payload.sub, tenant_id=payload.tenant_id, role=payload.role)

def require_capability(capability: str):
    async def _check(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not has_capability(user.role, capability):
            raise HTTPException(403, "Insufficient role")
        return user
    return _check

# Usage:
# @router.post("/gates/{id}/decide", dependencies=[Depends(require_capability("governance.manage"))])
```

**Consequences**:
- ✅ Tenant requests are checked at UI affordance, API dependency/service scope, and RLS
- ✅ `tenant_id` cannot be trusted from a request body; canonical identity supplies it
- ⚠️ Prahari must verify RLS policies before every schema migration merge

---

## ADR-003: DB schema design — conventions + key decisions
**Status**: Accepted | **Date**: 2026-04-30 | **Addresses**: Issue #28

### Primary Keys
UUID v4 (`gen_random_uuid()`) — not ULID. Reason: native Supabase/PostgreSQL support, no extra extension needed.

### Monetary Values
`NUMERIC(15,4)` in PostgreSQL. Decimal in Python. String in JSON.

```sql
revenue_uplift_base    NUMERIC(15,4) NOT NULL DEFAULT 0,
revenue_uplift_actual  NUMERIC(15,4),   -- null until entered
```

### Soft Deletes
Initiatives: `archived_at TIMESTAMPTZ` (non-destructive; excluded from default queries by `WHERE archived_at IS NULL`).
Milestones/Risks/KPIs: hard delete (no soft delete) — simpler, these are managed within an initiative.

### Timestamps
All timestamps in UTC, stored as `TIMESTAMPTZ`. Application never assumes local timezone.

### tenant_id Enforcement
Every tenant-owned child table uses
`tenant_id UUID NOT NULL REFERENCES organizations(id)`. `organizations` is the
aggregate root and does not carry a self-referencing `tenant_id`;
`platform_billing_price_config` is platform-global configuration represented by
the reserved platform pseudo-tenant.
Every INSERT policy uses `current_tenant_id()` (user cannot supply a different
tenant). Role-sensitive policies use `current_user_role()` or a named capability
helper. Both resolve the environment-specific immutable authorization scope.

### Indexes (standard per-table pattern)
```sql
CREATE INDEX <table>_tenant_idx ON <table>(tenant_id);
CREATE INDEX <table>_tenant_created_idx ON <table>(tenant_id, created_at DESC);
-- Additional compound indexes per query pattern (added when endpoints are implemented)
```

### Audit Log
Append-only `audit_log` during ordinary tenant operation. The one intentional
exception is platform-admin complete tenant deletion: deleting the organization
aggregate root atomically cascades all tenant-owned transactional, master, and
audit data after a preview and exact-name confirmation. Supabase Auth cleanup is
reported separately because it cannot share the PostgreSQL transaction.
```sql
CREATE TABLE audit_log (
  id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id    UUID NOT NULL,
  user_id      UUID NOT NULL,
  entity_type  TEXT NOT NULL,
  entity_id    UUID NOT NULL,
  action       TEXT NOT NULL CHECK (action IN ('create','update','delete','archive','submit')),
  before_data  JSONB,
  after_data   JSONB,
  ip_address   TEXT,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX audit_log_entity_idx ON audit_log(tenant_id, entity_type, entity_id, created_at DESC);
```

### Pressure Score Storage
Stored on the entity row itself:
```sql
pressure_score      NUMERIC(4,1),   -- total, for display and sorting
pressure_sub        JSONB,          -- {blast_radius: 1.2, slack_penalty: 0.8, ...}
pressure_updated_at TIMESTAMPTZ,    -- when last recalculated
```

---

## ADR-004: Agent framework — PydanticAI + config-driven domain packs
**Status**: Accepted | **Date**: 2026-04-30

**Decision**: The domain pack at `domain_packs/transmuter/pack.yaml` supplies
Transmuter context. The shipped built-in runtime lives in the API service layer
behind `/ai/chat`; PydanticAI/OpenRouter calls are optional, traced, masked, and
must degrade safely. An optional Hermes runtime may orchestrate only allowlisted,
PII-safe read packs through the private tool broker. All writes stay on the
built-in draft-and-explicit-confirmation path.

**Consequences**:
- ✅ Core platform work remains available if an LLM or Hermes is unavailable
- ✅ Agent writes require a tenant/user-bound draft and explicit HITL confirmation
- ⚠️ Auth, PII masking, tool allowlists, and external runtime changes require Prahari review

---

## ADR-005: Angular frontend — standalone components, lazy routes, CSS variables
**Status**: Accepted | **Date**: 2026-04-30

**Decision**: Angular 21 with standalone components (no NgModules). All routes lazy-loaded. Design tokens via CSS variables (not Tailwind hardcoded classes). Dark theme via `.dark` class on `<html>`.

**Consequences**:
- ✅ Smaller initial bundle (all routes except app shell are lazy)
- ✅ CSS variables enable runtime theme switching without rebuild
- ⚠️ Never use hardcoded hex colours in component styles — always reference `var(--t-*)`

---

## ADR-006: Supabase migrations — canonical directory
**Status**: Accepted | **Date**: 2026-06-12

**Decision**: `supabase/migrations/` is the canonical source of truth for Transmuter database migrations. New migrations must be added there. `infra/supabase/migrations/` is a legacy/deployment subset and must not receive new migration work unless explicitly needed by an infra migration flow.

**Consequences**:
- ✅ Product schema history lives in one complete migration tree.
- ✅ CI checks that any migration duplicated in the legacy infra tree matches the canonical copy.
- ⚠️ The legacy infra subset should be retired once deployment tooling no longer references it.
- ⚠️ Destructive migrations must state rollback category: reversible, forward-fix-only, or requires-backup.

---

## Technical Debt Register

| ID | Description | Priority | Owner |
|---|---|---|---|
| TD-01 | mypy strict mode disabled during ramp-up | Medium | Karya |
| TD-02 | Angular lint rules set to warn-only | Low | Rupa |
| TD-03 | Legacy `infra/supabase/migrations/` subset remains during migration-directory cleanup | Medium | Sthira |
| TD-04 | Pressure score sub-formula B-7 details to confirm with stakeholder | Medium | Karya |
| TD-05 | Documented money-rule exceptions: `subscription_plans.amount_cents` and `platform_billing_price_config.amount_cents` store money as INTEGER minor units because they mirror the Stripe API contract; convert at the service boundary only. Monetary values inside `phasing` / `snapshot` / `requested_snapshot` JSONB (benefit/cost lines, bankable plans, target locks, gate submissions) rely on application-side Decimal discipline — never parse them as float | Low | Vastu |
| TD-06 | Migration replay hygiene: four duplicate version timestamps (20260502000001, 20260612000001, 20260622000001, 20260808000001) and three 12-digit prefixes (202606010002/3/4) break Supabase-CLI replay; the per-file promote flow masks this. Three dev tables (`initiative_intake_workflow_runs`, `meeting_notes_workflow_runs`, `portfolio_rag_documents`) exist with no canonical migration | Medium | Sthira |

---

## Changelog

### 2026-04-30 — Initial architecture document
- ADR-001: Supabase auth + database
- ADR-002: JWT claims + RLS policy pattern (resolves issue #25)
- ADR-003: DB schema conventions (resolves issue #28)
- ADR-004: Agent framework design
- ADR-005: Angular frontend architecture

### 2026-06-12 — Migration ownership update
- ADR-006: `supabase/migrations/` is canonical for database migrations.
- Added CI drift check for migrations duplicated under `infra/supabase/migrations/`.

### 2026-08-09 — Source-derived architecture refresh
- Corrected the primary self-hosted Supabase topology and environment schemas.
- Replaced obsolete `user_metadata` authorization with immutable schema-scoped
  `app_metadata` and canonical-user parity.
- Documented reviewed service-role exceptions and complete-tenant deletion.
- Aligned the AI ADR with the built-in runtime and optional Hermes read broker.
- Added the complete feature trace in
  `docs/user-guides/transmuter-platform-design-guide.md`.
