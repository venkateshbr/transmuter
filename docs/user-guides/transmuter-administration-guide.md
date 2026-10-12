# Transmuter Administration Guide

Last reviewed: 2026-08-10

This is the canonical guide for platform administrators supporting tenant administrators, Transformation Office administrators, finance leads, and governance leads. It is published in-product only in the **Platform Admin → User Guides** library and explains configuration and control features using one worked tenant, **ACME Industrial Services**. For daily portfolio work use the [User Operations Guide](transmuter-user-operations-guide.md); for interpretation and customization use the [Dashboard and Reporting Guide](transmuter-dashboard-reporting-guide.md).

## 1. Administration boundaries

| Role | Use administration for | Important boundary |
|---|---|---|
| Platform administrator | Tenant lifecycle and published user guides | Does not operate inside a tenant portfolio |
| Tenant administrator | Organization, users, access, dimensions, integrations, dashboard registry | Does not approve business value merely because access permits configuration |
| Transformation Office | Full tenant setup, portfolio taxonomy, role-default dashboards | Publishes operating standards for the tenant |
| Finance lead | Financial engine, baselines, benefits, costs, shared costs, bankable plans | Uses precise decimal amounts and governed evidence |
| PMO lead | Stage gates, criteria, governance cadence, meetings | Separates lifecycle approval from routine status reporting |

All tenant data is isolated by tenant. Give users the least-privileged role that supports their work. A platform administrator must use the Platform console, not a tenant dashboard.

### 1.1 Permanently delete a tenant

Only a platform administrator can delete a tenant. Open **Platform Admin →
Tenants**, find the organization, and choose **Delete tenant**. Transmuter first
shows a read-only count of the tenant-owned records that will be removed,
grouped as users, master data, initiatives, milestones, KPIs, risks, governance,
meetings, action items, status updates, financials, billing, integrations,
dashboard settings, portfolio documents, and audit/AI history. Review these
counts before continuing.

To confirm, type the tenant's exact slug—not its display name—and select
**Delete tenant**. For example, deleting a disposable training organization
named **ACME Deletion Training** requires entering its slug
`acme-deletion-training`. A different slug is rejected. The platform's own
pseudo-tenant is also protected from deletion.

The organization and all of its tenant-scoped PostgreSQL master,
configuration, and transactional rows are deleted atomically: either the
entire database deletion commits or none of it does. This includes formula
dependencies and metric values, benefits and cost lines, shared-cost data,
initiatives and schedules, meeting/session data, connector credentials and
OAuth state, invitations, dashboards, documents, and audit records. The
preview discovers tenant-scoped tables from the database schema, so a future
tenant table cannot silently be omitted from the deletion inventory.

After the database commit, Transmuter removes the tenant's Supabase Auth user
accounts. A green result means both database and Auth cleanup completed. An
amber result means no tenant database rows remain but one or more Auth accounts
could not be removed; record the displayed user IDs and have the environment
operator remove those accounts from Supabase Auth. Do not recreate the tenant
with the same users until that follow-up is complete.

Tenant deletion cannot be undone. Export anything that must be retained before
confirmation. It removes Transmuter's local Microsoft 365 tokens and event
mappings, but it does not delete calendar events already created in Microsoft
365 or provider-side records retained by Microsoft or Stripe; handle those in
the provider under the organization's retention policy.

## 2. ACME worked example

Use these values when learning the setup flow:

| Item | Example |
|---|---|
| Organization | ACME Industrial Services |
| Reporting currency | USD |
| Fiscal year start | January |
| Business units | Manufacturing, Commercial, Corporate |
| Workstreams | Digital Operations, Growth, Cost Transformation |
| Tags | automation, commercial, procurement |
| Example initiative | ACC-101 Invoice Automation |
| Initiative owner | Maya Chen |
| Finance lead | Daniel Ortiz |
| Executive sponsor | Priya Shah |
| Base annual benefit | $1,800,000.0000 |
| One-time implementation cost | $300,000.0000 |
| Recurring annual cost | $120,000.0000 |
| Net annual run-rate value | $1,680,000.0000 |

## 3. First-run tenant setup

Open **Admin** and complete the first-run checklist in this order.

### 3.1 Organization settings

