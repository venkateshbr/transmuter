# Security Review — Transmuter

Review date: 2026-10-18 (verification completed 2026-11-21) · Branch `main` at `905c714` · Static review only; no environment was run and no exploit was executed.

**Method.** Six security dimensions (AI and agent governance; authentication, JWT and RBAC; database RLS and schema; tenant isolation in the API; billing and integrations; secrets, configuration and deployment) plus the security items from the file-import, frontend and observability dimensions were reviewed by independent agents reading the code. Every finding was then handed to adversarial verifiers whose default stance was to refute it (one verifier for medium and below; two, with a correctness lens and a reachability lens, for high and critical). **Verification stopped part-way because of a spend limit**: 37 of the 61 security-relevant findings were verified, 24 were not. Unverified findings are listed with their original severity and marked as such; treat them as credible leads from a careful reader, not as confirmed defects.

**Severity legend.** Critical: cross-tenant data exposure, auth bypass or money corruption at scale. High: exploitable by an authenticated user or silent financial misstatement. Medium: user-visible defect or clear rule violation. Low: hygiene. Where a verifier corrected a severity, the table shows `original → verified`.

Companion: `02_code_review.md` for correctness, performance and quality findings.

---

## 1. Executive summary

Transmuter's security architecture is strong where it was designed deliberately: every one of the 84 tables has RLS, identity is bound to the canonical `users` row rather than to token claims, composite tenant foreign keys and tenant-reference triggers guard most child tables, the Stripe webhook is correctly signed, Microsoft OAuth is unusually thorough (PKCE, nonce, full id-token validation, encrypted tokens), and AI writes go through a well-engineered human-in-the-loop ledger with payload hashing and exactly-once execution.

The verified problems cluster in four places:

1. **Privilege boundaries inside a tenant.** A `tenant_admin` (any `users.manage` holder) can promote themselves to `transformation_office` (verified high). People-directory reads run on the service-role client with no capability gate (verified, medium). Database read policies are tenant-wide while the API hides records by role, so owner- and workstream-scoped users can read every initiative, benefit line and meeting transcript in their tenant directly through PostgREST (verified, medium). Stage-gate governance is enforced only in Python (verified, medium).
2. **Service-role client on user-facing paths**, against the project's own rule, in people, admin, dashboard-config, financial-settings, AI ledger and Hermes paths (verified). One of those paths lets a tenant admin overwrite another tenant's gate-criteria row by supplying its id (verified, medium after reachability review).
3. **Availability and abuse controls.** The authentication rate limiter keys on the reverse-proxy address in production, so ten requests a minute from anyone lock every tenant out of login (verified high). LLM endpoints have no token, spend or rate limits (verified medium). Workbook uploads have no decompressed-size, row or part limits (verified high).
4. **AI data boundary.** Raw meeting transcripts and display names are shipped to Langfuse by the deterministic meeting-notes skills (verified, medium); PII masking covers only full display names, emails and phones (verified medium); the Hermes context-encryption key falls back to the bearer token Hermes itself holds (verified medium).

Among the **unverified** leads, the most serious by original severity are in billing: pending-organisation reuse that could provision an attacker as admin into another tenant's organisation (critical), unauthenticated checkout-completion replays that re-elevate the original admin (high), and a billing-portal lookup that trusts tenant-writable settings for the Stripe customer id (high). Also unverified: published Postgres ports on the Supabase host compose file (high), tokens in `localStorage` with no CSP on the SPA host (high), and `/metrics` exposed publicly with tenant identifiers (medium). These should be verified first.

## 2. Verified findings (37)

### 2.1 High

