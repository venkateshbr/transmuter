# ACME Full Platform Demo Runbook — Business User Walkthrough

Last reviewed: 2026-08-24
Environment: **dev** — `https://transmuter-dev.ishirock.tech`
Tenant: **Acme Global Manufacturing** (slug `qa-e2e-20260712-acme-global-manufacturing`)
Validated by: real-browser walkthrough of all 25 platform screens plus the 20-scenario
ACME acceptance suite on deployed commit `74bc297` (2026-08-24). All figures in this
runbook were reconciled against the `transmuter_dev` database on the same day.

> No credentials are included in this runbook. Presenter sign-in uses the ACME
> `transformation_office` administrator stored in the local, gitignored
> `credentials.json` (`five_tenant_fixture.tenant_admins.acme`).

---

## 1. What you are demonstrating

Transmuter is a multi-tenant **enterprise transformation office platform**. The one-line
story for a business audience:

> "ACME runs a $20M-revenue manufacturing business and has committed to a transformation
> programme of ten initiatives. Transmuter is where that programme is planned, financially
> governed, delivered, and proven — from the first baseline through locked bankable plans
> to realized benefits on the P&L."

The demo arc has five acts:

| Act | Question it answers | Screens |
|---|---|---|
| 1. The portfolio | What are we doing and is it healthy? | Operational Dashboard, Initiative Pipeline |
| 2. The money story | What is it worth and where does the value come from? | Financial Dashboard, Initiative detail, Investments & Payback |
| 3. Governance & credibility | Why should the board believe these numbers? | Benefits Register, Bankable Plan, Waterline, Gate Approvals |
| 4. Proof of realization | Are we actually getting the money? | Benefit Tracking, Control Tower, Shared Costs |
| 5. The operating rhythm | How do we run this every week? | Meetings, Roadmap, Action Items, KPIs/Risks, AI copilot |

Total time: 45–60 minutes at a comfortable pace. A 15-minute executive cut is marked
with ★ on the segments below.

---

## 2. Pre-demo checklist (10 minutes, do this every time)

1. **Health.** Open `https://transmuter-dev.ishirock.tech/api/health` — expect
   `{"status":"ok", …}`.
2. **Sign in** at `/auth/login` as the ACME transformation-office administrator. Wait for
   the **Operational Dashboard** heading before navigating anywhere else (role profile
   hydration).
3. **Canonical data check** — the numbers your whole demo depends on:
   - Operational Dashboard: **10 active initiatives**, 0 red.
   - Admin → Strategic Parameters: **5 workstreams** (Automation, Commercial Growth,
     ERP & Data Platform, Offshoring & Operating Model, Procurement & Supply Chain),
     5 business units, 2 markets, 1 theme, 4 tags.
   - Financial Dashboard with year filter **2028**: Total Benefits **$9,182,000**,
     Recurring Costs **$800,000**, Net Run-rate **$8,382,000**.
   - If you see an 11th initiative with a `TRN-*` code, a 6th workstream, or inflated
     figures ($9.206M etc.), someone left demo artifacts behind: delete the `TRN-*`
     initiative in **Admin → Data Cleanup** (type its code to confirm) and the extra
     workstream in **Admin → Strategic Parameters**, then re-verify.
4. **Known banner.** The Operational Dashboard currently shows a yellow
   *"Financial configuration needs attention — required semantic role is not configured:
   gross_profit_uplift / revenue_uplift"* notice. This is a post-upgrade admin
   configuration task, not a data problem. Either configure the semantic roles in
   **Admin → Financial Configuration** before the session or open with: "the platform is
   flagging its own configuration gap here — that's the governance posture: it never
   hides missing setup."
5. **Microsoft 365 stays disconnected.** Do not press **Sync Invite** or promise Teams
   transcripts. Native meetings, agendas, notes, and AI minutes all work without it.
6. **Do not press "Send Minutes"** during prep — it sends real email.
7. Present at **1440 px** width, browser dev tools closed. A route that redirects or
   shows a retry panel is a stop condition, not an empty state.
8. Rehearse once read-only. Sections 4.16–4.18 (live authoring) are the only parts
   that write data — and section 4.19 removes everything they create.

---

## 3. Concepts you must be able to explain (glossary in demo order)

