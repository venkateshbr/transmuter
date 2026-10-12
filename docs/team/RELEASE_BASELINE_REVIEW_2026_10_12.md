# Release baseline review — 2026-10-12

Governing work: [GitHub issue #600](https://github.com/venkateshbr/transmuter/issues/600).
This is review evidence, not a second work tracker or SDLC protocol. Engineering
process remains `docs/team/SDLC_PROTOCOL.md`.

## Decision

Preserve the reviewed working version as a release candidate. Do not publish an
accepted release or promote production while database authorization, real HTTP compatibility acceptance and the
fail-closed dependency audit remain unresolved. A draft release is an inventory
of the candidate, not acceptance or deployment sign-off.

## Source and working tree

- Starting source: `357108c` on `main`, identical to fetched `origin/main`.
- Review branch: `chore/600-release-baseline-review`.
- Existing uncommitted local Docker tooling, sample-data corrections, real-test
  updates and cost-line month migration were preserved and reviewed.
- CI repair PR [#564](https://github.com/venkateshbr/transmuter/pull/564) was
  reconciled with main and integrated into this review branch. Main was not merged
  or rewritten. Its new dependency patch commit is `916732b`.
- Generated credentials, saved runtime environments, test logs, scratch worktrees
  and graph output are excluded from release commits.

## Verified Hostinger runtime

Read-only Hostinger API inspection and public HTTPS checks were performed on
2026-10-12. Runtime image tags are evidence of deployed image names; they do not
prove exact source provenance without image labels/digests.

| Surface | Observed state |
| --- | --- |
| VPS | `1695814`, `srv1695814.hstgr.cloud`, `76.13.208.106` |
| Development project | `transmuter-dev-hostinger`, three healthy running containers |
| Development API image | `transmuter-api:hostinger-dev-74bc297` |
| Development web image | `transmuter-web:hostinger-dev-f2ce537` |
| Development Hermes | `transmuter-hermes:hostinger` |
| Development public health | `/health` and `/api/health` HTTP 200; API reports AI enabled |
| Production project | `transmuter-hostinger`, API/web exited roughly two months earlier |
| Production public health | `/health` and `/api/health` HTTP 404 |
| Application deployment parity | Current checkout is newer than observed dev images |

Hostinger API credentials work. SSH authentication is unavailable with the local
keys; direct database access from this machine also failed. Database inspection
therefore used a temporary `postgres:15-alpine` Compose audit project on the
existing Supabase network. Job `119577961` connected to PostgreSQL, completed
`BEGIN READ ONLY` / `ROLLBACK`, and emitted its completion marker. Job `119578351`
collected schema-only DDL for the three missing migration tables. Temporary
projects were removed after inspection. This proves Hostinger container deployment
and database connectivity, **not** a successful application update or production
promotion. No remote application/schema/customer-data mutation was performed.

Provider backup metadata lists backups `55461260` (2026-10-10) and `54552287`
(2026-10-03). No restore was performed; these VPS-wide backups do not establish
a tested, application-consistent PostgreSQL rollback. Snapshot inspection was
unavailable.

Existing redeploy defect [#505](https://github.com/venkateshbr/transmuter/issues/505)
remains relevant: Docker Manager success and healthy containers are insufficient
without verifying the intended immutable images/source. Application deployment
must retain saved environment, named volumes and Hermes configuration and verify
source/image provenance before being accepted.

## Database review

- Production `transmuter`: 78 ordinary tables, all 78 with RLS enabled.
- Development `transmuter_dev`: 84 ordinary tables, all 84 with RLS enabled.
- Neither audited application schema had nullable `tenant_id` columns. The
  local organization aggregate root uses its `id` as tenant identity rather
  than a redundant `tenant_id` column.
- Audited monetary columns use `NUMERIC(15,4)`; configurable metric values are
  monthly, keyed by metric definition and scenario IDs.
- Both live schemas have tenant-only initiative INSERT/UPDATE policies and
  authenticated INSERT/UPDATE grants. This permits bypassing API role controls.
- A local, rollback-only probe using the seeded viewer's real canonical Auth
  claims and `SET LOCAL ROLE authenticated` updated 13 initiative rows. No remote
  viewer mutation was attempted. Evidence is recorded in
  [#602](https://github.com/venkateshbr/transmuter/issues/602).
- Schema-copy tools discard original ACLs, then blanket-grant table writes and
  function execution. This can reopen revoked user-workstream assignment and
  sensitive object privileges. Role policies alone cannot resolve field-specific
  archive/ownership controls and service-derived upstream milestone pressure writes.
- Fresh local replay initially produced 81 tables. The three missing deployed
  tables (`initiative_intake_workflow_runs`, `meeting_notes_workflow_runs`,
  `portfolio_rag_documents`) are now represented by migration
  `20261012000001_reconcile_workflow_and_rag_tables.sql`, collected from live
  schema-only DDL, reviewed for fidelity and applied twice locally. Existing
  deployed objects are preserved. Privilege hardening remains separate in #602.
- Duplicate/short migration versions remain a Supabase CLI replay concern. The
  local runner deliberately applies complete SQL files in filename order; it
  does not pretend that canonical CLI migration history is reconciled.

## Repairs included in the candidate

- Preserve isolated local Docker reset/seed/test infrastructure and bind app
  ports to loopback. Disable remote dotenv loading during local tests. Build the
  API using the production Dockerfile so guides and domain packs are included;
  exclude secrets/generated data from build context. Set local login rate limits
  for isolated acceptance. Update stale Excel-upload and scheduled-session test
  interactions without weakening persisted workflow assertions.
- Replace obsolete financial metric-key/quarter queries with a compatibility
  projection over the canonical monthly model. Preserve Decimal strings and
  detailed benefit-line values; expose database failures instead of empty results.
- Keep Roadmap dependency trace selection after closing the milestone dialog.
- Mask contacts and canonical tenant display names at intake/status/Hermes and
  Langfuse boundaries; use local fallback if tenant name inventory cannot load.
  Intake already rejected email/secret text at parsing; ordinary phones and
  display names remained reachable. Unknown third-party names in prose remain a
  deterministic-masking limitation. Provider payload regression checks use
  synthetic captured data and never send test PII externally.
- Document canonical Docker local acceptance in README and replace machine-specific
  documentation links. Incorporate metric deletion instructions in the published
  administration guide instead of linking to an unpublished document.
- Integrate reviewed CI/release paths and safe dependency patches from #563/#564.

## Acceptance evidence

Initial `scripts/local/test.sh`: migrated 58 SQL files and built both images;
compile, Ruff, TypeScript, Angular build and nine-role browser navigation passed.
Failures: three financial schema findings, two platform deletion-preview tests
(missing RAG table) and real browser Roadmap trace persistence.

After targeted repairs: schema audit reports zero findings; focused platform and
financial repository checks report 29 passed. Privacy regressions and existing
agent checks report 18 passed with captured synthetic payloads. These focused
checks are developer evidence and do not replace real API/browser acceptance.

Intermediate clean-reset run: 686 API checks passed, 33 skipped; all 84 local
tables matched the schema audit; compile, Ruff, TypeScript, Angular build and
nine-role browser checks passed. Browser acceptance progressed past Roadmap and
Excel import, then exposed outdated meeting test interactions, now corrected.

Before enabling the omitted standalone HTTP and live RLS gates, a clean-reset
`scripts/local/test.sh` passed on the production API image recipe with Node 22 /
npm 11.9: 84-table schema audit with zero drift; compile;
Ruff; **686 Python checks passed, 33 skipped**; TypeScript; Angular production
build; complete real browser/API workflow acceptance; and all nine operating-role
API/browser navigation checks. The browser run exercised login, dashboard, people
and invites, initiative create/import/edit/team, milestones/checklists/dependency
trace, KPIs, risks, meetings/attendees/agendas/sessions/actions, financial grid
save/reload, scenario summaries, assumptions, export/import and value bridge.
Workbook import now requires a real successful HTTP response.

Backend mypy passed for 134 source files. The running production-recipe API image
contains and renders all four published guides.

Additional opt-in suite review found **12/18 real HTTP tests passed, six failed**
(no skips), and **12 live PostgreSQL RLS behavior tests passed** (no skips). Five
HTTP failures are stale expectations (old minutes heading, two gates instead of
five and legacy financial `entries` responses). One is a real compatibility
issue: category PUT writes legacy configuration while GET projects the canonical
catalogue, hiding the requested category despite HTTP 200. Governing follow-up
is [#605](https://github.com/venkateshbr/transmuter/issues/605).

Enabling the database DSN also exposed one metadata-audit failure for
`integration_oauth_states`: its sole service-role policy contains no tenant/JWT
marker. This heuristic failure is not proof of ordinary-user access; validate
the service-only policy and effective ACL contract under #602 before changing
the policy or auditor. Live behavioral RLS tests remain 12/12 passed.

The canonical runner was corrected to include applicable standalone HTTP suites
and a loopback-only CLI database DSN for live RLS metadata/behavior checks. Its
expanded gate must fail on the unresolved HTTP acceptance failures rather than
calling the earlier 33 skipped checks passed. The imported-workbook acceptance
suite requires its separate 21-initiative workbook fixture and remains excluded
from this seed scenario, explicitly rather than claimed as passed.

Expanded canonical clean-reset result: **698 Python checks passed, one failed
(RLS metadata), 20 opt-in checks skipped in that developer phase**; the explicit
HTTP phase then ran its applicable tests with **12 passed / six failed**. Schema
audit, compile, Ruff, TypeScript, Angular build, full real browser/API workflow
and nine-role checks all passed. The script correctly exits nonzero for the two
unresolved API phases. No all-green release acceptance is claimed. External Stripe checkout, delivered Resend mail and
Microsoft consent/invite/transcript acceptance were not rerun in this isolated
local environment; no external credential or customer data was used. External Microsoft consent/invite/transcript acceptance is excluded:
those external registrations and organizer consent remain pending in existing
GitHub issues #220/#389/#390.

## Remaining release gates and improvements

1. **High — #602 database authorization:** enforce operation/field/ownership parity,
   preserve least-privilege schema-copy ACLs, and verify real direct REST/API role,
   owner/workstream and tenant isolation. A partial policy patch was rejected by
   review because it could break legitimate APIs while leaving escalation paths.
2. **High — #563 dependency audit:** Python audit is clean after patches. npm still
   reports five high and five moderate findings; high findings originate from
   unpatched `braces` through Tailwind 3. Do not disable the audit gate. Resolve
   through a reviewed compatible fix or explicit, documented risk decision.
3. **High — #605 acceptance/compatibility:** repair the financial-category
   compatibility write/read mismatch and reconcile historical assertions against
   the current canonical monthly financial and five-gate contracts. Maintain
   equivalent persistence/Decimal/export assertions; do not weaken acceptance.
4. **High — #505 deployment provenance:** prove actual candidate application
   deployment, immutable image digests and rollback. The one-off audit job is not
   application rollout acceptance. Reconcile stopped production intentionally
   before any separately approved restoration/promotion.
5. **Medium — frontend financial evidence:** API failures currently become empty
   contributor/value-bridge results and failed exports can be silent. Add error
   and retry states; move monetary variance/weight decisions from JS component
   arithmetic to API-authoritative Decimal results.
6. **Medium — guide navigation:** route snapshots do not handle Back/Forward or
   cancel overlapping guide loads. Observe slug changes and cancel stale requests.
7. **Medium — maintainability:** split the large financial service by catalogue,
   formula, values, allocations and reporting; remove router database/business
   logic; review synchronous Supabase work inside async handlers.
8. **Low — design:** replace hardcoded purple dark surfaces in Status Updates with
   the shared light/dark design tokens.
9. **Release operations:** pin Actions to reviewed SHAs, require successful
   acceptance/audits for the exact release commit, publish immutable image digests,
   record schema inventories and backup/rollback evidence for each environment.

## Knowledge graph

The ignored code graph was regenerated with graphify AST extraction (no LLM/API
cost; 0 input / 0 output API tokens). SQL parser support was unavailable, so SQL/schema findings above come
from direct migration reads and live PostgreSQL catalogs, not inferred graph
relationships.

## Candidate CI follow-up

The first draft commit exposed a formatter difference, a synthetic signing-key
fixture detected by Gitleaks, and two invalid commit headers. The fixture was
changed to a derived low-entropy test value without adding a scanner exemption;
formatting and commit headers were corrected in the unpublished review branch.
Privacy regressions also now preserve canonical UUID tool references instead
of treating numeric UUID segments as phone numbers. Focused privacy/financial/
Hermes/intake checks: **22 passed**; backend app/tests Ruff and format checks
passed, as did mypy for 134 source files. The initial snapshot is retained in a
local archive branch. Remaining substantive gates above are unchanged.
