# Release baseline review — 2026-10-12 / 2026-10-13

Governing work: [#600](https://github.com/venkateshbr/transmuter/issues/600), implementation [PR #606](https://github.com/venkateshbr/transmuter/pull/606). This is issue-linked evidence; the canonical process remains `SDLC_PROTOCOL.md`.

## Source and decision

Starting main was `357108c`. Branch `chore/600-release-baseline-review` preserves the original local Docker, seed and test changes, integrates CI repair #563/#564, and fixes findings from the full review. Baseline publication requires green CI and real acceptance for the exact main commit. Production remains stopped and is excluded from this development rollout; production promotion requires separate explicit founder instruction.

## Repairs reviewed

- #601: mask contacts and canonical tenant names before external AI/provider/trace boundaries; fail safely if name inventory cannot load. Unknown third-party names in prose remain a deterministic-masking limitation.
- #602: database operation, role, ownership and field authorization; private atomic milestone pressure calculation, including dependency deletion; pinned definer search paths; revoked ordinary-user TRUNCATE/REFERENCES/TRIGGER and private calculator execution. Schema-copy tools preserve source ACL/default privileges, preflight owner compatibility and rebind quoted function paths and schema-scoped Auth claims. Same-tenant checks cover metric/scenario/benefit-line and actor references; governance, meeting support and nudges enforce API role rules. Eight system-event/state tables reject ordinary-user writes, audit repositories use separate trusted server writers, and audit reads require the API audit capability.
- #603: reconcile three deployed workflow/RAG tables into migration replay. All 84 local tables now pass the schema-drift audit.
- #605/#608: canonical financial compatibility writes, complete prevalidation before mutation, effective percentage weights and Decimal-derived reporting variance/status. Unsupported derived-group edits fail explicitly. Scope inference includes canonical metric values and benefit lines. Financial uploads run outside the async event loop.
- #607: guide route cancellation and browser-history navigation, portfolio cancellation/error/retry states, strategic setup request race protection, readable login validation, and native browser guide journeys. Four guides remain packaged in the production API image.
- #563: patched Tailwind dependency chain, preserved dark/light design tokens, pinned third-party Actions to verified commit SHAs, correct build paths and exact-commit release acceptance gates. npm audit reports no high/critical findings; three moderate vendor findings remain. Gates were not disabled.
- #505: development-only immutable image build/deploy verification through Hostinger API when SSH is unavailable. Docker Manager success or health alone is insufficient; image IDs and OCI revision must match the reviewed source. Saved environment, volumes and Hermes are preserved.
- #609: reject foreign/missing signup intents and unbound/unpaid checkout sessions without provisioning; use local intent fields rather than provider metadata. Encrypt temporary chosen-password storage and remove it after administrator creation; retain legacy pending-intent compatibility. Fail closed if credential encryption/recovery is unavailable.

## Real local acceptance

Fresh `scripts/local/test.sh` completed all checks on 2026-10-13: full migration replay and deterministic seed, 84 tables/zero drift, compile, Ruff, **747 Python checks passed / 20 opt-in checks skipped**, **18 standalone real HTTP checks passed**, TypeScript, Angular production build, complete real application workflows and nine-role API/browser navigation.

Three additional **headed Google Chrome** journeys passed together in **25.5 seconds**, using ordinary DOM clicks, typing, navigation and downloads against the real Angular app/API:

1. Platform administrator reads all published guides, uses index links and browser history, and checks light/dark and mobile layout.
2. Transformation-office user loads the dashboard, configures strategy, creates and reloads an initiative, selects financial scope, saves/reloads **1234.5678** through native controls and downloads a workbook.
3. Cadence user creates a meeting with attendees and agenda, persists session notes, creates/completes an action, completes the session and verifies the action list.

The older broad financial UI suite uses component debug hooks and is supplemental evidence; it is not described as a human browser journey. Coverage mapping: [local guide/browser validation](../user-guides/local-release-guide-browser-validation.md). Screenshots, traces, videos and credentials remain private ignored scratch artifacts. A final native-only rerun passed all three journeys in20.2 seconds after strengthening financial report waits: populated real API periods and the rendered total are asserted before capture. The earlier empty report capture was a loading race, not missing sample data.

Latest schema-copy rehearsal restored all 84 tables into isolated local `transmuter_acl_review`: **zero table-privilege differences** for anon/authenticated/service_role across SELECT/INSERT/UPDATE/DELETE/TRUNCATE/REFERENCES/TRIGGER; **zero restored function paths containing the source public schema**. Four dump transformation regressions passed. The preflight correctly refuses insufficient default-ACL owner privileges before changing a target.

After the billing change, 38 focused billing/platform/schema-copy checks passed; final trust-boundary review added 53 focused live RLS/schema-copy/writer checks, all passing; mypy passed for 135 source files; Ruff and formatting passed. These supplement the fresh real run and do not substitute for provider acceptance.

## Hostinger and schema observations

VPS `1695814`, `srv1695814.hstgr.cloud`, `76.13.208.106`; dev `https://transmuter-dev.ishirock.tech`; production `https://transmuter.ishirock.tech`; Supabase `https://supabase.ishirock.tech`.

Initial read-only review: development healthy on API `hostinger-dev-74bc297` / web `hostinger-dev-f2ce537`; production stopped and public health404. PostgreSQL had 84 dev /78 production tables, all RLS enabled, with monetary columns NUMERIC(15,4). Initial tenant-only write policies permitted API-role bypass; local real viewer evidence confirmed it. Security remediation is locally verified and must be applied offline to dev with the compatible API.

Hostinger API connection and temporary PostgreSQL jobs `119577961` / `119578351` proved connectivity and collected schema-only DDL; both were removed. SSH/direct external PostgreSQL access is unavailable. Provider backup metadata lists Oct10/Oct3 snapshots, but no VPS-wide restore was tested. Application backup/deployment evidence must be recorded in #600 and the release manifest after execution.

## Conditional provider acceptance and follow-ups

Separate opt-in native headed Chrome Stripe test-mode acceptance passed21.4s against the real local API: hosted paid checkout, verified provider completion, chosen-password login, exact-slug tenant deletion and disposed-login denial. Three real signed webhook deliveries returned HTTP200; verified completion recovery is separately asserted. The deployed shared Regivio webhook was read-only verified to reject unrelated checkout metadata without writes before testing. All four artifact-owned test sessions were verified and disposed: three subscriptions canceled/customers deleted, one unpaid session expired. Remaining unpaid tenant browser cleanup passed4.5s. Resend delivery is not claimed. Private logs: `scratch/local-signup-sandbox-final.log`, `scratch/local-stripe-listener.log`; the latter contains a webhook secret and must never be printed or committed.

Microsoft organizer consent, invites and transcripts remain disconnected/external under #220/#389/#390/#536. BYOA is deferred feature #546. Separate imported 21-workbook acceptance requires its own fixture and is not counted in this deterministic seed scenario. Production availability reconciliation remains #604. Duplicate/short migration versions still prevent canonical Supabase CLI migration-history replay; the local runner applies complete SQL files in filename order.

Do not claim an exact development rollout or release tag until image provenance, deployed real acceptance, CI and tag workflow are verified.