| Concept | Explain it as… |
|---|---|
| **Tenant** | One customer organization. Every table row is tenant-scoped and enforced by database row-level security — ACME can never see another customer's data. |
| **Original baseline** | The FY2026 "before" picture: **$20.0M revenue / $9.0M gross margin (45%)**, entered once at tenant level and allocated across initiatives so the portfolio always reconciles to the business. |
| **Initiative** | A discrete transformation bet (ENT-001…ENT-010) with an owner, workstream, business unit, stage, financial case, milestones, KPIs, and risks. |
| **Workstream / Business unit / Tag** | The three slicing dimensions. Workstreams = delivery programmes; BUs = where value lands; tags (automation / commercial / offshoring / other) = value levers. |
| **Scenario** | A version of the numbers: `baseline`, `plan_base` (the board case), `plan_high` (upside), `actual`. Every financial figure exists per scenario, so plan vs actual is native, not a spreadsheet merge. |
| **Benefit line** | A named, owned claim of value on an initiative (e.g. "Price realization uplift"), typed as revenue uplift, gross-margin uplift, or cost savings, with confidence and monthly phasing. |
| **Cost line** | One-off (implementation) or recurring (run-rate) cost with category taxonomy. One-off investment is always reported separately from run-rate value — never netted. |
| **Value bridge** | The EBITDA walk: Benefits (GM uplift + cost savings) minus recurring costs = **net run-rate value**. FY2028: $9.182M − $0.800M = **$8.382M**. |
| **Bankable plan** | An immutable, governance-approved snapshot of an initiative's value case, created by a Gate-2 approval. After locking, the plan numbers cannot drift — actuals are tracked against the frozen version. |
| **Benefit ledger / Benefit Tracking** | The realization ledger: monthly locked-plan vs realized-actual rows per initiative (240 rows for ACME). Cumulative locked **$13.802M**, realized **$7.9732M** through 2028-06-30. |
| **Waterline** | Per-workstream locked net run-rate targets ("the line the business has committed to"). Portfolio waterline: locked **$12.602M**, net actual **$7.197M**, variance **−$5.405M**. Immutable lock history is visible on-screen. |
| **Shared cost pool** | Central costs (PMO, platforms, training, advisory) allocated to initiatives by rule — equal split, benefit-weighted, fixed %, or manual. ACME: 4 pools, **$1.45M plan / $1.305M actual**, report-only mode. |
| **Control Tower** | The fully loaded economics view — the only screen that includes allocated shared-cost burden on top of direct costs. |
| **Stage gates** | Five governance gates with configurable criteria; gate approvals move initiatives through Identified → … → Realized and are what triggers bankable-plan locks. |
| **Pressure score** | A deterministic 0–10 delivery-load score (not AI) computed from milestones, dependencies, and slack — the "Portfolio Pressure" gauge. |
| **HITL (human-in-the-loop)** | Every AI-generated write (initiative intake suggestions, meeting minutes) is presented for human review before anything is saved. |

The role model matters to business users: nine tenant roles from `transformation_office`
(full control) through `finance_lead`, `pmo_lead`, `initiative_owner`,
`business_benefit_owner` down to read-only `executive_sponsor` and `viewer`. The API
enforces these — the UI merely hides what you cannot do.

---

## 4. The demo route

Follow the stops in order. **Say** lines are suggested narration; **Show** lines are the
clicks; **Expect** lines are the values that must be on screen.

### Act 1 — The portfolio

#### 4.1 ★ Operational Dashboard (`/dashboard`)
- **Say:** "This is the daily command center — read-only decision intelligence. Entry and
  editing happen in the Operations screens; dashboards never let you accidentally change
  the numbers."
- **Show:** the decision strip (11 → should read **10 active initiatives**, 0 needing
  intervention, gate decisions due), Portfolio Pressure gauge, Pipeline by Stage,
  Risk Heatmap, KPI Pulse, Workstreams × Value Tags matrix, stage-gate waterline widget.
- **Show:** *Customize layout* — drag a widget, cycle its width, then reset. Personal
  layouts persist per user; authorized roles can publish a role default.
- **Expect:** 10 initiatives, 0 red; KPI Pulse listing run-rate savings realized,
  cycle-time reduction, etc.

#### 4.2 ★ Initiative Pipeline (`/initiatives/pipeline`)
- **Say:** "Ten initiatives across two stages, each with a code, owner, workstream, and
  a live value figure."
- **Show:** "10 initiatives across 2 stages"; filter Tag = Automation, then clear; filter
  Workstream = Commercial Growth (3 initiatives: ENT-003, ENT-006, ENT-007), then clear.
  Point out the two ambers: **ENT-005** (ERP) and **ENT-009** (Supply Chain Control
  Tower) — "an honest portfolio always has ambers."
- **Expect:** ENT-001…ENT-010; Export CSV available.

