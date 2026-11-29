# Template Review — "Technology Cost Takeout Levers.xlsx"

Review date: 2026-10-18
Reviewer: Claude (Fable 5.1), for the Transmuter product owner
Source: `review/2026-10-18/input/Technology Cost Takeout Levers.xlsx` (gitignored; client workbook, 6.5 MB, 28 sheets)
Scope requested: the Cost Baseline sheet, the lever register, and the individual lever sheets. Business-plan sheets ("BP27 …", "2027 Tech Run Costs"), CMDB/service-catalogue extracts and the AppCost sheet were treated as upstream source data only.

> Client-confidential content (owner names, vendor-level amounts, hypotheses) is deliberately not reproduced here. This document describes structure, semantics and arithmetic so the product can be designed; it is an internal engineering input, not a client deliverable.

---

## 1. What the workbook is

The workbook is an A&M cost takeout working model. It takes a flattened technology run-cost baseline (one fiscal year, one currency), maps every baseline line to exactly one takeout lever, sizes each lever top-down (percentage range on the mapped baseline) and bottom-up (sub-lever mechanisms on subsets of the same lines), nets out overlaps and in-flight initiatives, and links levers to an external "Master Initiative Tracker" (MIT) that holds the client's actual initiatives and stage gates.

It is therefore not just a template for a cost baseline. It is a complete **opportunity-identification and sizing workflow** that sits *in front of* an initiative tracker, which is exactly the hop Transmuter does not have today: Transmuter starts at the initiative.

```
Source ledgers (monthly forecasts, FX, CPI)
        │  flatten to one FY, one currency, add IDs and taxonomies
        ▼
Cost Baseline (tblBaseline, 315 lines, 24 columns)
        │  1:1 mapping of every line to a lever (tblLeverMap)
        ▼
Lever register (16 primary levers + 7 business-held levers)
        │  top-down sizing: baseline × low% / high%; mid = average
        ├──► Lever one-pagers: bottom-up sub-levers, savings treatment,
        │    counts-to-target netting, timing triggers, overlap notes
        └──► Links to in-flight initiatives (external MIT, stage gates L0–L5)
                 │
                 ▼
        Initiative tracker (not in this workbook; Transmuter's natural home)
```

## 2. Sheet inventory

| Sheet | Role | In scope | Notes |
|---|---|---|---|
| `Cost Baseline` | The baseline table (`tblBaseline`), 315 lines × 24 columns | Yes | Header on row 5, data rows 6–318, adjustment row 319, total row 320 |
| `GSD Initiatives` | Lever register (rows 8–25) and cost-line-to-lever mapping table `tblLeverMap` (rows 30–207) | Yes | Drives all lever sizing |
| `L01` … `L16 …` | One lever one-pager per primary lever | Yes | L01 is hidden; the other 15 are visible; layouts vary slightly |
| `B1–B7 Business-held Tech` | Seven levers over technology spend held outside the tech function | Yes | Same sizing columns plus narrative columns |
| `Lists` (hidden) | Controlled vocabularies: initiative categorisation, simplification lever, stage gates with sort order, vendor list | Yes | Backs the data validations and named ranges `Category`, `RS_Lever`, `StageSort` |
| `▶ SOURCES` | One-line description of the feeds | Context | "2027 Tech Run Costs · BP27 Tech outside of tech · Procurement Review imports · App / CMDB / Service Catalogue reference" |
| `2027 Tech Run Costs` | Upstream source: 177 tech-held lines with 36 monthly forecast columns (Jan-27 to Dec-29), BP27/BP28/BP29 totals, FX code, CPI % | Source only | Shows what is lost by flattening (see §3.4) |
| `BP27 Tech outside of tech` | Upstream source for the 137 business-held lines | Source only | Out of scope per request |
| `Cost Actions w.c. 070926` | Weekly action list keyed by MIT initiative IDs | Context | All lookups resolve to "Not in MIT" because the MIT workbook is external |
| `Tool Rationalisation` (hidden) | Capability-cluster overlap analysis feeding L01 | Context | |
| `AppCost`, `CMDB Applications Scope`, `Service Catalogue Scope` | Reference extracts | Out of scope | CMDB sheet has a formatted range to row 1,048,456 and must never be loaded naively |