| ID | Severity | Finding | Location | Fix |
|---|---|---|---|---|
| auth-jwt-rbac-1 | **high** (confirmed, both lenses) | `users.manage` holders can set any role, including their own, to `transformation_office`; `PUT /users/{id}`, `POST /users`, temporary-password and invite paths have no role ceiling and no self-change guard | `apps/api/app/services/people.py:69`, `routers/people.py:49-67,100-137` | Reject target roles whose capability set is not a subset of the caller's; forbid changing one's own role or status; restrict credential resets on higher-privileged accounts |
| auth-jwt-rbac-3 | **high** (confirmed, both lenses) | Auth rate limiter keys on `request.client.host`; behind the web nginx container, uvicorn trusts no forwarded headers, so all users share one bucket of 10 attempts per minute | `apps/api/app/main.py:88`, `apps/api/Dockerfile.prod:24` | Run uvicorn with `--proxy-headers --forwarded-allow-ips` for the nginx hop; key login attempts per account as well as per IP; move limiting to a shared store or the edge. Same defect reported by observability-ops-1 and secrets-config-deploy-1 (unverified duplicates) |
| file-import-export-3 | **high** (confirmed, both lenses) | All three XLSX parsers `ZipFile` → `zf.read` → `ET.fromstring` with no decompressed-size, compression-ratio, part-count, row or shared-string caps; the 10 MB body check relies on `Content-Length` only | `apps/api/app/services/financial_workbook.py:188,343-366`, `initiative_workbook.py:873-877` | Inspect `infolist()` before reading (per-part and total size caps, ratio cap, part count), stream with `iterparse`, cap rows; enforce the body limit on the stream, not the header |

### 2.2 Medium