### Act 2 — The money story

#### 4.3 ★ Financial Dashboard (`/financials`)
- **Say:** "One screen answers: what was the business before, what will it be after, and
  how do we get there."
- **Show:** set the year filter to **2028**, Benefits **On**, Actuals **On**.
- **Expect — baseline cards:** FY2026 baseline $20,000,000 revenue / $9,000,000 GM /
  45% margin.
- **Expect — the FY2028 bridge:** Target Revenue **$24,000,000** ($20.0M + $4.0M uplift);
  Total Benefits **$9,182,000**; Recurring Costs **$800,000**; Net Run-rate
  **$8,382,000**.
- **Say:** "$9.182M of benefits splits into margin uplift and hard cost savings; after
  $0.8M of run costs the business keeps $8.382M every year — and the $2.5M one-off
  build cost is shown separately, never netted away."
- **Show:** the cost-category drill-down (Software / Licenses), then the monthly
  plan-vs-actual table — click a 2028 monthly row to open the **contributor drawer** and
  show exactly which initiatives make up that month (ENT-006 will be there). "Every
  number on this page can prove its contributors."
- **Caveat to narrate honestly:** actuals are seeded **through 2028-06-30** (six months),
  so actual columns show roughly half of plan — that is YTD honesty, not a shortfall.
- **Known issue (do not present the card without this):** the *FY2028 Target Gross
  Margin* card currently adds cost savings into the margin bridge (shows ~$18.2M /
  ~75.9% rather than the documented $14.432M / 60.1%) while its own caption says savings
  are excluded. This is logged as a defect. Narrate margin uplift as "$5.432M of the
  $9.182M benefits" and move on, or skip the card.

#### 4.4 Initiative value case — ENT-006 Aftermarket Revenue Growth
- **Show:** Pipeline → open **ENT-006** → Financials tab.
- **Expect:** revenue uplift **$1.10M**, GM uplift **$1.05M**, recurring cost **$0.05M**,
  net EBITDA impact **$1.00M**, one-off **$0.25M**. Named benefit lines: *Price
  realization uplift*, *Discount leakage reduction*.
- **Say:** "Value is never a blob — it is named benefit lines with owners, confidence,
  and monthly phasing, and cost lines with a taxonomy. This is what finance signs."
- **Show:** the initiative's Annual Baseline (its allocated slice of the $20M/$9M) and
  the locked-baseline indicator; milestones / KPIs / risks tabs for delivery evidence.

#### 4.5 ★ Investments & Payback (`/financials/investments-payback`)
- **Expect:** one-off investment **$2,500,000**, portfolio net run-rate **$8,382,000**,
  payback ≈ **3.6 months** (2.5 / 8.382 × 12).
- **Say:** "Portfolio-level investment discipline: every initiative's build cost against
  its annual value, with payback ranked. This is the CFO's screen."

### Act 3 — Governance and credibility

#### 4.6 Benefits Register (`/financials/benefits-register`)
- **Say:** "Every benefit claim in the portfolio, its validation status, and its owner.
  Benefits are *submitted* by initiative owners and *validated* by the benefit owner /
  finance — segregation of duties is built in."

#### 4.7 ★ Bankable Plan (`/financials/bankable-plan`)
- **Say:** "When a value case passes Gate 2, the platform freezes it into an immutable
  bankable plan. Plans can only be superseded by a governed re-baseline — ENT-005 is on
  bankable **v2** precisely because its ERP case was re-baselined through governance,
  with the audit trail intact."
- **Show:** plan versions and the locked snapshot values; note post-lock rules (plan
  structure frozen, actuals still editable — a lock is not a period close).

#### 4.8 ★ Waterline & Target Locks (`/financials/waterline`)
- **Expect (portfolio):** locked net run-rate **$12,602,000** (cumulative FY27+FY28),
  net actual **$7,197,200**, variance **−$5,405,000**. Per-workstream locks:
  Automation $2.775M, Commercial Growth $3.268M, ERP & Data Platform $0.687M (v2),
  Offshoring & Operating Model $2.600M, Procurement & Supply Chain $3.272M.
- **Show:** the **Lock history — immutable snapshots** panel (e.g. Automation v1
  $2,775,000, locked Aug 5). "Once locked, the target line cannot be quietly moved.
  The variance is real and it is red — that is the point."
- **Say:** "The waterline is the number the business has *committed* to. Everything
  below it must fight its way above through governance."