1. Enter the organization name and save it.
2. Set the reporting currency to `USD` and fiscal start month to January for ACME.
3. Confirm timezone and any tenant-level defaults displayed by the form.

Example: a benefit stored as `1800000.0000` is displayed in ACME's reporting currency. Currency conversion is not implied merely by changing a label.

### 3.2 Strategic parameters

Create business units, workstreams, markets, themes, and tags before initiatives. These values drive ownership, filters, dashboard aggregation, and reports.

For ACME:

1. Add business unit **Manufacturing**.
2. Add workstream **Digital Operations**, assign it to Manufacturing, and select its lead and sponsor.
3. Add theme **Operational Excellence**.
4. Add tag key `automation` with label **Automation**.

Use stable keys. Renaming a label is safer than changing a key already referenced by financial configuration or imported records.

### 3.3 Stage gates and criteria

Configure the lifecycle used by your organization. A practical five-stage model is:

| Stage | Meaning | Example exit evidence |
|---|---|---|
| L1 Idea | Opportunity captured | problem, sponsor, initial value range |
| L2 Business Case | Case approved | cost, benefit, owner, risks |
| L3 Execution | Delivery underway | approved plan, milestones, KPIs |
| L4 Implemented | Change deployed | acceptance and operational handover |
| L5 Realized | Value evidenced | validated actual benefits and sustainment |

Add gate criteria under each stage. For ACC-101, the L2-to-L3 submission might require an approved $300,000 implementation cost, named benefit owner, delivery plan, and privacy review. Gate approval is a governance action under **Governance & Cadence → Gate Approvals**, not a dashboard action.

### 3.4 Roadmap scheduling policy

Before teams create milestone dependencies, publish a consistent scheduling convention:

- Require planned start and completion dates for delivery windows.
- Allow a completion-only milestone when it is a genuine event or decision point.
- Use finish-to-start as the default dependency type.
- Use lag for a real waiting period such as stabilization, notice, or approval; do not use lag to conceal an unplanned delay.
- Require owners to correct milestones with neither planned date shown in the Roadmap Explorer's **Needs scheduling** section. A record with one planned date remains visible as a diamond until its full delivery window is known.
- Keep schedule editing in initiative milestone workflows. The portfolio Gantt is a read-only control surface.

ACME policy example: system build-to-pilot dependencies use finish-to-start; deployment-to-adoption may use start-to-start with a documented 30-day lag. Cross-initiative dependencies are permitted when both milestones belong to ACME. The platform rejects self-references, cycles, and links to a milestone outside the active tenant.

### 3.5 People, roles, and invitations

Open **People**:

1. Invite the user with their work email.
2. Select the minimum suitable role.
3. Assign workstream or initiative responsibility where applicable.
4. Ask the invitee to accept the invitation and change any temporary password.
5. Verify the user can see intended pages and cannot see restricted write controls.

ACME example: assign Maya Chen as `initiative_owner`, Daniel Ortiz as `finance_lead`, and Priya Shah as `executive_sponsor`. Do not give Priya finance-write access simply to view the Financial Dashboard.

## 4. Financial Configuration Engine

Open **Admin → Financial Configuration**. This is the source of truth for portfolio financial semantics.

### 4.1 Scenarios

Create scenarios such as:

- `plan_base`: the approved conservative plan.
- `plan_high`: an upside case.
- `actual`: delivered value or incurred cost.

Example: ACC-101 has base annual benefits of $1.8M and high-case benefits of $2.2M. The difference is scenario, not a second benefit definition.

### 4.2 Metrics and formulas

New tenants receive a versioned starter catalogue of tenant-owned metrics,
including revenue and gross-profit baselines, uplifts, cost savings, target COGS,
growth, and gross-margin formulas. A **Default metric** badge identifies these
templates. Administrators may keep, hide, edit, delete, or recreate them just
like other tenant metrics.

Define additional metrics such as cost avoidance, working-capital release, or
cycle-time reduction. Configure each metric's unit, aggregation, and formula
behavior.

Example: `net_run_rate_value = recurring_benefits - recurring_costs`. For ACC-101, `$1,800,000.0000 - $120,000.0000 = $1,680,000.0000`. One-time implementation cost is used in investment/payback analysis; it is not silently deducted from every annual run-rate period.