| ID | Severity | Finding | Location | Fix |
|---|---|---|---|---|
| ai-security-governance-1 | high → **medium** | Meeting-notes skills send the full result (transcript chunks, speaker labels, assignee names) as Langfuse span output; this is an external SaaS | `apps/api/app/agents/meeting_notes_agent.py:181-207` | Send counts and ids only, or mask through `mask_pii` plus participant placeholders before `update_current_span` |
| ai-security-governance-2 | high → **medium** | Hermes `context_ref` Fernet key falls back to `HERMES_TOOL_TOKEN` (which the Hermes container holds) and then `JWT_SECRET`; nothing requires a dedicated secret when the Hermes runtime is enabled | `apps/api/app/services/hermes_context.py:102-111`, `core/config.py:106-125` | Require a dedicated signing secret (≥32 chars, distinct from both) when `transmuter_ai_runtime == hermes_agent`; remove fallbacks; derive with HKDF. Duplicates: tenant-isolation-api-2 (verified), secrets-config-deploy-3 (unverified) |
| ai-security-governance-3 | **medium** (confirmed, executed locally) | `mask_pii` masks only exact display names, emails and phones; first or last names, nicknames and non-user people pass to OpenRouter, Hermes and Langfuse | `apps/api/app/core/pii.py:19-47` | Mask name tokens from display names and attendee lists; add a person-name heuristic with an allowlist; prefer structured aggregates over free text in prompts |
| ai-security-governance-4 | **medium** (confirmed) | No `max_tokens`, `usage_limits`, per-tenant quota or rate limit on any LLM endpoint; transcript import bounded only by the 10 MB body cap | `agents/*.py`, `main.py:81-86` | Set `ModelSettings`/`UsageLimits` on every agent, bound transcript length, add a per-user and per-tenant limiter on AI routes |
| ai-security-governance-5 | **medium** (confirmed) | Minutes prompt embeds raw transcript, notes and agenda as JSON with no data delimiting; `executive_summary` and `source_gaps` bypass the grounding filter | `agents/meeting_minutes_agent.py:463-482` | Prune or tag instruction-like lines before prompting; delimit evidence as data; ground every rendered field |
| auth-jwt-rbac-2 | high → **medium** | People router uses the service-role client for all 15 routes and the directory reads have no capability check; `list_users` returns `select("*")` including email, phone and password-change state | `apps/api/app/routers/people.py:24-27`, `services/people.py` | Use the request client, add `users.manage` or `initiatives.view_all` for the directory and invites, project non-PII columns for other callers. Overlaps tenant-isolation-api-5 |
| auth-jwt-rbac-4 | **medium** (confirmed, reproduced) | Legacy HS256 app-token path accepts a `platform_admin` token with the zero tenant and no database or allowlist check; its only minter is test code | `apps/api/app/core/auth.py:34-69` | Remove the path or gate it behind a non-production flag; require `exp` and issuer. Overlaps tenant-isolation-api-8 |
| auth-jwt-rbac-5 | **medium** (confirmed) | Every authenticated request performs a live GoTrue `get_claims` round trip with a fresh client; any failure is reported as 401 and the SPA clears the session | `core/auth.py:100-120` | Verify JWTs locally with cached keys; reuse a module-level client; map transport errors to 503 |
| auth-jwt-rbac-6 | **medium** (confirmed) | Role changes strand the user with 403 until token expiry; the SPA never refreshes on claim-sync errors | `apps/web/src/app/core/services/auth.service.ts:72`, `core/auth.py:185-225` | Refresh and retry once on the claim-sync 403; signal the affected user |
| rls-schema-security-1 | high → **medium** | SELECT policies are tenant-wide while the API scopes by role; owner- and workstream-scoped users can read every initiative, metric value, benefit line, status update and session transcript via PostgREST with the anon key and their JWT | `supabase/migrations/20260430000001_core_schema.sql:258,303,395,424,480,508,650,674` | Add RESTRICTIVE SELECT policies mirroring `assert_can_view_initiative` on the listed tables, or accept and document tenant-wide read visibility |
| rls-schema-security-2 | high → **medium** | `initiatives.stage` CHECK was dropped; owners and workstream leads may UPDATE initiatives, so stage can be set to any value directly, bypassing gate approvals enforced only in Python | `20260611000002:34-35`, `20261012000002:44`, `services/initiative.py:748-777` | Extend `guard_initiative_operating_fields` to reject stage changes without an approved submission (or restrict stage writes to transformation_office) |
| rls-schema-security-3 | **medium** (confirmed) | Nine tenant tables (`financial_cell_assumptions`, `financial_forecasts`, `initiative_financial_selections`, `bankable_plans`, `workstream_target_locks`, `benefit_realization_ledger`, `initiative_dependencies`, value-realisation notes, validation events) are outside both composite-FK and trigger coverage; cross-tenant ids can be attached | `20261012000002:155-163` | Add them to the trigger list or give them composite tenant FKs |
| tenant-isolation-api-1 | high → **medium** | `POST /admin/gate-criteria` upserts with the service-role client and honours a caller-supplied `id`, so a tenant admin can overwrite another tenant's `gate_criteria` row | `apps/api/app/repositories/governance.py:44`, `routers/admin.py:25,195-204` | Ignore caller ids unless resolved by a tenant-scoped lookup; build the admin service on the request client |
| tenant-isolation-api-2 | **medium** (confirmed) | Same Hermes key fallback as ai-security-governance-2, from the tenant-authority angle | `services/hermes_context.py:102-111` | As above |
| tenant-isolation-api-3 | **medium** (confirmed) | People writes accept unvalidated `workstream_ids`; service role bypasses the tenant-reference trigger, so a tenant admin can link to and read another tenant's workstream | `apps/api/app/repositories/people.py:139`, `services/people.py` | Resolve ids against the tenant's workstreams before writing |
| tenant-isolation-api-4 | **medium** (confirmed) | `PUT /admin/settings` replaces the whole `organizations.settings` JSON via service role with no key allowlist, including the `billing` block the portal falls back to | `services/admin.py:348-358` | Allowlist and deep-merge writable keys; stop billing lookups falling back to settings |
| tenant-isolation-api-5 | **medium** (confirmed) | Service-role client for user-facing reads in people, admin, dashboard-config, financial governance settings and Microsoft routes; people reads have no capability gate | `routers/people.py:27`, `routers/admin.py:25,31`, `routers/dashboard.py:42`, `routers/financials.py:118-121`, `routers/meeting_integrations.py` | Switch read paths to the request client; keep service role for Auth admin and `organizations` writes only |
| file-import-export-4 | **medium** (confirmed) | Production nginx keeps the 1 MB default body limit while the API advertises 10 MB; uploads over 1 MB fail with an HTML 413 | `apps/web/nginx.conf:35-42` | `client_max_body_size 10m` in `location /api/`; JSON 413. Duplicate: secrets-config-deploy-6 (unverified) |