#### 4.9 Gate Approvals (`/pmo/governance`)
- **Show:** the five stage gates, per-gate criteria (10 seeded criteria across G1–G5),
  submission → decision workflow. Gate 5 is intentionally not blanket-approved —
  realization must be earned.

### Act 4 — Proof of realization

#### 4.10 ★ Benefit Tracking (`/financials/benefit-tracking`)
- **Expect:** cumulative locked baseline **$13,802,000**; realized **$7,973,200**;
  variance **−$5,828,800** (gross, before run costs — the Waterline's −$5.405M is the
  *net* variance; be ready to explain the difference).
- **Say:** "This is the realization ledger — 240 monthly rows, initiative by initiative,
  locked plan vs what actually landed. CSV import is supported for actuals from the
  ledger close."

#### 4.11 Shared Costs (`/shared-costs`)
- **Expect:** four pools totalling **$1.45M plan / $1.305M actual**: Group technology &
  data platform $650K (benefit-weighted), Transformation PMO & benefits office $400K
  (equal split), Shared change & training $220K (manual amounts), Central advisory
  $180K (fixed percentage).
- **Show:** an allocation preview → the run lifecycle (preview / approve / lock / void)
  and the reporting toggles (Control Tower **on**, Portfolio Financials **off**,
  Bankable Plan **off**, report-only posting).
- **Say:** "Central costs get allocated by policy, not argument — and the tenant decides
  which reports carry the burden."

#### 4.12 ★ Executive Control Tower (`/reports/control-tower`)
- **Say:** "The fully loaded view: direct costs *plus* allocated shared costs against
  realized value — the only screen that burdens initiatives with their share of central
  spend. Arithmetic is computed by the backend, not the browser."
- **Show:** variance statuses per initiative; realization notes.

### Act 5 — The operating rhythm

#### 4.13 Operations hubs (`/operations/transformation`, `/operations/financial`, `/operations/governance`)
- **Say:** "Dashboards decide; Operations screens do. Every entry and maintenance
  workflow lives here — benefit ledger, bankable plans, waterline locks, shared costs,
  gate approvals, meetings."

#### 4.14 Roadmap & delivery evidence (`/progress/roadmap`, `/progress/action-items`, `/progress/status-updates`)
- **Show:** the dependency-aware Gantt (Roadmap Explorer), milestone dependencies,
  action items, and submitted status updates feeding the dashboard's Recent Activity.

#### 4.15 KPIs & Risks (`/pmo/kpis`, `/pmo/risks`)
- **Show:** KPI pulse with on-track markers; the risk heatmap with auto-rated
  likelihood × impact. Around 22 risks are seeded across the portfolio.

#### 4.16 Live authoring with AI + HITL (`/initiatives/new`) — *optional, writes data*
- **Show:** "Create initiative with Transmuter": fill the guided intake (name it
  `Client Demo Margin Recovery <date>`, workstream Commercial Growth, BU Commercial,
  tag commercial), generate AI suggestions, and land on the **HITL Review** step —
  edit a suggested KPI, accept a risk, then create.
- **Say:** "The AI proposes; a human approves every write. The initiative gets the next
  `TRN-*` code and appears in the live pipeline immediately."
- **Show (financial scope):** add its FY2026 annual baseline ($3.0M revenue / $1.35M GM),
  one benefit line (*Regional price realization uplift*, GM uplift, confidence 80,
  $120K base / $150K high, spread 2027-01→2027-12) and one recurring cost line
  (*Pricing analytics subscription*, Software / Licenses, $12K spread across 2027).

#### 4.17 Meeting command center (`/meetings`) — *optional, writes data*
- **Show:** create the weekly series `ACME Saturday Value Steering - <date>` (Saturday
  09:00, 60 min, scope All, linked to ENT-005), open the session, add agenda-scoped
  notes and action items, generate **AI draft minutes**, review, complete.
- **Say:** "Minutes claims are grounded to the actual notes — the AI cannot invent
  decisions. And this all runs natively; Teams integration is a separate, tenant-owned
  consent that is deliberately disconnected in this environment."
- **Do NOT** press Send Minutes or Sync Invite.

#### 4.18 People & access (`/people`, then Admin → Access Control)
- **Show:** ten user cards — the nine-role operating model plus the admin. If time
  allows, sign in as the **viewer** persona in a second browser profile: no Admin, no
  Shared Costs, no initiative creation; the same request via API returns 403.

#### 4.19 ★ Cleanup — *mandatory if you ran 4.16/4.17*
- **Show:** **Admin → Data Cleanup** → select the `TRN-*` demo initiative → type its
  code → Delete ("Deleted TRN-XXX." toast). For the meeting series, use the meeting
  cleanup with confirmation phrase `DELETE MEETINGS`.