### 4.3 Cost categories

Create explicit categories and classify them as recurring or one-time:

| Category | Type | ACME example |
|---|---|---|
| Implementation | One-time | $300,000 systems integrator |
| Software | Recurring | $120,000 annual platform license |
| Internal labor | One-time or recurring by policy | project team or service desk |
| Other | Controlled fallback | temporary uncategorized item |

Review fallback `other` rows regularly; an uncategorized cost weakens the cost-breakdown dashboard.

### 4.4 Value bridge and baselines

Configure bridge rows to explain movement from baseline to target, including which metrics contribute positively or negatively. Set annual revenue and gross-profit baselines for years used in target reporting.

ACME example: FY2027 baseline revenue of $100M plus $4M revenue uplift produces $104M target revenue. A $1.8M cost saving belongs in benefits/net value and must not also be added to target gross margin unless the configured formula explicitly does so.

### 4.5 Financial scope

Financial scope controls which configured metrics and categories an initiative may use. For ACC-101 enable cost saving, implementation cost, and software cost. Avoid enabling every metric for every initiative; a smaller scope makes entry and review clearer.

### 4.6 Metric lifecycle: hide before delete

Unsaved metric rows can be discarded locally. For any saved metric, including
an installed default, choose **Delete metric** to run the full dependency
check. Benefit lines, values, initiative scope and baselines,
formulas, value-bridge membership, shared-cost rules, and historical allocations
all block deletion. The dialog identifies the records that must be changed and
offers **Hide instead**.

Example: ACME cannot delete `cost_savings` while ACC-101 has a Cost Savings
benefit line or while a Net Value formula references it. Finance should hide the
metric if it is being retired. If the metric was a disposable unused pilot,
type its exact immutable key in the confirmation field and permanently delete
it. The dialog discloses any tenant annual-baseline rows that will be removed;
no surviving initiative data is cascaded.

Deleting an unused installed default is permanent for that tenant: bootstrap
does not install it again. If Finance later recreates the same key, it is a new
tenant-created definition and historical data is not restored.

To delete a saved metric:

1. Open **Admin → Financial Configuration → Metrics & formulas** and select the metric.
2. Choose **Delete metric** and review the dependency ledger, including inactive
   or archived initiative records, formulas, bridge rows, and historical allocations.
3. Follow each named record to resolve its dependency, or choose **Hide instead**
   when its history should remain. Hiding a dependency does not remove its reference.
4. When deletion is allowed, review any disclosed tenant annual-baseline cleanup.
5. Type the immutable metric key exactly and choose **Permanently delete**.
6. Reload and search the catalog to confirm the definition remains absent.

Worked example: ACME's `warehouse_hours_saved` metric cannot be deleted while
**Warehouse Productivity Value** references it in the formula
`warehouse_hours_saved * margin_per_hour`. Edit or delete that dependent formula
first, then repeat the dependency check. If the dialog discloses a FY2028 tenant
baseline, confirm that its removal is intended before typing
`warehouse_hours_saved`. Metrics belonging to another tenant are unaffected;
a blocked or failed deletion has no partial effect.

## 5. Dashboard administration

The tenant navigation publishes only:

- **Operational Dashboard**
- **Financial Dashboard**
- **Initiative Portfolio** (unchanged)

Entry and maintenance pages belong under **Transformation Management**, **Financial Operations**, or **Governance & Cadence**. In **Admin → Dashboard Configuration**, administrators can enable a destination, change its label or icon, restrict allowed roles, and assign it to `dashboard`, `financial_operations`, `transformation_management`, `governance_cadence`, `primary`, or `hidden`. The legacy `operations` value remains API-readable for compatibility but is migrated to `financial_operations`.

The recommended registry is:

| Destination | Menu group |
|---|---|
| Operational Dashboard, Financial Dashboard, Initiative Portfolio | Dashboard |
| Initiative Pipeline, Progress Monitor, Roadmap & Milestones, Action Items, Status Updates, Risk Register, KPI Management | Transformation Management |
| Benefit Ledger, Benefits Register, Bankable Plans, Waterline & Target Locks, Shared Costs | Financial Operations |
| Gate Approvals, Meetings | Governance & Cadence |
| Investments & Payback analysis, compatibility Control Tower route | Hidden; reached by dashboard drill-through |

