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
- #609: reject foreign/missing signup intents and unbound/unpaid checkout sessions without provisioning; use local intent fields rather than provider metadata. Encrypt temporary chosen-password storage and remove it after administrator creation; retain legacy credential-format compatibility only after ownership is proved. Fail closed if credential encryption/recovery is unavailable.

- #615: bind signup intents to server-controlled application origin/schema before checkout or subscription writes; require exact subscription/customer, provisioned intent, tenant and canonical checkout pointers. Reject unbound legacy or copied records; #617 tracks explicit reconciliation and shared merchant branding.

## Real local acceptance

Fresh `scripts/local/test.sh` completed all checks on 2026-10-13: full migration replay and deterministic seed, 84 tables/zero drift, compile, Ruff, **747 Python checks passed / 20 opt-in checks skipped**, **18 standalone real HTTP checks passed**, TypeScript, Angular production build, complete real application workflows and nine-role API/browser navigation.

Three additional **headed Google Chrome** journeys passed together in **25.5 seconds**, using ordinary DOM clicks, typing, navigation and downloads against the real Angular app/API:

1. Platform administrator reads all published guides, uses index links and browser history, and checks light/dark and mobile layout.
2. Transformation-office user loads the dashboard, configures strategy, creates and reloads an initiative, selects financial scope, saves/reloads **1234.5678** through native controls and downloads a workbook.
3. Cadence user creates a meeting with attendees and agenda, persists session notes, creates/completes an action, completes the session and verifies the action list.

The older broad financial UI suite uses component debug hooks and is supplemental evidence; it is not described as a human browser journey. Coverage mapping: [local guide/browser validation](../user-guides/local-release-guide-browser-validation.md). Screenshots, traces, videos and credentials remain private ignored scratch artifacts. A final native-only rerun passed all three journeys in20.2 seconds after strengthening financial report waits: populated real API periods and the rendered total are asserted before capture. The earlier empty report capture was a loading race, not missing sample data.

Latest schema-copy rehearsal restored all 84 tables into isolated local `transmuter_acl_review`: **zero table-privilege differences** for anon/authenticated/service_role across SELECT/INSERT/UPDATE/DELETE/TRUNCATE/REFERENCES/TRIGGER; **zero restored function paths containing the source public schema**. Four dump transformation regressions passed. The preflight correctly refuses insufficient default-ACL owner privileges before changing a target.

After the billing change, 38 focused billing/platform/schema-copy checks passed; final trust-boundary review added 53 focused live RLS/schema-copy/writer checks, all passing; mypy passed for 135 source files; Ruff and formatting passed. These supplement the fresh real run and do not substitute for provider acceptance.

Latest final billing application fresh run also passed 747 Python checks,18 standard realHTTP checks, nine roles and all3 headed Chrome journeys in 19.6 seconds (`scratch/baseline-615-full-local-acceptance.log`). Additional31 signed HTTP requests against the actual rebuilt API and two isolated committed billing fixtures passed in 2.47 seconds, including positive updates/cancellation and unchanged unrelated rows. Configured mypy for 135 files passed. Final mandatory Prahari review approved server-owned provenance and Hermes continuity checks.

## Hostinger and schema observations

VPS `1695814`, `srv1695814.hstgr.cloud`, `76.13.208.106`; dev `https://transmuter-dev.ishirock.tech`; production `https://transmuter.ishirock.tech`; Supabase `https://supabase.ishirock.tech`.

Initial read-only review: development healthy on API `hostinger-dev-74bc297` / web `hostinger-dev-f2ce537`; production stopped and public health404. PostgreSQL had 84 dev /78 production tables, all RLS enabled, with monetary columns NUMERIC(15,4). Initial tenant-only write policies permitted API-role bypass; local real viewer evidence confirmed it. Security remediation is locally verified and was subsequently applied offline to dev with the compatible API.

Hostinger API connection and temporary PostgreSQL jobs `119577961` / `119578351` proved connectivity and collected schema-only DDL; both were removed. SSH/direct external PostgreSQL access is unavailable. Provider backup metadata lists Oct10/Oct3 snapshots, but no VPS-wide restore was tested. The later verified offline migration, private backup checksum and immutable application rollout are recorded in [the release manifest](RELEASE_MANIFEST.md). Development84 table names match canonical local schema, all have RLS, and monetary columns retain 15,4 precision. Production remains unchanged. Docker Manager recreated Hermes; its image, effective configuration and persistent volume continuity were verified.

## Provider acceptance and follow-ups

Separate opt-in native headed Chrome Stripe test-mode acceptance passed21.4s against the real local API: hosted paid checkout, verified provider completion, chosen-password login, exact-slug tenant deletion and disposed-login denial. Three real signed webhook deliveries returned HTTP200; verified completion recovery is separately asserted. The deployed shared Regivio webhook was read-only verified to reject unrelated checkout metadata without writes before testing. All four artifact-owned test sessions were verified and disposed: three subscriptions canceled/customers deleted, one unpaid session expired. Remaining unpaid tenant browser cleanup passed4.5s. Resend delivery is not claimed. Private logs: `scratch/local-signup-sandbox-final.log`, `scratch/local-stripe-listener.log`; the latter contains a webhook secret and must never be printed or committed.

Final #615 provider verification used one additional owned paid checkout and ordinary chosen-password login. Native Stripe portal cancellation scheduled the subscription to end at period close; the actual signed update persisted that state. Owned immediate cancellation for cleanup then reached the real API as canceled without changing customer/subscription identity. Exact-slug native deletion and fresh-login denial passed in 4.4 seconds. These are separate verified phases; interrupted portal test assertions are not described as one uninterrupted passing suite. All five owned sessions/resources are disposed. Shared portal merchant branding showed Aethos ERP; #617 tracks an owned merchant/app-specific configuration and legacy billing reconciliation, without changing another app’s global settings.

Microsoft organizer consent, invites and transcripts remain disconnected/external under #220/#389/#390/#536. BYOA is deferred feature #546. Separate imported 21-workbook acceptance requires its own fixture and is not counted in this deterministic seed scenario. Production availability reconciliation remains #604. Duplicate/short migration versions still prevent canonical Supabase CLI migration-history replay; the local runner applies complete SQL files in filename order.

Publication uses the exact-source CI, immutable deployment and real public browser/API acceptance gates. The authoritative final tag SHA, successful workflow links and image digests are published in [v1.4.2](https://github.com/venkateshbr/transmuter/releases/tag/v1.4.2) and the governing #600 evidence.

Development callback configuration was verified after #615 deployed: the fixed
`https://transmuter-dev.ishirock.tech/api/billing/webhook` test endpoint handles
checkout completion and subscription updated/deleted. A real owned Stripe event
was resent specifically to it; public Nginx recorded HTTP200, billing/intent
hashes and organization inventory remained unchanged. Other app endpoints were
verified unchanged. Endpoint credentials remain private. Evidence:
`scratch/dev-stripe-public-delivery-evidence.json`,
`scratch/dev-stripe-webhook-setup.log`; governing #600/#615.