## 3. The Cost Baseline sheet

### 3.1 Column model

The header row groups the 24 columns into five bands. This grouping is a good starting point for a canonical schema.

| Band | Columns | Semantics |
|---|---|---|
| Identification & source | `Baseline ID` (T-001…T-177 tech-held, B-001…B-136 business-held, B-ADJ), `Cost Location` (two values: tech-held vs business-held), `Source Sheet`, `Source Row` | Stable line identity and lineage back to the source extract |
| Attributes (from source) | `Cost Centre` (81 distinct codes), `Cost Centre Name or BU` (19), `GL Account` (9 distinct; mixed int/text typing), `Service Area or Category` (19, inconsistent casing between the two sources), `Platform or Department` (79), `WBS Element` (177, tech-held only), `Cost Line` (free text, 224 distinct), `Application` (127, 48% filled), `Vendor` (113, 54% filled), `Service Owner` (31; **person names**), `Business Unit` (21, includes multi-value strings such as "Customer, T&T"), `Cost Layer` (12, 42% filled), `Cost Category` (10), `Functional Area` (8) | Three overlapping taxonomies coexist: the source's own hierarchy (service area / platform / cost layer), the consulting taxonomy (`Cost Category`, `Functional Area`) and the organisational one (cost centre / BU) |
| Financials | `BP27 2027 (AUD)` | A single annual amount for one fiscal year in one currency; two formula cells (adjustment and total) |
| Contract (run costs) | `CPI pct in BP27` (numeric with stray text such as "N/A"), `Next Renewal Date` (datetime with stray text), `Accrual Type` (10 values) | Timing triggers used by the levers ("at renewal") |
| Recon | `Recon Flag` (OK / Business-held / No vendor in BP27 / Vendor not in procurement review / Control-total adjustment), `Recon Vendor` | Reconciliation of the baseline to the business plan and to the procurement review |

### 3.2 Facts worth designing for

- 315 lines; 177 tech-held, 137 business-held, 1 control-total adjustment line that reconciles the business-held subtotal to the plan total.
- Every tech-held line maps to exactly one primary lever; no tech line is unmapped and no line is mapped to two levers. Business-held lines are sized separately on the B1–B7 sheet. The platform must support both "one line → one lever" and "one line → many sub-levers" (see §5.2) without double counting.
- The `Cost Category` field has a long tail: one category carries 74% of lines. Taxonomy quality varies by source.
- Dirty typing is normal: numbers stored as text, percentages as strings with notes, "TBC" and "N/A" in date columns, multi-value cells. An importer that rejects rows on first error will reject most real ledgers; it must coerce, flag and let the user fix.
- The baseline is a **snapshot of a plan year**, not actuals. Scenario (`Actual` / `Budget` / `Forecast` / `Plan`) must be a first-class attribute of a baseline version.

### 3.3 Data sensitivity

- `Service Owner` holds employee names on 99% of lines; `Platform or Department` and `Cost Centre Name` can identify small teams. Under Transmuter's rules none of this may reach an external model unmasked; and a general enterprise ledger will additionally carry payroll lines and personal vendor names (contractors), which must never leave the tenant boundary in raw form.
- Vendor names and contract renewal dates are commercially sensitive but are business attributes, not PII; they are what the AI needs to reason about levers. The masking boundary therefore needs to be field-aware (people → tokens; vendors → allowed; free text → scanned), not a blanket redaction.

### 3.4 What the flattening loses