### 2.3 Low and informational

| ID | Severity | Finding | Location | Fix |
|---|---|---|---|---|
| ai-security-governance-6 | medium → **low** | `validate_agent_text` is a bypassable regex gate with false positives (any email in intake text fails the whole request) | `core/agent_security.py:9-35` | Keep it as a credential guard; rely on structural defences |
| ai-security-governance-7 | **low** | Hermes tool broker is reachable through the public nginx `/api/` proxy with only a static bearer token; output filter misses leaked `ctx_` values | `apps/web/nginx.conf:35`, `services/transmuter_ai_runtime.py` | Deny `/api/ai-tools/` at nginx; add a `ctx_` pattern to the output filter |
| ai-security-governance-8 | **low** | Copilot ledger reads and all Hermes read-pack queries run on the service-role client | `routers/ai.py:89-94`, `services/hermes_tool_broker.py` | Read drafts with the request client; mint a scoped JWT for the broker |
| ai-security-governance-9 | **low** | `portfolio_agent.py` is dead code that builds an OpenRouter client at import, has no output type, masking or tracing | `agents/portfolio_agent.py` | Delete or archive; add a CI check that agent modules are imported |
| ai-security-governance-10 | **low** | Agent failures swallowed with bare `except Exception: pass`; intake runs recorded with tenant `unscoped`, so degradation is invisible | `agents/initiative_intake_agent.py:170-172,237,299` | Log with `exc_info`, alert on sustained fallback, thread tenant id |
| auth-jwt-rbac-7 | low → **info** | No server-side logout or refresh-token revocation; credential resets leave sessions alive (API blocks them; PostgREST would not) | `routers/auth.py`, `services/people.py:214` | Add `/auth/logout`; revoke sessions on reset, deactivate and ghost |
| auth-jwt-rbac-8 | **low** | Registration invite token compared with `!=`; distinct 409 messages leak slug and email existence; full Auth user list walked per attempt | `routers/auth.py:144-151` | `compare_digest`; uniform responses; targeted lookup |
| auth-jwt-rbac-9 | low → **info** | SPA derives role from user-writable `user_metadata` as a fallback (UI-only effect) | `auth.service.ts:252-264` | Derive from `/auth/me` or the scoped `app_metadata` key only |
| auth-jwt-rbac-10 | **low** | Platform-admin identity collapses to the first allowlisted email, breaking password change for additional admins | `routers/auth.py:107-109,386-393` | Use the verified token email |
| rls-schema-security-4 | medium → **low** | Two migrations hard-code `SET LOCAL search_path = transmuter, …`, overriding the deployment's target schema; one carries TRUNCATE/DROP | `20260611000002:7`, `20260612000001:3` | Rely on `PGOPTIONS`/`current_schema()`; lint migrations |
| rls-schema-security-5 | **low** | `platform_billing_price_config` policies require role `platform_admin`, a value `users.role` cannot hold (unsatisfiable dead policies) | `20260630000001:25-63` | Make the table service-role-only explicitly |
| rls-schema-security-6 | **low** | `audit_log` RESTRICTIVE policy allows `tenant_admin` but the permissive `alog_select` still requires `transformation_office` | `core_schema.sql:809-812`, `20261012000002:296` | Recreate `alog_select` to match |
| rls-schema-security-7 | **low** | RLS helpers are non-inlinable SECURITY DEFINER functions evaluated per row; some high-volume tables lack tenant-leading indexes | `20260711000001:13-67` | `(SELECT current_tenant_id())` form; add indexes |
| rls-schema-security-8 | **low** | `verify_rls.py` treats `gate_criteria` as a global table and accepts any policy containing `tenant_id` as tenant-scoped | `apps/api/scripts/verify_rls.py:31-41,145-181` | Require the exact predicate; remove the misclassification |
| rls-schema-security-9 | **info** | `anon` retains default table privileges plus an explicit SELECT grant on `meeting_workstreams`; denial relies on `current_tenant_id()` raising | `20260609000003:34` | Revoke anon privileges and default privileges |
| tenant-isolation-api-6 | **low** | `update_initiative_stage` and a few lookups carry no tenant predicate and rely on RLS; the same repository is also instantiated with the service-role client in `AdminService` | `repositories/governance.py:225-226`, `services/admin.py:67` | Add tenant predicates; lint repository queries |
| tenant-isolation-api-7 | **low** | Launch-readiness probe reads one arbitrary tenant's row from 13 tables with the service-role client (including `signup_intents` metadata) | `services/admin.py:585-590` | Tenant-scoped, column-free probe |
| tenant-isolation-api-8 | **low** | Dormant legacy app-token verifier runs first and grants `platform_admin` from claims alone (same root cause as auth-jwt-rbac-4) | `core/auth.py:34-69` | Remove |