### Publishing a role-default layout

1. Open Operational or Financial Dashboard.
2. Select **Customize layout**.
3. Drag a widget or use the arrow buttons to reorder it.
4. Use **Resize** to cycle through small, medium, wide, and full widths.
5. Select **Publish role default**.

Required decision widgets cannot be hidden. A personal layout overrides a role default; **Reset** removes the personal layout and returns to the published role default or system standard.

## 6. Shared-cost administration

Use **Financial Operations → Shared Costs** to create cost pools, allocation rules, and posting runs. Do not enter shared costs from a dashboard.

Example: allocate a $240,000 PMO platform pool across Digital Operations and Growth using the approved driver. Preview the run, check recipients and rounding, post it once, and preserve the posting evidence. If the driver changes, create a governed correction/re-run according to policy rather than editing displayed dashboard totals.

## 7. Bankable plans and target locks

A bankable plan is an approved, versioned commitment. A waterline compares that locked commitment with current pipeline and realized value.

For ACC-101:

1. Confirm validated base benefits and recurring costs.
2. Review the calculated $1.68M annual net run-rate.
3. Preview the workstream target under **Financial Operations → Waterline & Target Locks**.
4. Lock only after finance/governance approval.
5. If assumptions materially change, use **Bankable Plans** to create a governed rebaseline; never overwrite historical commitment silently.

## 8. Governance and meetings configuration

Configure gate approvers and criteria before initiatives submit. Use Meetings for recurring governance forums, agendas, attendees, live sessions, decisions, transcripts, and resulting action items.

### 8.1 Microsoft 365 connector architecture

The connector uses one platform-managed multitenant Microsoft Entra application
per Transmuter environment and one delegated organizer account per Transmuter
tenant. Each tenant stores its own verified Microsoft Directory ID, consent,
granted scopes, and encrypted tokens. The organizer identity creates and updates Outlook calendar events, generates
Teams join links, cancels synchronized events, and retrieves a transcript after
Microsoft has finished processing it. Meeting users use the shared connection
but cannot view, replace, or disconnect its credentials.

The connector is optional. Native agendas, attendance, notes, actions,
decisions, risks, manual `.txt` transcript import, minutes, and meeting
completion continue to work when Microsoft 365 is disconnected or unavailable.

Do not confuse the two Microsoft identifiers:

| Setting | Owner and scope | Current configuration surface |
|---|---|---|
| Application (client) ID and credential | Transmuter platform; one application registration per environment | Protected runtime configuration; never entered in a tenant form |
| Directory (tenant) ID | Customer; one canonical Entra directory per Transmuter tenant | **Admin → Microsoft 365 → Microsoft Entra directory** |
| Enterprise application/service principal and consent | Customer; created in that customer's Entra directory when consent is granted | Customer Entra admin center and the Transmuter consent flow |
| Organizer, grants and access/refresh tokens | Customer/organizer and Transmuter tenant | Created by consent, encrypted at rest and never displayed |
| Callback and requested scopes | Transmuter environment/application code | Read-only readiness information in Admin |

The common client ID identifies the Transmuter product. It does not combine
customer data or consent. Microsoft creates a separate local enterprise
application/service principal in every consenting customer directory, and each
customer can review, restrict or revoke that local instance. Transmuter starts
authorization at the saved customer-specific directory authority and validates
the returned directory, issuer, audience, nonce and organizer before storing a
connection.