The source sheet `2027 Tech Run Costs` holds, per line, 36 monthly forecast values across three fiscal years, an FX code (USD lines exist), a CPI uplift and the BP27/BP28/BP29 annual totals. The baseline keeps only the FY27 AUD total. A platform import should keep the monthly, multi-year and currency detail (it already exists in the client's extract) so phasing, renewal timing and FX sensitivity can be modelled instead of re-keyed later.

## 4. The lever register (`GSD Initiatives`)

### 4.1 Header block

- Addressable spend = the sum of the tech-held source lines (not the whole baseline). Business-held spend is tracked separately as a second addressable pool.
- "Mapped to levers" and "Unmapped" control totals; a check cell "Tech Baseline IDs missing from mapping" = 0.

### 4.2 Lever table (one row per lever, 16 rows)

| Column | Type | Derivation |
|---|---|---|
| `#` | Lever code `L01`…`L16` | Key; referenced by validations and one-pagers |
| `Lever Name`, `Initial Hypothesis` | Text | Human authored |
| `Gross Potential Baseline` | Currency | `SUMIFS(tblLeverMap[amount], tblLeverMap[GSD Lever], code)` |
| `# Cost Lines` | Integer | `COUNTIFS(...)` |
| `Opportunity Low %`, `Opportunity High %` | Percent inputs | Expert judgement per lever (5%–50% range observed) |
| `Opportunity Low ($)`, `High ($)` | Currency | baseline × percentage |
| `Opportunity Mid ($)` | Currency | simple average of low and high |
| `Mid as % of Addressable` | Percent | mid ÷ addressable spend |
| `Complexity (H/M/L)` | Enum | Input |
| `Time to Value` | Free text ("6–12 months (true-up / renewal)") | Input; not machine readable |
| `Bottom-up Mid – Lever Sheet` | Currency | Link to the one-pager total (populated for one lever only) |
| `Variance: Top-down Mid vs Bottom-up` | Currency | Difference |

Totals row: sums, blended low/high percentages, mid as % of addressable (≈13% in this workbook).

### 4.3 Cost line → lever mapping (`tblLeverMap`, 177 rows)

`Baseline ID` (key) · `Vendor`, `Cost Line`, amount (all `XLOOKUP` from `tblBaseline`) · `GSD Lever` (input, validated against the lever codes) · `Lever Name` (lookup, "Unmapped" fallback) · `MSP Tooling Model`, `Seat Driver`, `Savings Treatment` (inputs used by the managed-services lever).

This table is the single most important structure in the workbook: it is the **traceability join** between baseline and opportunity, and it is what makes every lever amount auditable. In the platform it becomes a first-class relation, not a derived view.

## 5. The lever one-pagers (`L01`–`L16`)

### 5.1 Layout

Every sheet follows the same skeleton (row positions vary by one or two rows between sheets, and L01 differs more because it was superseded by the hidden Tool Rationalisation analysis):

1. **Header** (rows 1–4): title built by formula from the register; `Lever code`; back-link; drill-down link.
2. **LEVER SUMMARY (AUD)** (rows 6–8): `Gross Baseline`, `# Cost Lines`, `Opportunity Low / Mid / High`, `Mid % of Addressable` (all looked up from the register), plus three fields that only exist here: `EA L3+ Benefit` (benefit already committed by in-flight initiatives at stage L3 or later), `EA L0–L2 Pipeline` (early-stage pipeline value) and `Remaining Addressable` (what is left for the lever after netting the above), then `Complexity` and `Time to Value`.
3. **SUB-LEVERS & OPTIMISATION CONSIDERATIONS (bottom-up sizing)** (from row 12/13): 5–16 sub-levers per lever, 138 in total across the 16 sheets.
4. **COST LINES IN SCOPE (live from Cost Baseline)**: the lines mapped to the lever, with `Next Renewal Date`, `MSP Tooling Model`, `Seat Driver`, `Savings Treatment`.
5. **LINKED EA INITIATIVES (Master Initiative Tracker)**: `Initiative ID`, `Name`, `Owner`, `Vendor Impacted`, `Stage Gate`, `Stage Group`, `Benefit 2027`. In the copy reviewed these cells are `#REF!` because the MIT is a separate workbook.

### 5.2 Sub-lever table (the bottom-up model)

| Column | Semantics |
|---|---|
| `#` | Sub-lever code `2a`, `2b`, … |
| `Sub-lever`, `Mechanism` | What and how |
| `Cost Lines in Scope (Baseline IDs)` | Comma-separated list of baseline IDs — a many-to-many link typed as text |
| `Scope BP27` | Sum of the listed lines (hand-keyed in most sheets, not a formula) |
| `Low %`, `High %` | Inputs; `Low $`, `High $` = scope × %; `Mid $` = average |
| `Savings Treatment` | Controlled vocabulary (observed): True saving (90), Cost avoidance (8), Cost shift net off MSP price (3), No saving – control, Enabler – no saving, Dependency – no saving, Cost avoidance + true saving, Partial |
| `Counts to BP27 Target?` | Netting rule: Yes (75), No – track separately (8), Partial (4), Yes – net only (3), No – within tower price / No – overlaps 3d / No – overlaps 12a / No – enabler for 5a–5d … (free-text overlap references) |
| `Timing / Trigger` | Free text tied to renewal dates and contract events |
| `Mid Counted to Target` | `IF(LEFT(counts,2)="No",0, IF(counts="Partial", mid/2, mid))` |
| `EA App Rationalisation Link`, `EA Annual Cost Out`, `EA Alignment` | Present on 10 of 16 sheets; links to the client's architecture programme |

Footer: `Total bottom-up` (sums), `Top-down mid` (from register) and the variance between them, with a note that scope columns overlap (e.g. several sub-levers share the same licence agreement line).

### 5.3 What the one-pagers tell us about the required domain model

- A lever has **two independent sizings** (top-down percentage range; bottom-up sum of sub-levers) that are meant to be triangulated, not reconciled by force. The product should store both and show the variance.
- Sub-levers reference **overlapping subsets** of baseline lines; the workbook handles double counting with a free-text `Counts to target` convention and a halving rule for "Partial". A platform must make overlap explicit (line-level allocation share per sub-lever, or a declared "nets against" relation) so totals are provably non-overlapping.
- `Savings Treatment` distinguishes P&L-reducing savings from avoidance, cost shifts and enablers. This maps cleanly onto Transmuter's `benefit_class` (`savings`, `avoidance`, …) and `rollup_type`, and is essential for the value bridge.
- `EA L3+ Benefit`, `EA L0–L2 Pipeline` and `Remaining Addressable` are the bridge from "opportunity" to "initiatives already in the tracker". In Transmuter these are queries over initiatives linked to the lever, grouped by stage gate, not keyed numbers.
- Timing is expressed as text keyed to renewal dates. The baseline already carries `Next Renewal Date`; the product can derive the earliest realistic start per sub-lever and propose a ramp.

## 6. Business-held levers (`B1–B7`)

Same sizing columns as the register (baseline, # lines, low/high %, low/high/mid $, mid as % of pool, complexity, time to value) plus narrative columns the primary levers lack: `Description`, `Business Units / Departments`, `Detailed Steps to Realise Benefits`, `Key Risks / Dependencies`, `Related Primary Lever`, `Related EA Initiatives`, and deck-alignment bookkeeping columns. Totals reconcile to the business-held baseline plus the adjustment line.

Design implication: a lever needs an optional **parent/related lever** relation and the narrative fields (steps, risks, dependencies, owning units) that Transmuter's initiative charter already has (`summary`, `context_problem`, `value_logic`, `dependencies_text`, business units M:N).

## 7. Controlled vocabularies (`Lists`) and their Transmuter equivalents

| Workbook list | Values | Transmuter equivalent today | Gap |
|---|---|---|---|
| Stage Gate (MIT) | L0 Idea, L1 Validate, L2 Plan, L3 Execute, L4 Track, L5 Realise, Do Nothing / No Value, LX Removed from pipeline, Backlog (with sort order) | Tenant `stage_gate_definitions` (5 gates: identified → validated → planned → committed → executing → realized) | Close match; needs an "idea / opportunity" pre-stage and terminal states (do nothing, removed), which a lever status machine can provide without changing initiative stages |
| Initiative Categorisation | Application Rationalisation, Cloud Optimisation, Cost Effective Tool Review, Data Foundations, Operating Model, Operational Performance, Service Optimisation, Third Party Spend | `initiatives.theme` / `tag` (free text since `202606010004`) | Needs a tenant-managed lever-type taxonomy (seedable) |
| Simplification Lever | AI & Agentic Capability, Automation, Lean Process Thinking, Lower Cost Solutioning, Rationalisation | `initiatives.tag` | Same |
| Vendors in Cost Baseline | 113 vendors | None | A vendor dimension is required |
| Complexity H/M/L | — | `priority` is the nearest field | Needs its own attribute |

## 8. The sizing arithmetic the platform must reproduce (and improve)

Reproduce exactly (so a migrated workbook reconciles):

```
addressable_pool          = Σ baseline lines in pool (tech-held / business-held)
lever.gross_baseline      = Σ amount of lines mapped to lever
lever.low_amount          = gross_baseline × low_pct
lever.high_amount         = gross_baseline × high_pct
lever.mid_amount          = (low_amount + high_amount) / 2
lever.mid_pct_addressable = mid_amount / addressable_pool
sublever.scope            = Σ amount of lines in sub-lever scope
sublever.low/high/mid     = scope × pct (mid = average)
sublever.counted_to_target= 0 if counts_to_target starts with "No"
                          = mid / 2 if "Partial"
                          = mid otherwise
lever.bottom_up_mid       = Σ sublever.counted_to_target
lever.variance            = top_down_mid − bottom_up_mid
lever.remaining_addressable = mid_amount − in_flight_L3plus_benefit − pipeline_L0_L2
```

Improve (gaps in the spreadsheet that the product should close):

1. **Phasing and ramp**: there is no benefit by fiscal year, only "time to value" text. Transmuter's monthly `financial_metric_values` can hold a ramp derived from renewal date + ramp profile.
2. **One-off cost to achieve**: absent. Needed for net value, payback and the existing investments-payback report.
3. **Confidence**: only complexity exists. Transmuter has `benefit_confidence`; the AI should propose it with rationale.
4. **Overlap**: replace free-text "overlaps 3d" with structured allocation (share of each line per sub-lever) and a validation that no line's allocated share exceeds 100% within a lever.
5. **Multi-year, multi-currency**: carry source monthly values and FX code; size in the line's currency and report in the tenant reporting currency.
6. **Versioning**: the baseline is a point-in-time snapshot ("BP27 2027"); the product needs baseline versions with a diff, so a lever's sizing can be re-based when the ledger is refreshed.
7. **External tracker links**: the `#REF!` MIT links are the strongest argument for doing this inside Transmuter, where lever → initiative is a foreign key and stage gates are live.

## 9. Strengths and weaknesses of the spreadsheet approach

Strengths to preserve:
- Line-level traceability (every dollar of opportunity points to baseline IDs).
- Top-down and bottom-up triangulation with an explicit variance.
- Savings-treatment and counts-to-target taxonomy that stops avoidance and cost shifts polluting the P&L target.
- Reconciliation to the business plan with control totals and recon flags.
- Renewal dates as the timing backbone.
- Netting against in-flight initiatives by stage.

Weaknesses the product should remove:
- Single year, single currency, no phasing, no cost-to-achieve, no confidence.
- Manual 1:1 mapping of 177 lines and hand-keyed sub-lever scopes (error-prone; the sub-lever `Scope` cells are mostly constants, not formulas).
- Overlap handled by prose; `Partial` means "half" by convention.
- Structural drift across 16 copies of the one-pager (header rows differ; L01 diverged; optional columns on 10 of 16 sheets).
- Broken external links to the initiative tracker; weekly action lists that cannot resolve initiative names.
- Mixed data types and stray text in numeric/date columns.
- PII (owner names) embedded in the analytical table.

## 10. Fit against Transmuter today (summary; detail in `05_gap_analysis_and_impact.md`)

| Capability the workbook embodies | Transmuter today | Verdict |
|---|---|---|
| Tenant-level cost baseline with cost centre / GL / vendor / BU / category dimensions | None. `financial_cost_lines` is initiative-scoped; `financial_tenant_annual_baselines` holds one number per metric per year | **Missing** |
| Import of an arbitrary ledger with column mapping, validation, preview, versions | Only fixed-layout per-initiative XLSX import and a script-only portfolio reload | **Missing** |
| Lever register with top-down % sizing on mapped baseline | None | **Missing** |
| Sub-lever bottom-up sizing with savings treatment and netting | None | **Missing** |
| Lever → initiative conversion with benefit lines, scenarios, confidence | Initiative create flow, benefit lines on `cost_savings`, `plan_base`/`plan_high` scenarios, `benefit_confidence` — all exist | **Reusable target** |
| Stage gates, in-flight benefit by stage, remaining addressable | Stage gate definitions, bankable plans, benefit realization ledger exist; the lever-side roll-up does not | **Partial** |
| AI drafting of levers and initial sizing from the baseline | Intake agents exist but are forbidden from producing financial amounts; copilot writes are keyword-driven; no baseline to reason over | **Missing (rails exist)** |
| Portfolio reporting of the resulting initiatives | Value bridge, waterline, payback, dashboards | **Reusable** |

## 11. Requirements derived from the template (input to the implementation plan)

Baseline and import
- R-01 Import an enterprise cost ledger from XLSX/CSV of any layout via a saved, tenant-owned column mapping; coerce dirty types; produce row-level validation with fix-in-place, not reject-all.
- R-02 Persist baselines as immutable **versions** with scenario (actual/budget/forecast/plan), fiscal year(s), grain (annual or monthly), source currency per line and tenant reporting currency; keep lineage (source file, sheet, row).
- R-03 Support arbitrary dimensions through a tenant taxonomy service: cost centre (hierarchy), GL account / P&L line (hierarchy), vendor, application, business unit, legal entity/region, cost category, cost layer, functional area, accrual type, plus free attributes.
- R-04 Reconciliation: control totals per pool, adjustment lines, recon flags, and a diff between versions.
- R-05 Contract attributes per line: next renewal date, term, CPI/indexation, accrual type (timing triggers).

Levers and sizing
- R-06 Lever register per baseline version: code, name, hypothesis, lever type (tenant taxonomy), complexity, time-to-value (structured months range), owner, status machine (idea → validated → converted / parked / removed).
- R-07 Line-to-lever mapping as a relation with an allocation share, enforcing that a line's shares within a lever ≤ 100% and reporting unmapped lines.
- R-08 Top-down sizing (low/high % → low/mid/high amounts) and bottom-up sub-levers (mechanism, scope lines, %, savings treatment, counts-to-target, timing trigger) with computed variance; all Decimal.
- R-09 Netting against in-flight initiatives by stage (committed benefit, pipeline, remaining addressable) computed from Transmuter initiatives linked to the lever.
- R-10 Convert an accepted lever (or sub-lever set) into an initiative draft: type `cost_reduction`, benefit line on `cost_savings` with `plan_base` = low and `plan_high` = high phased by a ramp from the timing trigger, one-off cost lines, `benefit_confidence`, business units, workstream, owner suggestion; keep the lever ↔ initiative link and the baseline-line evidence.

AI
- R-11 An AI "baseline analyst" that reviews aggregated, masked baseline slices and proposes a lever set with hypotheses, lever type, mapped lines, low/high %, complexity, timing and rationale, grounded in a lever library and the tenant's taxonomy; every proposal is a reviewable draft, never a write.
- R-12 An AI "lever sizer" that proposes sub-levers and percentage ranges with evidence (vendor concentration, renewal proximity, duplicate capability clusters, CPI exposure), with deterministic calculation of all amounts.
- R-13 Evaluation datasets built from this template's structure (anonymised) so proposals can be regression-tested for coverage, no double counting and arithmetic consistency.

Governance and security
- R-14 Field-aware PII boundary: people fields tokenised, payroll/compensation lines aggregated before any external call, free text scanned; auditable record of what was sent.
- R-15 RLS and capability model: baseline import and lever drafting restricted to finance/transformation roles; viewers see roll-ups only.
- R-16 Upload hardening (size, sheet count, cell count, formula/CSV injection on export) given sheets like the CMDB extract that are formatted to a million rows.