## 3. Unverified findings (24) — ordered by original severity

These were produced by the same reviewers but the verification stage did not reach them. Each cites concrete code; none should be dismissed, but none should be reported as confirmed until checked.

| ID | Original severity | Finding | Location |
|---|---|---|---|
| billing-integrations-1 | **critical** | `_ensure_pending_organization` reuses an existing zero-user organisation for a slug; `signup_intents` has no uniqueness on tenant or slug, so a second intent for the same slug can provision its admin into the first intent's organisation | `apps/api/app/services/billing.py:626-656` |
| billing-integrations-2 | high | Unauthenticated `POST /billing/checkout-completion` and webhook replays re-run provisioning for an already-provisioned intent, re-elevating the initial admin | `routers/billing.py:199-267`, `services/billing.py:454-520` |
| billing-integrations-3 | high | Billing portal falls back to tenant-writable `organizations.settings.billing.customer_id` for the Stripe customer | `routers/billing.py:292-317` (see verified tenant-isolation-api-4) |
| secrets-config-deploy-1 | high | Rate limiter keyed on proxy IP (duplicate of verified auth-jwt-rbac-3) | `main.py:88` |
| secrets-config-deploy-2 | high (reviewer confidence 0.55) | Self-hosted Supabase compose publishes Postgres 5432/6543 and Kong HTTP on all interfaces | `infra/hostinger/supabase-aethos-compose.yml:621` |
| frontend-security-quality-1 | high | Access and refresh tokens in `localStorage`; SPA host sends no CSP or framing headers | `auth.service.ts:56`, `apps/web/nginx.conf` |
| observability-ops-1 | high | Rate limiter duplicate | `main.py:88` |
| billing-integrations-4 | medium | Webhook has no event-id idempotency or ordering; subscription sync is last-write-wins | `services/billing.py:573-593` |
| billing-integrations-5 | medium | Subscription status never enforced on access; environment binding derived from browser-supplied `success_url` | `services/billing.py:563-571` |
| billing-integrations-6 | medium | Public checkout-session endpoint unthrottled; enumerates all Auth users per call; leaks existence | `services/billing.py:1000-1016` |
| billing-integrations-7 | medium | Microsoft Graph RPC role lists contradict the Python capability model (`tenant_admin` gets 500) | `20260711000002:343,485,701` |
| secrets-config-deploy-3 | medium | Hermes key fallback (duplicate of verified ai-security-governance-2) | `hermes_context.py:102` |
| secrets-config-deploy-5 | medium | API and web containers run as root with no resource limits | `apps/api/Dockerfile.prod:24`, `apps/web/Dockerfile` |
| secrets-config-deploy-6 | medium | nginx body limit (duplicate of verified file-import-export-4) | `nginx.conf:35` |
| frontend-security-quality-2 | medium | Invite tokens and Stripe session ids in SPA URLs captured by Sentry and nginx logs | `sentry.ts:16-30`, `accept-invite.component.ts:72` |
| frontend-security-quality-7 | medium | AI Insights renders model output with `[innerHTML]`, allowing injected links and image beacons | `ai-insights.component.ts:91` |
| observability-ops-4 | medium | `/metrics` unauthenticated and publicly proxied; discloses tenant UUIDs and object ids | `routers/health.py:25` |
| file-import-export-7 | medium | CSV export does not neutralise formula prefixes (`=`, `+`, `-`, `@`) | `repositories/initiative.py:319` |
| billing-integrations-8 | low | Fernet key derivation without salt, versioning or rotation; `decrypt_secret` swallows `InvalidToken` | `core/crypto.py:11-36` |
| billing-integrations-9 | low | Meeting description injected as raw HTML into Graph calendar invites | `services/meeting_providers.py:112-117` |
| billing-integrations-10 | low | Redirect URL resolution accepts arbitrary absolute URLs and trusts `Origin` on a public endpoint | `routers/billing.py:417-424` |
| secrets-config-deploy-8 | low | Platform-admin bootstrap password re-sent on every deploy and present in worker environment | `docker-compose.hostinger.yml:77` |
| secrets-config-deploy-10 | low | Deploy scripts `source` dotenv files as shell and pass bearer tokens on `curl` argv | `infra/hostinger/deploy-remote.sh:146` |
| file-import-export-10 | low | `POST /initiatives/{id}/import` gated on `initiatives.manage_all` rather than initiative-financials capability although it rewrites the grid | `routers/initiatives.py:299` |

