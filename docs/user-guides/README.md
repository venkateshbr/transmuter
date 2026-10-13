# Transmuter User Guides

Last reviewed: 2026-08-10

The published guide set is intentionally consolidated into four documents:

| Audience | Canonical guide |
|---|---|
| Platform, tenant, Transformation Office, finance, and governance administrators | [Administration Guide](transmuter-administration-guide.md) |
| Portfolio, PMO, finance, workstream, initiative, benefit-owner, sponsor, and viewer users | [User Operations Guide](transmuter-user-operations-guide.md) |
| Anyone interpreting, customizing, reconciling, or exporting dashboards | [Dashboard and Reporting Guide](transmuter-dashboard-reporting-guide.md) |
| Platform administrators, product owners, architects, developers, testers, and support engineers tracing implementation | [Platform Design and Traceability Guide](transmuter-platform-design-guide.md) |

The three operating guides use the same ACME Industrial Services worked example
so setup, operation, and reporting can be followed end to end without translating
between incompatible demo tenants. The design guide supplements them with a
source-derived feature-to-UI-to-API-to-database map of the complete platform.

The internal [August 2026 Platform Audit and Remediation Plan](platform-audit-remediation-aug-2026.md)
records the point-in-time architecture, security, data, operations, testing,
user-experience, documentation, and product-gap assessment. It is an
implementation-planning artifact for platform administrators and delivery
roles, not an additional end-user operating guide. Its active remediation
roadmap is deliberately limited to existing functional behavior that can be
implemented and accepted in development; production work and product expansion
are deferred.

The Administration Guide now includes the governed metric lifecycle: discard an
unsaved row, hide a used metric, or permanently delete an unused custom metric
after dependency review and exact-key confirmation. The detailed financial
configuration reference remains linked for administrators who need every
blocker category and the worked `warehouse_hours_saved` example.

For Microsoft 365, the Administration and Platform Design guides describe the
currently shipped **Transmuter-managed multitenant application** model. The
application/client credential is common to one Transmuter environment; each
customer retains its own Entra Directory ID, local enterprise application
(service principal), consent, organizer and encrypted tokens. Customer-managed
app registrations (BYOA) are a deferred enterprise option tracked in GitHub
issue [#546](https://github.com/venkateshbr/transmuter/issues/546), not a field
or workflow available in the current Admin UI.

Older ACME, Ishirock, financial walkthrough, remediation, and validation documents remain in the repository as historical/reference material. They are no longer published in the in-product guide catalog and must not be treated as the current operating instructions when they conflict with these four guides.

Scope clarification (2026-08-24): the ACME guides serve a second, still-active purpose as the **internal validation and demo specification** for the canonical dev demo tenant — `acme-guide-full.spec.mjs` and the acceptance runbooks assert against their documented values. For product operating instructions the four published guides win; for the ACME fixture's expected state and demo flow, the ACME guides (and `acme-full-platform-demo-runbook.md`) are authoritative.

The [local release browser validation](local-release-guide-browser-validation.md),
linked to issues #600/#607, maps these four guides to native headed Chrome
journeys, real API gates, evidence paths and explicit provider limitations.

The opt-in [local Stripe regression](../team/STRIPE_ONBOARDING_E2E_REGRESSION.md)
passed the real hosted test checkout, chosen-password login and exact-slug
tenant deletion on 2026-10-13. This is isolated sandbox evidence; remote
deployment, production billing and Microsoft connected acceptance remain
separate. Provider identifiers and browser evidence stay in ignored scratch
artifacts.