- **Verify:** Pipeline shows "10 initiatives"; Meetings is empty; Financial Dashboard
  (2028) shows $9,182,000 / $800,000 / $8,382,000 again.
- **Say:** "Deterministic cleanup is itself a feature — demo tenants return to a
  governed canonical state."

---

## 5. The numbers card (print this)

| Figure | Value |
|---|---|
| FY2026 baseline | $20.0M revenue / $9.0M GM / 45% |
| FY2028 revenue uplift → target revenue | $4.0M → **$24.0M** |
| FY2028 GM uplift (documented) | $5.432M |
| FY2028 cost savings | $3.750M |
| FY2028 Total Benefits | **$9,182,000** |
| FY2028 recurring costs | $800,000 |
| FY2028 Net run-rate value | **$8,382,000** |
| One-off investment (separate) | $2,500,000 → payback ≈ **3.6 months** |
| FY2027 ramp (benefits / recurring / one-off / net) | $4.62M / $0.40M / $2.50M / $4.22M |
| Locked benefit baseline (Benefit Tracking) | **$13,802,000** |
| Realized through 2028-06-30 | **$7,973,200** (gross variance −$5.8288M) |
| Waterline locked / actual / variance | **$12.602M / $7.197M / −$5.405M** |
| Shared cost pools | 4 pools, $1.45M plan / $1.305M actual |
| Actuals seed multipliers (for "why ~90%?" questions) | FY28 actual ≈ 88–92% of plan by design |

Quick formulas: Net run-rate = Benefits − Recurring; Waterline = cumulative FY27+FY28
net (don't add it to the FY28 $8.382M); Benefit-Tracking variance is gross,
Waterline variance is net.

---

## 6. Q&A bank (what business users actually ask)

1. **"Who typed all these numbers in?"** Initiative owners enter benefit/cost lines and
   monthly values; finance validates; gates lock. Nothing on a dashboard is hand-typed —
   it all projects from the same metric-value model.
2. **"Can I change a locked plan?"** Only through a governed re-baseline that creates a
   new version with an audit trail (show ENT-005 v2).
3. **"Why are actuals only half of plan?"** Actuals are seeded through 2028-06-30 —
   six months of a twelve-month year.
4. **"Is the AI writing to our data?"** Never without human approval — every AI write
   goes through a HITL confirmation, and all agent actions are audited.
5. **"What about our other divisions seeing this?"** Row-level security at the database
   plus tenant-scoped claims in every token; cross-tenant reads are structurally
   impossible, and role permissions are enforced server-side.
6. **"Where do central PMO costs go?"** Shared cost pools, allocated by policy, visible
   in Control Tower; the tenant chooses which reports carry the burden.
7. **"What happens when we sign up for real?"** Public signup → Stripe checkout →
   automatic tenant provisioning → the same setup checklist ACME shows as 7/7 complete.

---

## 7. Troubleshooting during a demo

| Symptom | Cause / fix |
|---|---|
| Route redirects to dashboard | Role hydration not finished — wait for the dashboard heading after login, then retry. |
| "11 initiatives" / inflated financials | Leftover `TRN-*` artifact — Admin → Data Cleanup (section 2.3). |
| Yellow semantic-role banner on dashboard | Known post-upgrade config gap (section 2.4). |
| Payback shows "data unavailable" + Retry | API failure, not zero — retry once; if persistent, stop the financial segment. |
| Contributor drawer empty on an annual row | Open a **monthly** row (e.g. 2028-M01); annual "broader period" rows don't expose contributors. |
| Wrong currency or empty screen | You are in the wrong tenant or a filtered view — check Profile and clear filters. |
| Sync Invite errors | Expected — Microsoft 365 is deliberately disconnected in dev. |

---

## 8. Provenance

- Canonical fixture: `apps/api/scripts/seed_five_tenant_transformation_program.py`
  (initiatives ENT-001…ENT-010 defined in `multi_tenant_transformation_profiles.py`).
- Browser acceptance: `apps/web/e2e/acme-guide-full.spec.mjs` (20 scenarios, one headed
  session, real UI + API).
- Deep-dive companions: `acme-transformation-office-detailed-setup-and-demo-guide.md`
  (setup sequences), `acme-dashboard-and-reporting-user-guide.md` (calculation
  boundaries and reconciliation runbook), `acme-transformation-office-management-runbook.md`
  (weekly/monthly/quarterly cadences).