(Not listed: secrets-config-deploy-4/7/9 and frontend-security-quality-10, which are quality or hygiene items and appear in `02_code_review.md`.)

## 4. Strengths confirmed by the reviewers

- RLS parity is complete: every table created across the migrations has `ENABLE ROW LEVEL SECURITY`; identity is resolved from the canonical `users` row with pinned search paths (`20260711000001`); a RESTRICTIVE operating-model write layer covers 31 tables with guard triggers (`20261012000002`).
- Fail-closed identity binding: Supabase token claims must match the `users` row exactly; platform-admin detection is layered; JWT algorithms are pinned and the secret length enforced.
- The copilot HITL path is well engineered: persisted draft, SHA-256 payload hash, 24-hour expiry, capability re-check at confirmation, atomic `UPDATE … WHERE status='draft'`.
- Hermes authority references are AEAD-protected Fernet tokens with canonical base64 validation, expiry and scope checks; the broker rejects authority keys in arguments and re-reads the canonical user.
- Stripe webhook verification is correct (timestamp tolerance, HMAC over `t.payload`, constant-time compare); provisioning binds events to a server-owned intent.
- Microsoft OAuth: PKCE S256 with encrypted verifier, nonce and full OIDC id-token validation, encrypted refresh tokens, SECURITY DEFINER RPCs restricted to the service role.
- Secret files have never entered git history; startup configuration is validated; dependency lockfiles and SHA-pinned GitHub Actions are in place; Sentry and Logfire are configured against PII leakage.

## 5. Recommended order of work

1. **Verify the three billing leads** (billing-integrations-1, 2, 3) with a real-API test on the local stack; if confirmed, fix before any production promotion.
2. **Fix the verified highs**: role ceiling and self-change guard in people management; proxy-aware rate limiting keyed per account; workbook decompression and row caps.
3. **Close the service-role exposure** in one change: switch people, admin, dashboard-config and financial-settings reads to the request client; ignore caller-supplied ids on upserts; validate workstream ids; allowlist settings keys.
4. **Decide the read-visibility model** for owner- and workstream-scoped roles and encode it in RESTRICTIVE SELECT policies (or document tenant-wide read as intended), and move stage-transition enforcement into a trigger.
5. **Harden the AI boundary**: mask Langfuse outputs, require a dedicated Hermes signing secret, add token and rate limits, delimit evidence in prompts, remove `portfolio_agent.py`, render chat output as text.
6. **Edge and host**: nginx body size, deny `/api/ai-tools/` and `/api/metrics` at the proxy, CSP on the SPA, non-root containers, verify Supabase port exposure.
7. Record outcomes in `docs/team/SECURITY_AUDIT.md`, whose current claims (no third-party assets, rate-limited auth, agent text validation) need correction.

All of the above touches auth, RLS, agent tools or integrations and therefore requires Prahari review under `AGENTS.md`.