The current release supports only this **Transmuter-managed** mode. Do not look
for or paste a customer client secret into the tenant Admin UI. An optional
customer-managed application mode (BYOA) is a deferred enterprise feature under
GitHub issue [#546](https://github.com/venkateshbr/transmuter/issues/546); it is
not required for current connector testing.

### 8.2 Register Transmuter in Microsoft Entra

An Entra application administrator and the Transmuter environment operator
complete these steps before a tenant administrator can connect an organizer:

1. In the Microsoft Entra admin center, open **Identity → Applications → App
   registrations** and create the Transmuter application in the platform-owned
   directory. Under **Supported account types**, choose **Accounts in any
   organizational directory**. Personal Microsoft accounts are not supported.
   Record the **Application (client) ID**. Customer administrators obtain their
   own **Directory (tenant) ID** from their Entra overview and enter it later in
   Transmuter Admin.
2. Under **Authentication**, add a **Web** redirect URI. It must exactly equal:

   ```text
   https://<transmuter-hostname>/api/meeting-integrations/microsoft/oauth/callback
   ```

   For development this is
   `https://transmuter-dev.ishirock.tech/api/meeting-integrations/microsoft/oauth/callback`.
   Production uses its own application registration and hostname and must be
   configured separately. Do not share client credentials, encryption context,
   callback URLs, or stored connections across environments.
3. Under **Certificates & secrets**, create a client secret under the
   organization's rotation policy. Copy its value once into the approved secret
   store; never put it in Transmuter documentation, GitHub, screenshots, or a
   tenant-facing form.
4. Under **API permissions → Microsoft Graph → Delegated permissions**, add
   exactly these four Graph API permissions:

   | Permission | Why Transmuter requests it |
   |---|---|
   | `User.Read` | Verify the organizer identity returned by Microsoft. |
   | `Calendars.ReadWrite` | Create, update, and cancel organizer calendar events and Teams invitations. |
   | `OnlineMeetings.Read` | Resolve the synchronized online meeting. |
   | `OnlineMeetingTranscript.Read.All` | Retrieve a completed Teams transcript. |

   The authorization request also contains the protocol scopes `openid`,
   `profile`, and `offline_access`. Together, Admin readiness displays seven
   exact scopes. Do not add broader Graph permissions to make consent easier.

5. Review the permissions with the Microsoft 365 security owner. Use **Grant
   admin consent** when the directory's consent policy or the requested
   permission requires it. Granting consent does not override Conditional
   Access, organizer assignment, Teams licensing, meeting policy, or transcript
   policy.

Microsoft references: [register an application](https://learn.microsoft.com/en-us/entra/identity-platform/quickstart-register-app),
[redirect URI restrictions](https://learn.microsoft.com/en-us/entra/identity-platform/reply-url),
[Graph permissions](https://learn.microsoft.com/en-us/graph/permissions-reference),
and [application consent](https://learn.microsoft.com/en-us/entra/identity-platform/application-consent-experience).

### 8.3 Configure the Transmuter environment

Set only the platform application credential in the environment's protected
runtime configuration and redeploy/restart the API:

```text
APP_PUBLIC_URL=https://<transmuter-hostname>
MICROSOFT_GRAPH_CLIENT_ID=<application-client-id>
MICROSOFT_GRAPH_CLIENT_SECRET=<secret-store-reference/value>
ENCRYPTION_KEY=<environment-specific secret of at least 32 bytes>
```

Transmuter derives the callback exactly from `APP_PUBLIC_URL` and owns the seven
reviewed scopes in code. Those values are not tenant-editable. It rejects a
non-HTTPS public origin, a non-canonical client ID, a missing client credential,
and a weak encryption key. Development and production use separate app
registrations and credentials.

### 8.4 Connect the tenant organizer

1. Sign in to the tenant as a **Tenant Administrator** or **Transformation
   Office** user with tenant-setup permission.
2. Open **Admin → Microsoft 365**. Confirm **Platform application** says
   **Managed and ready**. The panel safely shows the environment/schema, derived
   callback, fixed scopes, connection state, and next action; it never displays
   the client credential, tokens, OAuth state, or encryption fingerprints.
3. In **Microsoft Entra directory**, enter the customer's canonical **Directory
   (tenant) ID** and choose **Save directory**. This identifier is tenant-owned
   routing and allowlist configuration, not proof of Microsoft identity.
4. Choose **Connect Microsoft 365**.
5. Microsoft opens in the same browser. Sign in as the service account or named
   organizer approved for transformation-governance meetings. Review the
   organization name, application, and requested permissions before consenting.
6. After Microsoft redirects to Transmuter, return to **Admin → Microsoft 365**
   and confirm the organizer address, **Connected** status, and updated time.
   Tokens are encrypted at rest and are never displayed in the UI.

Worked development example: the panel should show `development / transmuter_dev`,
the callback
`https://transmuter-dev.ishirock.tech/api/meeting-integrations/microsoft/oauth/callback`,
all seven exact scopes, and **Tenant directory required** until the Directory ID
is saved. It then shows **Organizer authorization required**. After consent it
changes to **Microsoft 365 is ready**. If the callback, client context, directory,
or required scopes later change, it shows **Organizer
reconnection required** instead of silently treating the old connection as valid.

ACME example: connect `transformation.office@acme.example` as the central
organizer. Do not connect Maya Chen's personal account merely because she owns
ACC-101; the connection is shared by every permitted meeting workflow in the
ACME tenant.

### 8.5 Pre-consent development test

Use this checklist before approving Microsoft consent:

1. Sign in to the intended Transmuter tenant as a Tenant Administrator or
   Transformation Office administrator. A PMO lead or viewer must receive a
   permission denial for connector administration.
2. Open **Admin → Microsoft 365** and confirm **Platform application** is
   **Managed and ready**. If it is not, stop and give the safe readiness code to
   the environment operator; never request the client secret from a customer.
3. Confirm the displayed environment/schema and exact callback identify
   development, not production.
4. Enter the customer's canonical 36-character Entra **Directory (tenant) ID**,
   save it, reload the page, and confirm it persists for this tenant.
5. Sign into a different Transmuter tenant and confirm it does not inherit the
   first tenant's Directory ID or organizer.
6. Return to the intended tenant and select **Connect Microsoft 365**. On the
   Microsoft screen, verify the Transmuter application/publisher, the expected
   customer organization and the requested permissions before consenting.
7. After redirect, confirm **Microsoft 365 is ready**, the approved organizer
   and updated time. No client ID, client secret, token or OAuth state should be
   displayed anywhere in the tenant UI.

Development already has automated acceptance for steps 1–5 and the generated
tenant-specific OAuth request. Steps 6–7 require a real Microsoft administrator
or organizer and are the remaining external consent checkpoint.

### 8.6 Validate invitations and transcripts

1. Create a dated test meeting with at least one attendee.
2. Open the meeting and choose **Sync Invite** or **Create Teams Invite**.
   Confirm the organizer, attendee selection, Teams join URL, and synchronized
   status. Change the meeting time once and synchronize again to verify update
   permission.
3. Join the meeting using the Teams link and start transcription in accordance
   with the organization's participant-notice, retention, and recording policy.
4. After the meeting and after Microsoft has processed the transcript, open the
   Transmuter live session, choose **Import transcript → Sync from Microsoft**,
   and review the returned text before using extraction or draft minutes.
5. Cancel the disposable meeting and confirm the synchronized Microsoft event
   is cancelled. Remove any test transcript or meeting data according to the
   tenant's validation procedure.

Transcript availability is not immediate and depends on Microsoft licensing,
meeting type, organizer identity, transcription policy, and processing status.
If it is not ready, wait and retry; use manual `.txt` import when operationally
necessary.

### 8.7 Reconnect, rotate, or disconnect

- Choose **Reconnect organizer** after a secret/configuration rotation, revoked
  consent, password/security event, or `reconnect required` status.
- Choose **Disconnect** only after confirming no near-term meeting requires
  invite updates or transcript synchronization. New Microsoft operations stop;
  native Transmuter meeting data remains available.
- Reconnecting must use the same approved organizer unless the tenant has
  governed an organizer change. Verify existing future events after changing
  identity; Transmuter does not silently transfer Microsoft event ownership.
- To change the Microsoft directory, disconnect the organizer first, save the
  new Directory ID, and complete fresh consent. Saving a changed directory
  cancels and scrubs unfinished authorization attempts.
- Review the Entra enterprise application's sign-in, consent, and audit logs as
  part of periodic access certification. Rotate client secrets before expiry.

## 9. AI and integration controls

AI features are advisory and must degrade gracefully. Database writes require a human checkpoint. Do not place personal information in prompts sent to external models. Confirm Langfuse tracing and integration secrets through environment configuration; never paste secrets into a guide, issue, or browser form not designed for secrets.

### 9.1 Copilot action ledger and human confirmation

Copilot write suggestions are durable drafts in `ai_copilot_actions`. The
authenticated user must choose **Confirm action** or **Reject**. Confirming
rechecks tenant, user, permission, expiry, payload integrity, and guardrails,
then claims the draft exactly once before calling the normal business service.
Rejecting records `cancelled` and changes no initiative, milestone, risk, KPI,
cost, or financial value. Failed execution is recorded as `failed` without
storing a sensitive downstream error message.

ACME example:

1. Maya asks Copilot, “Create a milestone called Invoice sample validation for
   ACC-101 by 2026-08-31.”
2. Copilot shows the target, date, and guardrails as a draft. At this point no
   milestone exists.
3. Maya reviews the initiative and selects **Confirm action**. One milestone is
   created and the ledger records the result. Repeating confirmation returns a
   conflict and does not create a duplicate.
4. For a second proposed milestone, Maya selects **Reject**. Its ledger status
   becomes `cancelled`; no operational record is written.

Administrators should investigate repeated `failed`, integrity-check, or
permission failures. Do not grant browser users direct insert/update access to
the action ledger; its write path deliberately uses the reviewed backend
service role.

### 9.2 Financial semantic roles

Metric labels and tenant keys may change, but reporting meaning is bound by the
unique active `semantic_role`. The canonical roles used by current portfolio
projections include `revenue_uplift`, `gross_profit_uplift`, and
`cost_savings`. Dashboard and Control Tower surfaces show a configuration
warning when required revenue or gross-profit roles are missing.

Example: ACME may rename **Gross Profit Uplift** to **Validated Contribution
Uplift** and change its tenant key. Keep `semantic_role =
gross_profit_uplift`; the same values continue to feed benefits and variance.
If the metric is deleted, recreate or rebind one active metric to that role
before relying on portfolio reports. Two active metrics cannot hold the same
role.

## 10. Administration validation checklist

- A viewer can read dashboards but cannot publish layouts or edit financial records.
- An initiative owner can update assigned initiatives but not unrelated ones.
- Finance can enter and validate benefits and costs under Financial Operations.
- Required dashboard widgets remain visible.
- Personal layout reset falls back to the role or system layout.
- All money retains four-decimal precision in storage and string representation in APIs.
- A second tenant cannot read ACME records.
- Dashboard totals reconcile to the ledger, cost lines, and selected filters.
- Every gate decision, target lock, rebaseline, and shared-cost posting has an accountable audit trail.

## 11. Troubleshooting

| Symptom | Check |
|---|---|
| Initiative creation is blocked | Complete every first-run setup item |
| User cannot see a page | Role, permission, dashboard allowed roles, and invitation state |
| Financial total appears wrong | Currency, fiscal year, scenario, category, as-of date, and initiative financial scope |
| Layout will not publish | User must be Transformation Office or tenant administrator; required widgets must remain visible |
| Dashboard has no actuals | Benefit/cost actual records, validation status, and selected period |
| Connect Microsoft 365 is disabled | Read **Deployment readiness** first. If the platform application is not ready, give the environment operator its safe configuration code; they verify the protected application credential and encryption key. If the tenant directory is missing, enter it in the tenant-owned form. |
| Tenant directory required | Copy the **Directory (tenant) ID** from the customer's Microsoft Entra overview into **Admin → Microsoft 365 → Microsoft Entra directory**, then save it. Do not enter a domain name, `common`, or `organizations`. |
| Microsoft reports “Need admin approval” | Entra administrator must review the declared delegated permissions and the directory's consent policy; do not broaden scopes as a workaround. |
| Authorization returns `consent invalid` | Confirm the correct Entra tenant and application, organizer identity, complete consent, and unchanged callback URI, then reconnect. |
| Connector says reconnect required | Use **Admin → Microsoft 365 → Reconnect organizer**; verify consent was not revoked and the environment fingerprint did not change unexpectedly. |
| Teams invitation fails | Confirm a connected organizer, attendee records, organizer calendar/Teams license, Conditional Access, and calendar/meeting policy. Native meeting work remains available. |
| Transcript is not available | Confirm the invite was synchronized, transcription was enabled and completed, the organizer owns the online meeting, Microsoft processing has finished, and transcript policy permits access. Retry later or import reviewed `.txt` text. |
