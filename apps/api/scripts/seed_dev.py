"""
Dev seed script — Karya #30
Populates a fresh Transmuter Supabase project with realistic dev fixtures.

Usage:
    cd apps/api
    TRANSMUTER_SEED_PASSWORD=... uv run python scripts/seed_dev.py

If the environment variable is omitted, the script reads
``scratch/test-credentials.json``. There is no committed password fallback.

Idempotent: checks if org already exists before inserting.
"""

import json
import os
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../../../.env"))

from supabase import Client, ClientOptions, create_client  # noqa: E402

from app.core.auth_metadata import build_auth_metadata_payload  # noqa: E402
from app.core.database import get_supabase_schema  # noqa: E402
from app.services.tenant_bootstrap import TenantBootstrapService  # noqa: E402

# ── Constants ──────────────────────────────────────────────────────────────────

ORG_NAME = os.environ.get("TRANSMUTER_SEED_ORG_NAME", "Ishirock")
ORG_SLUG = os.environ.get("TRANSMUTER_SEED_ORG_SLUG", "ishirock")
SEED_EMAIL_DOMAIN = f"{ORG_SLUG}.dev"
RBAC_ROLES = (
    "transformation_office",
    "tenant_admin",
    "pmo_lead",
    "finance_lead",
    "workstream_lead",
    "initiative_owner",
    "business_benefit_owner",
    "executive_sponsor",
    "viewer",
)

TODAY = date.today()


def required_seed_password() -> str:
    password = os.environ.get("TRANSMUTER_SEED_PASSWORD") or os.environ.get(
        "TRANSMUTER_E2E_PASSWORD"
    )
    if not password:
        path = Path(__file__).resolve().parents[3] / "scratch" / "test-credentials.json"
        if path.is_file():
            payload = json.loads(path.read_text(encoding="utf-8"))
            password = str(payload.get("shared_fixture_password") or "")
    if not password or len(password) < 12:
        raise RuntimeError(
            "Dev seed password is required via TRANSMUTER_SEED_PASSWORD or "
            "scratch/test-credentials.json"
        )
    return password


def d(days_from_today: int) -> str:
    return (TODAY + timedelta(days=days_from_today)).isoformat()


def dec(v: float) -> str:
    """Return Decimal-accurate string for monetary values."""
    return str(Decimal(str(v)))


def find_auth_user_id_by_email(c: Client, email: str) -> str | None:
    """Find an Auth user by email using the service-role admin API."""
    page = 1
    per_page = 100
    while True:
        users = c.auth.admin.list_users(page=page, per_page=per_page)
        if not users:
            return None
        for user in users:
            if getattr(user, "email", None) == email:
                return str(user.id)
        if len(users) < per_page:
            return None
        page += 1


def ensure_auth_user(c: Client, org_id: str, user: dict[str, object]) -> str:
    """Create or refresh a deterministic dev Auth user and return its user id."""
    email = str(user["email"])
    password = str(user["password"])
    role = str(user["role"])
    display_name = str(user["display_name"])

    existing_auth_id = find_auth_user_id_by_email(c, email)
    if existing_auth_id:
        metadata = build_auth_metadata_payload(
            existing_auth_id,
            authorization={"tenant_id": org_id, "role": role},
            profile={"display_name": display_name},
            scope=get_supabase_schema(),
        )
        c.auth.admin.update_user_by_id(existing_auth_id, {
            "password": password,
            "email_confirm": True,
            **metadata,
        })
        return existing_auth_id

    metadata = build_auth_metadata_payload(
        None,
        authorization={"tenant_id": org_id, "role": role},
        profile={"display_name": display_name},
        scope=get_supabase_schema(),
    )
    auth_resp = c.auth.admin.create_user({
        "email": email,
        "password": password,
        "email_confirm": True,
        **metadata,
    })
    return str(auth_resp.user.id)


# ── Seed Functions ─────────────────────────────────────────────────────────────


def seed_org(c: Client) -> str:
    existing = c.table("organizations").select("id").eq("slug", ORG_SLUG).execute()
    if existing.data:
        org_id = existing.data[0]["id"]
        print(f"  Org already exists: {org_id}")
        return org_id

    org_id = str(uuid4())
    c.table("organizations").insert({
        "id": org_id,
        "name": ORG_NAME,
        "slug": ORG_SLUG,
        "settings": {"nudge_overdue_days": 7, "nudge_nuclear_days": 14},
    }).execute()
    print(f"  Created org: {org_id}")
    return org_id


def seed_business_units(c: Client, org_id: str) -> dict[str, str]:
    bus = [
        {"name": "Group", "code": "GRP"},
        {"name": "Southeast Asia", "code": "SEA"},
    ]
    ids: dict[str, str] = {}
    for bu in bus:
        existing = (
            c.table("business_units")
            .select("id")
            .eq("tenant_id", org_id)
            .eq("code", bu["code"])
            .execute()
        )
        if existing.data:
            ids[bu["code"]] = existing.data[0]["id"]
            continue
        bid = str(uuid4())
        c.table("business_units").insert({"id": bid, "tenant_id": org_id, **bu}).execute()
        ids[bu["code"]] = bid
        print(f"  Created BU: {bu['name']}")
    return ids


# Workstreams no longer carry a business unit (migration 20260613000001); BU impact is
# recorded per initiative in initiative_business_units.
WORKSTREAM_BUSINESS_UNIT = {
    "Group Productivity": "GRP",
    "North Asia": "SEA",
    "ERP (Finance)": "GRP",
}


def seed_workstreams(c: Client, org_id: str) -> dict[str, str]:
    wss = [{"name": name} for name in WORKSTREAM_BUSINESS_UNIT]
    ids: dict[str, str] = {}
    for ws in wss:
        existing = (
            c.table("workstreams")
            .select("id")
            .eq("tenant_id", org_id)
            .eq("name", ws["name"])
            .execute()
        )
        if existing.data:
            ids[ws["name"]] = existing.data[0]["id"]
            continue
        wid = str(uuid4())
        c.table("workstreams").insert({"id": wid, "tenant_id": org_id, **ws}).execute()
        ids[ws["name"]] = wid
        print(f"  Created workstream: {ws['name']}")
    return ids


def link_initiative_business_units(
    c: Client, org_id: str, bu_ids: dict[str, str], ws_ids: dict[str, str]
) -> None:
    ws_to_bu = {ws_ids[name]: bu_ids[code] for name, code in WORKSTREAM_BUSINESS_UNIT.items()}
    rows = (
        c.table("initiatives")
        .select("id, workstream_id")
        .eq("tenant_id", org_id)
        .execute()
        .data
    )
    for row in rows:
        bu_id = ws_to_bu.get(row.get("workstream_id"))
        if not bu_id:
            continue
        existing = (
            c.table("initiative_business_units")
            .select("id")
            .eq("initiative_id", row["id"])
            .eq("business_unit_id", bu_id)
            .execute()
        )
        if not existing.data:
            c.table("initiative_business_units").insert(
                {"tenant_id": org_id, "initiative_id": row["id"], "business_unit_id": bu_id}
            ).execute()


def seed_users(
    c: Client, org_id: str, ws_ids: dict[str, str], password: str
) -> dict[str, str]:
    """
    Creates Supabase Auth users + platform user records.
    Returns a dict of label → user_id.
    """
    users_to_create = [
        # Transformation Office (admin)
        {
            "label": "admin1",
            "email": "admin@ishirock.dev",
            "password": password,
            "display_name": "Alex Chen",
            "title": "Head of Transformation",
            "role": "transformation_office",
            "workstreams": [],
        },
        {
            "label": "admin2",
            "email": "toffice@ishirock.dev",
            "password": password,
            "display_name": "Priya Sharma",
            "title": "Transformation Analyst",
            "role": "transformation_office",
            "workstreams": [],
        },
        # Initiative Owners
        {
            "label": "owner1",
            "email": "owner.revenue@ishirock.dev",
            "password": password,
            "display_name": "James Wu",
            "title": "VP Commercial",
            "role": "initiative_owner",
            "workstreams": ["North Asia"],
        },
        {
            "label": "owner2",
            "email": "owner.ops@ishirock.dev",
            "password": password,
            "display_name": "Fatima Al-Rashid",
            "title": "Operations Director",
            "role": "initiative_owner",
            "workstreams": ["Group Productivity"],
        },
        {
            "label": "owner3",
            "email": "owner.erp@ishirock.dev",
            "password": password,
            "display_name": "Tom Nguyen",
            "title": "Finance Controller",
            "role": "initiative_owner",
            "workstreams": ["ERP (Finance)"],
        },
        {
            "label": "owner4",
            "email": "owner.hr@ishirock.dev",
            "password": password,
            "display_name": "Mei Lin",
            "title": "CHRO",
            "role": "initiative_owner",
            "workstreams": ["Group Productivity"],
        },
        {
            "label": "owner5",
            "email": "owner.compliance@ishirock.dev",
            "password": password,
            "display_name": "David Park",
            "title": "Head of Compliance",
            "role": "initiative_owner",
            "workstreams": [],
        },
        # Workstream Leads
        {
            "label": "wslead1",
            "email": "lead.na@ishirock.dev",
            "password": password,
            "display_name": "Sofia Tanaka",
            "title": "North Asia Lead",
            "role": "initiative_owner",
            "workstreams": ["North Asia"],
        },
        {
            "label": "wslead2",
            "email": "lead.gp@ishirock.dev",
            "password": password,
            "display_name": "Carlos Rivera",
            "title": "Group Productivity Lead",
            "role": "initiative_owner",
            "workstreams": ["Group Productivity"],
        },
        {
            "label": "wslead3",
            "email": "lead.erp@ishirock.dev",
            "password": password,
            "display_name": "Nadia Kowalski",
            "title": "ERP Programme Lead",
            "role": "initiative_owner",
            "workstreams": ["ERP (Finance)"],
        },
    ]

    ids: dict[str, str] = {}

    # Role-based fixture users (rbac-<role>@ishirock.dev) used by app.testing.credentials and the
    # permission E2E; one per operating-model role.
    for role in RBAC_ROLES:
        users_to_create.append({
            "label": f"rbac_{role}",
            "email": f"rbac-{role.replace('_', '-')}@{ORG_SLUG}.dev",
            "password": password,
            "display_name": f"RBAC {role.replace('_', ' ').title()}",
            "title": "Role fixture",
            "role": role,
            "workstreams": [],
        })

    for u in users_to_create:
        u["email"] = str(u["email"]).replace("@ishirock.dev", f"@{SEED_EMAIL_DOMAIN}")
        # Check if platform user already exists
        existing_platform = (
            c.table("users").select("id").eq("tenant_id", org_id).eq("email", u["email"]).execute()
        )
        if existing_platform.data:
            user_id = existing_platform.data[0]["id"]
            try:
                ensured_auth_id = ensure_auth_user(c, org_id, u)
                if ensured_auth_id != user_id:
                    print(
                        f"  WARNING: Auth/platform id mismatch for {u['email']} "
                        f"(platform={user_id}, auth={ensured_auth_id})"
                    )
            except Exception as e:
                print(f"  WARNING: Auth refresh failed for {u['email']} ({e})")
            ids[u["label"]] = user_id
            print(f"  User already exists: {u['email']} (auth refreshed)")
            continue

        try:
            user_id = ensure_auth_user(c, org_id, u)
        except Exception as e:
            print(f"  Auth ensure failed for {u['email']} ({e}) — skipping")
            continue

        user_payload = {
            "id": user_id,
            "tenant_id": org_id,
            "email": u["email"],
            "display_name": u["display_name"],
            "title": u["title"],
            "role": u["role"],
            "status": "active",
        }
        existing_by_id = c.table("users").select("id").eq("id", user_id).execute()
        if existing_by_id.data:
            c.table("users").update(user_payload).eq("id", user_id).execute()
        else:
            c.table("users").insert(user_payload).execute()

        # Assign workstreams
        for ws_name in u["workstreams"]:
            if ws_name in ws_ids:
                c.table("user_workstreams").insert({
                    "tenant_id": org_id,
                    "user_id": user_id,
                    "workstream_id": ws_ids[ws_name],
                }).execute()

        ids[u["label"]] = user_id
        print(f"  Created user: {u['display_name']} <{u['email']}> ({u['role']})")

    return ids


def seed_initiatives(
    c: Client, org_id: str, ws_ids: dict[str, str], user_ids: dict[str, str]
) -> dict[str, str]:
    initiatives = [
        {
            "label": "rev_asia",
            "initiative_code": "TRN-001",
            "name": "North Asia Revenue Acceleration",
            "type": "revenue_growth",
            "impact_type": "recurring",
            "workstream_id": ws_ids["North Asia"],
            "owner_id": user_ids["owner1"],
            "priority": "high",
            "rag_status": "green",
            "stage": "executing",
            "country": "Group",
            "tag": "commercial",
            "summary": (
                "Accelerate revenue growth across North Asia markets through"
                " commercial excellence programs and key account management."
            ),
            "value_logic": (
                "Targeting 15% uplift in gross margin through improved pricing discipline"
                " and strategic account expansion in Japan, Korea, and China."
            ),
            "planned_start": "2026-01-01",
            "planned_end": "2026-12-31",
            "actual_start": d(-55),
        },
        {
            "label": "cost_erp",
            "initiative_code": "TRN-002",
            "name": "ERP Consolidation & Automation",
            "type": "cost_reduction",
            "impact_type": "recurring",
            "workstream_id": ws_ids["ERP (Finance)"],
            "owner_id": user_ids["owner3"],
            "priority": "high",
            "rag_status": "amber",
            "stage": "executing",
            "country": "Group",
            "tag": "automation",
            "summary": (
                "Consolidate 4 legacy ERP systems into a single cloud platform,"
                " automating month-end close and AP/AR processes."
            ),
            "value_logic": (
                "Expected to reduce finance headcount equivalent by 8 FTEs and"
                " cut month-end close from 10 days to 3 days."
            ),
            "planned_start": "2026-01-01",
            "planned_end": "2026-12-31",
            "actual_start": d(-85),
        },
        {
            "label": "prod_gp",
            "initiative_code": "TRN-003",
            "name": "Group Productivity: Remote Work Enablement",
            "type": "capability_building",
            "impact_type": "one_off",
            "workstream_id": ws_ids["Group Productivity"],
            "owner_id": user_ids["owner2"],
            "priority": "medium",
            "rag_status": "green",
            "stage": "identified",
            "country": "Group",
            "tag": "other",
            "summary": (
                "Equip all 2,000+ employees with collaboration tools and upskilling"
                " programs to sustain hybrid work productivity."
            ),
            "value_logic": (
                "Target 10% improvement in employee NPS and 5% reduction in attrition,"
                " avoiding replacement cost of ~$8K per FTE."
            ),
            "planned_start": d(14),
            "planned_end": d(200),
        },
        {
            "label": "cost_offshoring",
            "initiative_code": "TRN-004",
            "name": "Back-Office Offshoring — Finance & HR",
            "type": "cost_reduction",
            "impact_type": "recurring",
            "workstream_id": ws_ids["Group Productivity"],
            "owner_id": user_ids["owner4"],
            "priority": "high",
            "rag_status": "red",
            "stage": "executing",
            "country": "Group",
            "tag": "offshoring",
            "summary": (
                "Transition transactional Finance and HR functions to a shared service centre."
            ),
            "value_logic": (
                "Labour arbitrage savings of ~$3.2M annually."
                " Break-even in month 14; full run-rate from month 18."
            ),
            "planned_start": d(-120),
            "planned_end": d(60),
            "actual_start": d(-110),
        },
        {
            "label": "compliance_data",
            "initiative_code": "TRN-005",
            "name": "Data Privacy & Regulatory Compliance Programme",
            "type": "compliance",
            "impact_type": "one_off",
            "workstream_id": ws_ids["ERP (Finance)"],
            "owner_id": user_ids["owner5"],
            "priority": "high",
            "rag_status": "amber",
            "stage": "executing",
            "country": "Group",
            "tag": "other",
            "summary": (
                "Achieve compliance with PDPA, GDPR, and regional data privacy regulations"
                " across all markets by Q3 2026."
            ),
            "value_logic": (
                "Avoid potential regulatory fines of up to $10M."
                " Enables expansion into regulated markets."
            ),
            "planned_start": d(-45),
            "planned_end": d(120),
            "actual_start": d(-40),
        },
    ]

    ids: dict[str, str] = {}
    for ini in initiatives:
        existing = (
            c.table("initiatives")
            .select("id")
            .eq("tenant_id", org_id)
            .eq("initiative_code", ini["initiative_code"])
            .execute()
        )
        if existing.data:
            ids[ini["label"]] = existing.data[0]["id"]
            print(f"  Initiative already exists: {ini['initiative_code']}")
            continue

        label = ini.pop("label")
        iid = str(uuid4())
        c.table("initiatives").insert({"id": iid, "tenant_id": org_id, **ini}).execute()
        ids[label] = iid
        print(f"  Created initiative: {ini['initiative_code']} — {ini['name']}")

    return ids


def seed_milestones(
    c: Client, org_id: str, init_ids: dict[str, str], user_ids: dict[str, str]
) -> None:
    milestones = [
        # TRN-001 milestones
        {"initiative": "rev_asia", "name": "Key Account Segmentation Complete", "status": "complete",
         "priority": "high", "owner": "owner1", "planned_start": d(-60), "planned_end": d(-20), "actual_end": d(-22)},
        {"initiative": "rev_asia", "name": "Pricing Framework Approved", "status": "complete",
         "priority": "high", "owner": "owner1", "planned_start": d(-30), "planned_end": d(10), "actual_end": d(8)},
        {"initiative": "rev_asia", "name": "Pilot in Japan — 3 accounts", "status": "in_progress",
         "priority": "high", "owner": "owner1", "planned_start": d(0), "planned_end": d(60)},
        {"initiative": "rev_asia", "name": "Korea & China Rollout", "status": "not_started",
         "priority": "medium", "owner": "owner1", "planned_start": d(61), "planned_end": d(150)},

        # TRN-002 milestones
        {"initiative": "cost_erp", "name": "Legacy System Audit Complete", "status": "complete",
         "priority": "high", "owner": "owner3", "planned_start": d(-90), "planned_end": d(-50), "actual_end": d(-48)},
        {"initiative": "cost_erp", "name": "Vendor Selection (Cloud ERP)", "status": "complete",
         "priority": "high", "owner": "owner3", "planned_start": d(-55), "planned_end": d(-20), "actual_end": d(-15)},
        {"initiative": "cost_erp", "name": "Data Migration Plan Approved", "status": "in_progress",
         "priority": "high", "owner": "owner3", "planned_start": d(-20), "planned_end": d(30)},
        {"initiative": "cost_erp", "name": "Parallel Run — Finance Module", "status": "not_started",
         "priority": "high", "owner": "owner3", "planned_start": d(31), "planned_end": d(120)},
        {"initiative": "cost_erp", "name": "Go-Live & Cutover", "status": "not_started",
         "priority": "high", "owner": "owner3", "planned_start": d(121), "planned_end": d(180)},

        # TRN-004 milestones (red initiative — some overdue)
        {"initiative": "cost_offshoring", "name": "Offshore Partner Selected", "status": "complete",
         "priority": "high", "owner": "owner4", "planned_start": d(-120), "planned_end": d(-90), "actual_end": d(-88)},
        {"initiative": "cost_offshoring", "name": "Knowledge Transfer — Finance", "status": "in_progress",
         "priority": "high", "owner": "owner4", "planned_start": d(-80), "planned_end": d(-20)},  # overdue
        {"initiative": "cost_offshoring", "name": "Knowledge Transfer — HR", "status": "not_started",
         "priority": "high", "owner": "owner4", "planned_start": d(-30), "planned_end": d(10)},   # overdue start

        # TRN-005 milestones
        {"initiative": "compliance_data", "name": "Data Mapping Across Markets", "status": "complete",
         "priority": "high", "owner": "owner5", "planned_start": d(-45), "planned_end": d(-10), "actual_end": d(-8)},
        {"initiative": "compliance_data", "name": "Privacy Impact Assessments", "status": "in_progress",
         "priority": "high", "owner": "owner5", "planned_start": d(-15), "planned_end": d(30)},
        {"initiative": "compliance_data", "name": "Staff Training Programme", "status": "not_started",
         "priority": "medium", "owner": "owner5", "planned_start": d(25), "planned_end": d(90)},
    ]

    for i, ms in enumerate(milestones):
        iid = init_ids.get(ms["initiative"])
        if not iid:
            continue
        existing = (
            c.table("milestones")
            .select("id")
            .eq("initiative_id", iid)
            .eq("name", ms["name"])
            .execute()
        )
        if existing.data:
            continue

        c.table("milestones").insert({
            "tenant_id": org_id,
            "initiative_id": iid,
            "name": ms["name"],
            "status": ms["status"],
            "priority": ms["priority"],
            "owner_id": user_ids.get(ms["owner"]),
            "sort_order": i,
            "planned_start": ms.get("planned_start"),
            "planned_end": ms.get("planned_end"),
            "actual_end": ms.get("actual_end"),
        }).execute()

    print(f"  Created {len(milestones)} milestones")


def seed_kpis_and_entries(
    c: Client, org_id: str, init_ids: dict[str, str]
) -> None:
    kpis = [
        # TRN-001
        {"initiative": "rev_asia", "name": "Gross Margin Uplift", "type": "gross_margin",
         "frequency": "quarterly", "unit": "USD",
         "entries": [
             {"year": 2026, "quarter": 1, "base": 800000, "high": 1200000, "actual": 920000},
             {"year": 2026, "quarter": 2, "base": 1000000, "high": 1500000},
             {"year": 2026, "quarter": 3, "base": 1200000, "high": 1800000},
         ]},
        {"initiative": "rev_asia", "name": "Key Account Revenue Growth %", "type": "operational",
         "frequency": "quarterly", "unit": "%",
         "entries": [
             {"year": 2026, "quarter": 1, "base": 10, "high": 15, "actual": 12},
             {"year": 2026, "quarter": 2, "base": 12, "high": 18},
         ]},

        # TRN-002
        {"initiative": "cost_erp", "name": "Finance FTE Reduction", "type": "operational",
         "frequency": "quarterly", "unit": "FTE",
         "entries": [
             {"year": 2026, "quarter": 3, "base": 4, "high": 6},
             {"year": 2026, "quarter": 4, "base": 8, "high": 10},
         ]},
        {"initiative": "cost_erp", "name": "Month-End Close Days", "type": "operational",
         "frequency": "quarterly", "unit": "Days",
         "entries": [
             {"year": 2026, "quarter": 3, "base": 6, "high": 4, "actual": None},
             {"year": 2026, "quarter": 4, "base": 4, "high": 3},
         ]},
    ]

    for kpi in kpis:
        iid = init_ids.get(kpi["initiative"])
        if not iid:
            continue
        existing = (
            c.table("kpis").select("id").eq("initiative_id", iid).eq("name", kpi["name"]).execute()
        )
        if existing.data:
            continue

        kid = str(uuid4())
        c.table("kpis").insert({
            "id": kid,
            "tenant_id": org_id,
            "initiative_id": iid,
            "name": kpi["name"],
            "type": kpi["type"],
            "frequency": kpi["frequency"],
            "unit": kpi["unit"],
        }).execute()

        for entry in kpi.get("entries", []):
            c.table("kpi_entries").insert({
                "tenant_id": org_id,
                "kpi_id": kid,
                "year": entry["year"],
                "quarter": entry["quarter"],
                "value_base": dec(entry["base"]),
                "value_high": dec(entry["high"]),
                "value_actual": dec(entry["actual"]) if entry.get("actual") else None,
            }).execute()

    print(f"  Created {len(kpis)} KPIs with entries")


def seed_risks(c: Client, org_id: str, init_ids: dict[str, str], user_ids: dict[str, str]) -> None:
    risks = [
        # TRN-001
        {"initiative": "rev_asia", "description": "Key account managers lack commercial negotiation skills",
         "type": "people", "impact": "high", "likelihood": "medium", "rating": "high",
         "owner": "owner1", "mitigation": "Enrol top 20 KAMs in 3-day commercial excellence bootcamp by end Q2"},
        {"initiative": "rev_asia", "description": "Competitor price undercutting in Korea market",
         "type": "financial", "impact": "medium", "likelihood": "high", "rating": "high",
         "owner": "owner1", "mitigation": "Monitor weekly via competitive intelligence dashboard"},

        # TRN-002
        {"initiative": "cost_erp", "description": "Legacy data quality issues delay migration timeline",
         "type": "technology", "impact": "high", "likelihood": "high", "rating": "high",
         "owner": "owner3", "mitigation": "Dedicated data cleansing sprint; 6-week buffer built into plan"},
        {"initiative": "cost_erp", "description": "Change resistance from finance team",
         "type": "people", "impact": "medium", "likelihood": "medium", "rating": "medium",
         "owner": "owner3", "mitigation": "Exec sponsor communications and change champion network"},

        # TRN-004 (red initiative — escalated risk)
        {"initiative": "cost_offshoring", "description": "Knowledge transfer taking 40% longer than planned",
         "type": "operational", "impact": "high", "likelihood": "high", "rating": "high",
         "owner": "owner4", "mitigation": "Extended parallel run; knowledge capture via Confluence wiki",
         "escalated": True, "status": "open"},
        {"initiative": "cost_offshoring", "description": "Offshore partner quality below SLA in first month",
         "type": "operational", "impact": "high", "likelihood": "medium", "rating": "high",
         "owner": "owner4", "mitigation": "Weekly quality review + penalty clause in contract", "escalated": True},

        # TRN-005
        {"initiative": "compliance_data", "description": "Regulatory interpretation varies across 8 markets",
         "type": "operational", "impact": "medium", "likelihood": "high", "rating": "high",
         "owner": "owner5", "mitigation": "Engage local legal counsel in each jurisdiction"},
    ]

    for risk in risks:
        iid = init_ids.get(risk["initiative"])
        if not iid:
            continue
        existing = (
            c.table("risks")
            .select("id")
            .eq("initiative_id", iid)
            .eq("description", risk["description"][:50])
            .execute()
        )
        if existing.data:
            continue
        c.table("risks").insert({
            "tenant_id": org_id,
            "initiative_id": iid,
            "description": risk["description"],
            "type": risk["type"],
            "impact": risk["impact"],
            "likelihood": risk["likelihood"],
            "rating": risk["rating"],
            "status": risk.get("status", "open"),
            "owner_id": user_ids.get(risk["owner"]),
            "mitigation": risk.get("mitigation"),
            "escalated": risk.get("escalated", False),
        }).execute()

    print(f"  Created {len(risks)} risks")


def seed_status_updates(
    c: Client, org_id: str, init_ids: dict[str, str], user_ids: dict[str, str]
) -> None:
    updates = [
        {"initiative": "rev_asia", "author": "owner1", "rag": "green", "days_ago": 5,
         "summary": "Japan pilot performing ahead of forecast. Q1 GM uplift of $920K vs $800K base case.",
         "achievements": "- Signed 2 new key accounts in Tokyo\n- Pricing framework adopted by all KAMs\n- Q1 actual GM uplift exceeded base case by 15%",
         "issues": "- Korea market entry delayed 3 weeks pending regulatory approval",
         "next_steps": "- Launch Korea pilot by end of month\n- Begin China account segmentation"},

        {"initiative": "cost_erp", "author": "owner3", "rag": "amber", "days_ago": 3,
         "summary": "Data migration plan approved but uncovered legacy data quality issues that may impact timeline.",
         "achievements": "- Vendor selection complete (Workday selected)\n- Migration plan signed off by CFO",
         "issues": "- 23% of GL data has duplicate or missing entries requiring cleansing\n- Finance team change resistance higher than expected",
         "next_steps": "- Kick off 6-week data cleansing sprint\n- Schedule change management workshops"},

        {"initiative": "cost_offshoring", "author": "owner4", "rag": "red", "days_ago": 2,
         "summary": "Programme at risk. KT taking significantly longer than planned. Timeline needs reassessment.",
         "achievements": "- Offshore partner onboarded and site operational",
         "issues": "- Finance KT 40% behind schedule due to undocumented processes\n- HR KT not started (was due to begin last week)\n- Quality metrics below SLA in week 1",
         "next_steps": "- Emergency steering committee call this week\n- Re-baseline timeline with sponsor approval"},

        {"initiative": "compliance_data", "author": "owner5", "rag": "amber", "days_ago": 7,
         "summary": "Privacy impact assessments underway. Complexity higher than scoped due to regulatory divergence across markets.",
         "achievements": "- Data mapping complete across all 8 markets\n- Local legal counsel engaged in SG, HK, MY",
         "issues": "- Thailand and Indonesia regulatory requirements differ significantly from initial assessment",
         "next_steps": "- Complete PIAs for remaining 5 markets by end of month\n- Escalate Thailand/Indonesia gaps to Steering Committee"},
    ]

    for upd in updates:
        iid = init_ids.get(upd["initiative"])
        if not iid:
            continue
        submitted_at = (TODAY - timedelta(days=upd["days_ago"])).isoformat()
        existing = (
            c.table("status_updates")
            .select("id")
            .eq("initiative_id", iid)
            .eq("is_draft", False)
            .execute()
        )
        if existing.data:
            continue
        c.table("status_updates").insert({
            "tenant_id": org_id,
            "initiative_id": iid,
            "author_id": user_ids.get(upd["author"]),
            "rag_status": upd["rag"],
            "summary": upd["summary"],
            "achievements": upd["achievements"],
            "issues": upd["issues"],
            "next_steps": upd.get("next_steps"),
            "is_draft": False,
            "submitted_at": submitted_at,
        }).execute()

    print(f"  Created {len(updates)} status updates")


STAGE_GATES = [
    (1, "g1_identify_validate", "Gate 1: Identify to Validate", "identified", "validated",
     "Initial opportunity is qualified."),
    (2, "g2_validate_plan", "Gate 2: Validate to Plan", "validated", "planned",
     "Business case is validated."),
    (3, "g3_plan_commit", "Gate 3: Plan to Commit", "planned", "committed",
     "Execution plan and bankable value are committed."),
    (4, "g4_commit_execute", "Gate 4: Commit to Execute", "committed", "executing",
     "Delivery is materially complete."),
    (5, "g5_execute_realize", "Gate 5: Execute to Realized", "executing", "realized",
     "Finance-recognized value is realized."),
]


def seed_stage_gates(c: Client, org_id: str) -> None:
    """Blank tenants have no stage gates (initiative creation is blocked until configured)."""
    existing = c.table("stage_gate_definitions").select("id").eq("tenant_id", org_id).execute()
    if existing.data:
        print(f"  Stage gates already configured ({len(existing.data)})")
        return
    c.table("stage_gate_definitions").insert([
        {
            "tenant_id": org_id,
            "gate_number": number,
            "key": key,
            "label": label,
            "from_stage": from_stage,
            "to_stage": to_stage,
            "description": description,
            "sort_order": number * 10,
            "is_system": True,
        }
        for number, key, label, from_stage, to_stage, description in STAGE_GATES
    ]).execute()
    print(f"  Created {len(STAGE_GATES)} stage gates")


def seed_gate_criteria(c: Client, org_id: str) -> None:
    """Load default G1/G2 criteria from gates.yaml into DB for this tenant."""
    import yaml  # type: ignore[import]

    gates_path = os.path.join(
        os.path.dirname(__file__), "../../../domain_packs/transmuter/gates.yaml"
    )
    with open(gates_path) as f:
        gates_config = yaml.safe_load(f)

    existing = (
        c.table("gate_criteria").select("id").eq("tenant_id", org_id).execute()
    )
    if existing.data:
        print(f"  Gate criteria already seeded ({len(existing.data)} rows)")
        return

    rows = []
    for gate_key, gate in gates_config["gates"].items():
        gate_num = int(gate_key[1])
        for i, criterion in enumerate(gate["criteria"]):
            rows.append({
                "tenant_id": org_id,
                "gate_number": gate_num,
                "criterion_id": criterion["id"],
                "label": criterion["label"],
                "guidance": criterion.get("guidance"),
                "sort_order": i,
                "is_active": criterion.get("default", True),
            })

    # gates.yaml only defines G1/G2; every active gate needs a criterion for tenant setup to be complete.
    seeded_gates = {r["gate_number"] for r in rows}
    for number, _key, label, *_ in STAGE_GATES:
        if number not in seeded_gates:
            rows.append({
                "tenant_id": org_id,
                "gate_number": number,
                "criterion_id": f"g{number}_exit_criteria_met",
                "label": f"{label.split(':')[0]} exit criteria met",
                "guidance": "Sample criterion for local test data.",
                "sort_order": 0,
                "is_active": True,
            })

    c.table("gate_criteria").insert(rows).execute()
    print(f"  Created {len(rows)} gate criteria (all gates)")


# (initiative, year, quarter, revenue_uplift, gross_profit_uplift|cost_savings) per scenario.
# Quarterly figures are written to the first month of the quarter (monthly engine grain).
METRIC_VALUE_ROWS = [
    ("rev_asia", 2026, 1, {"plan_base": (800000, 320000), "plan_high": (1200000, 480000),
                           "actual": (920000, 368000)}),
    ("rev_asia", 2026, 2, {"plan_base": (1000000, 400000), "plan_high": (1500000, 600000)}),
    ("rev_asia", 2026, 3, {"plan_base": (1200000, 480000), "plan_high": (1800000, 720000)}),
    ("cost_erp", 2026, 3, {"plan_base": (0, 500000), "plan_high": (0, 750000)}),
    ("cost_erp", 2026, 4, {"plan_base": (0, 750000), "plan_high": (0, 1100000)}),
]
# initiative label -> role holding its margin/saving value
MARGIN_ROLE = {"rev_asia": "gross_profit_uplift", "cost_erp": "cost_savings"}


def seed_metric_values(c: Client, org_id: str, init_ids: dict[str, str]) -> None:
    definitions = {
        r["semantic_role"]: r["id"]
        for r in c.table("financial_metric_definitions")
        .select("id, semantic_role")
        .eq("tenant_id", org_id)
        .execute()
        .data
    }
    scenarios = {
        r["key"]: r["id"]
        for r in c.table("financial_scenarios").select("id, key").eq("tenant_id", org_id).execute().data
    }
    created = 0
    for label, year, quarter, by_scenario in METRIC_VALUE_ROWS:
        iid = init_ids.get(label)
        if not iid:
            continue
        month = (quarter - 1) * 3 + 1
        for scenario_key, (revenue, margin) in by_scenario.items():
            for role, amount in (
                ("revenue_uplift", revenue),
                (MARGIN_ROLE[label], margin),
            ):
                if not amount:
                    continue
                row = {
                    "tenant_id": org_id,
                    "initiative_id": iid,
                    "metric_definition_id": definitions[role],
                    "scenario_id": scenarios[scenario_key],
                    "year": year,
                    "month": month,
                }
                existing = c.table("financial_metric_values").select("id")
                for key, value in row.items():
                    existing = existing.eq(key, value)
                if existing.execute().data:
                    continue
                c.table("financial_metric_values").insert({**row, "value": dec(amount)}).execute()
                created += 1
    print(f"  Created {created} metric values")


def seed_financials(c: Client, org_id: str, init_ids: dict[str, str]) -> None:
    seed_metric_values(c, org_id, init_ids)

    # Cost lines for TRN-002
    cost_lines = [
        {"initiative": "cost_erp", "name": "ERP Licence & Implementation", "year": 2026, "quarter": 1,
         "amount_plan": 250000, "amount_actual": 260000, "is_recurring": False, "category_key": "implementation"},
        {"initiative": "cost_erp", "name": "Data Migration Consultancy", "year": 2026, "quarter": 2,
         "amount_plan": 180000, "is_recurring": False, "category_key": "vendor"},
        {"initiative": "cost_erp", "name": "Annual SaaS Licence", "year": 2026, "quarter": 3,
         "amount_plan": 120000, "is_recurring": True, "category_key": "software"},
    ]
    for cl in cost_lines:
        iid = init_ids.get(cl["initiative"])
        if not iid:
            continue
        if (
            c.table("financial_cost_lines")
            .select("id")
            .eq("initiative_id", iid)
            .eq("name", cl["name"])
            .execute()
            .data
        ):
            continue
        c.table("financial_cost_lines").insert({
            "tenant_id": org_id,
            "initiative_id": iid,
            "name": cl["name"],
            "category_key": cl["category_key"],
            "year": cl["year"],
            "quarter": cl["quarter"],
            "amount_plan": dec(cl["amount_plan"]),
            "amount_actual": dec(cl["amount_actual"]) if cl.get("amount_actual") else None,
            "is_recurring": cl["is_recurring"],
        }).execute()

    print(f"  Created {len(cost_lines)} cost lines")


def seed_executive_control_tower(
    c: Client,
    org_id: str,
    init_ids: dict[str, str],
    user_ids: dict[str, str],
) -> None:
    """Seed deterministic Phase 2A control-tower fixtures."""
    value_fields = [
        ("rev_asia", "82.50", "committed", "Revenue uplift is tracking above base case."),
        ("cost_erp", "68.00", "forecasted", "ERP benefits depend on migration cutover timing."),
        ("cost_offshoring", "42.00", "at_risk", "Delayed knowledge transfer is pressuring savings timing."),
        ("compliance_data", "75.00", "partially_realized", "Regulatory risk reduction is partly complete."),
    ]
    for label, confidence, status, explanation in value_fields:
        iid = init_ids.get(label)
        if not iid:
            continue
        c.table("initiatives").update({
            "benefit_confidence": confidence,
            "realization_status": status,
            "variance_explanation": explanation,
        }).eq("tenant_id", org_id).eq("id", iid).execute()

    deps = [
        {
            "upstream": "cost_erp",
            "downstream": "rev_asia",
            "dependency_type": "enables",
            "status": "active",
            "severity": "medium",
            "owner": "owner3",
            "due_date": d(45),
            "resolution_notes": "ERP customer master cleanup enables pricing analytics.",
        },
        {
            "upstream": "cost_offshoring",
            "downstream": "cost_erp",
            "dependency_type": "blocks",
            "status": "blocking",
            "severity": "high",
            "owner": "owner4",
            "due_date": d(-7),
            "resolution_notes": "Finance knowledge transfer must stabilise before ERP cutover.",
        },
        {
            "upstream": "compliance_data",
            "downstream": "prod_gp",
            "dependency_type": "requires_decision",
            "status": "at_risk",
            "severity": "high",
            "owner": "owner5",
            "due_date": d(14),
            "resolution_notes": "Data residency decision needed for collaboration tooling.",
        },
    ]
    dep_count = 0
    for dep in deps:
        upstream = init_ids.get(dep["upstream"])
        downstream = init_ids.get(dep["downstream"])
        if not upstream or not downstream:
            continue
        existing = (
            c.table("initiative_dependencies")
            .select("id")
            .eq("tenant_id", org_id)
            .eq("upstream_initiative_id", upstream)
            .eq("downstream_initiative_id", downstream)
            .eq("dependency_type", dep["dependency_type"])
            .execute()
        )
        payload = {
            "tenant_id": org_id,
            "upstream_initiative_id": upstream,
            "downstream_initiative_id": downstream,
            "dependency_type": dep["dependency_type"],
            "status": dep["status"],
            "severity": dep["severity"],
            "owner_id": user_ids.get(dep["owner"]),
            "due_date": dep["due_date"],
            "resolution_notes": dep["resolution_notes"],
        }
        if existing.data:
            c.table("initiative_dependencies").update(payload).eq("id", existing.data[0]["id"]).execute()
        else:
            c.table("initiative_dependencies").insert({"id": str(uuid4()), **payload}).execute()
            dep_count += 1

    pool_existing = (
        c.table("shared_cost_pools")
        .select("id")
        .eq("tenant_id", org_id)
        .eq("name", "Group technology platform allocation")
        .eq("year", 2026)
        .execute()
    )
    if pool_existing.data:
        pool_id = pool_existing.data[0]["id"]
        c.table("shared_cost_pools").update({
            "category_key": "software",
            "amount_plan": dec(600000),
            "amount_actual": dec(540000),
            "is_recurring": True,
            "status": "active",
        }).eq("id", pool_id).execute()
    else:
        pool_id = str(uuid4())
        c.table("shared_cost_pools").insert({
            "id": pool_id,
            "tenant_id": org_id,
            "name": "Group technology platform allocation",
            "description": "Shared cloud, AI, and integration platform costs for transformation initiatives.",
            "category_key": "software",
            "year": 2026,
            "amount_plan": dec(600000),
            "amount_actual": dec(540000),
            "is_recurring": True,
            "status": "active",
        }).execute()

    rule_existing = (
        c.table("shared_cost_allocation_rules")
        .select("id")
        .eq("tenant_id", org_id)
        .eq("pool_id", pool_id)
        .eq("name", "Benefit-weighted allocation")
        .execute()
    )
    if rule_existing.data:
        rule_id = rule_existing.data[0]["id"]
        c.table("shared_cost_allocation_rules").update({
            "allocation_method": "benefit_weighted",
            "filters": {},
            "weights": {},
            "is_active": True,
        }).eq("id", rule_id).execute()
    else:
        rule_id = str(uuid4())
        c.table("shared_cost_allocation_rules").insert({
            "id": rule_id,
            "tenant_id": org_id,
            "pool_id": pool_id,
            "name": "Benefit-weighted allocation",
            "allocation_method": "benefit_weighted",
            "filters": {},
            "weights": {},
            "is_active": True,
        }).execute()

    run_existing = (
        c.table("shared_cost_allocation_runs")
        .select("id")
        .eq("tenant_id", org_id)
        .eq("pool_id", pool_id)
        .eq("rule_id", rule_id)
        .eq("scenario", "plan")
        .execute()
    )
    if run_existing.data:
        run_id = run_existing.data[0]["id"]
        c.table("shared_cost_allocations").delete().eq("tenant_id", org_id).eq("run_id", run_id).execute()
    else:
        run_id = str(uuid4())
        c.table("shared_cost_allocation_runs").insert({
            "id": run_id,
            "tenant_id": org_id,
            "pool_id": pool_id,
            "rule_id": rule_id,
            "scenario": "plan",
            "status": "completed",
            "total_amount_plan": dec(600000),
            "total_amount_actual": dec(540000),
            "created_by": user_ids.get("admin"),
        }).execute()

    allocation_rows = [
        ("rev_asia", 0.38, 228000, 205200),
        ("cost_erp", 0.42, 252000, 226800),
        ("cost_offshoring", 0.20, 120000, 108000),
    ]
    for label, basis, plan, actual in allocation_rows:
        iid = init_ids.get(label)
        if not iid:
            continue
        c.table("shared_cost_allocations").insert({
            "id": str(uuid4()),
            "tenant_id": org_id,
            "run_id": run_id,
            "pool_id": pool_id,
            "rule_id": rule_id,
            "initiative_id": iid,
            "allocation_basis": "benefit_weighted",
            "basis_value": dec(basis),
            "allocated_plan": dec(plan),
            "allocated_actual": dec(actual),
        }).execute()

    note_existing = (
        c.table("initiative_value_realization_notes")
        .select("id")
        .eq("tenant_id", org_id)
        .eq("initiative_id", init_ids.get("cost_offshoring", ""))
        .eq("note_type", "variance")
        .execute()
    )
    if not note_existing.data and init_ids.get("cost_offshoring"):
        c.table("initiative_value_realization_notes").insert({
            "id": str(uuid4()),
            "tenant_id": org_id,
            "initiative_id": init_ids["cost_offshoring"],
            "author_id": user_ids.get("admin"),
            "note_type": "variance",
            "period_label": "2026",
            "planned_value": dec(3200000),
            "actual_value": dec(2400000),
            "explanation": "Knowledge transfer delays are reducing first-year savings realization.",
        }).execute()

    print(f"  Created/updated Executive Control Tower fixtures ({dep_count} new dependencies)")


def seed_meetings(
    c: Client,
    org_id: str,
    ws_ids: dict[str, str],
    init_ids: dict[str, str],
    user_ids: dict[str, str],
) -> None:
    """Seed deterministic meeting data for real API and browser UI tests."""
    meetings = [
        {
            "label": "steering",
            "name": "Transformation Steering Committee",
            "workstream_id": None,
            "scope": "all",
            "recurrence": "weekly",
            "day_of_week": 0,
            "start_time": "09:00",
            "timezone": "UTC",
            "duration_minutes": 60,
            "description": (
                "Weekly steering cadence for portfolio risks, value delivery, and decisions."
            ),
            "owner": "admin1",
            "attendees": ["admin1", "owner1", "owner3", "wslead1"],
            "initiatives": ["rev_asia", "cost_erp", "cost_offshoring"],
            "agenda": [
                {"text": "Portfolio value and RAG review", "initiative": None},
                {"text": "North Asia revenue acceleration blockers", "initiative": "rev_asia"},
                {"text": "ERP data migration risks", "initiative": "cost_erp"},
            ],
            "sessions": [
                {
                    "date": d(-7),
                    "status": "completed",
                    "notes": (
                        "Reviewed value delivery, ERP migration risks, and offshoring timeline."
                    ),
                    "has_transcript": True,
                    "ai_optimised": True,
                    "actions": [
                        {
                            "description": "Prepare ERP data cleansing recovery plan",
                            "assignee": "owner3",
                            "initiative": "cost_erp",
                            "priority": "high",
                            "status": "open",
                            "due_in_days": 5,
                        }
                    ],
                }
            ],
        },
        {
            "label": "north_asia",
            "name": "North Asia Workstream Review",
            "workstream_id": ws_ids.get("North Asia"),
            "scope": "workstream",
            "recurrence": "weekly",
            "day_of_week": 2,
            "start_time": "14:00",
            "timezone": "UTC",
            "duration_minutes": 60,
            "description": (
                "Workstream review for North Asia growth initiatives and account execution."
            ),
            "owner": "wslead1",
            "attendees": ["wslead1", "owner1", "admin2"],
            "initiatives": ["rev_asia"],
            "agenda": [
                {"text": "Japan pilot account conversion", "initiative": "rev_asia"},
                {"text": "Korea launch dependency review", "initiative": "rev_asia"},
            ],
            "sessions": [
                {
                    "date": d(-3),
                    "status": "completed",
                    "notes": (
                        "Japan pilot remains ahead of base case. "
                        "Korea launch dependency needs legal input."
                    ),
                    "has_transcript": False,
                    "ai_optimised": False,
                    "actions": [
                        {
                            "description": "Confirm Korea launch regulatory checklist",
                            "assignee": "owner1",
                            "initiative": "rev_asia",
                            "priority": "medium",
                            "status": "in_progress",
                            "due_in_days": 7,
                        }
                    ],
                }
            ],
        },
    ]

    for meeting in meetings:
        existing = (
            c.table("meetings")
            .select("id")
            .eq("tenant_id", org_id)
            .eq("name", meeting["name"])
            .execute()
        )
        if existing.data:
            meeting_id = existing.data[0]["id"]
        else:
            inserted = c.table("meetings").insert({
                "tenant_id": org_id,
                "name": meeting["name"],
                "workstream_id": meeting["workstream_id"],
                    "scope": meeting["scope"],
                    "recurrence": meeting["recurrence"],
                    "day_of_week": meeting["day_of_week"],
                    "start_time": meeting["start_time"],
                    "timezone": meeting["timezone"],
                    "duration_minutes": meeting["duration_minutes"],
                    "description": meeting["description"],
                    "owner_id": user_ids.get(str(meeting["owner"])),
                }).execute()
            meeting_id = inserted.data[0]["id"]

        for attendee in meeting["attendees"]:
            user_id = user_ids.get(str(attendee))
            if not user_id:
                continue
            exists = (
                c.table("meeting_attendees")
                .select("id")
                .eq("tenant_id", org_id)
                .eq("meeting_id", meeting_id)
                .eq("user_id", user_id)
                .execute()
            )
            if not exists.data:
                c.table("meeting_attendees").insert({
                    "tenant_id": org_id,
                    "meeting_id": meeting_id,
                    "user_id": user_id,
                }).execute()

        for initiative in meeting["initiatives"]:
            initiative_id = init_ids.get(str(initiative))
            if not initiative_id:
                continue
            exists = (
                c.table("meeting_initiatives")
                .select("id")
                .eq("tenant_id", org_id)
                .eq("meeting_id", meeting_id)
                .eq("initiative_id", initiative_id)
                .execute()
            )
            if not exists.data:
                c.table("meeting_initiatives").insert({
                    "tenant_id": org_id,
                    "meeting_id": meeting_id,
                    "initiative_id": initiative_id,
                }).execute()

        for sort_order, agenda in enumerate(meeting["agenda"], start=1):
            initiative_key = agenda.get("initiative")
            initiative_id = init_ids.get(str(initiative_key)) if initiative_key else None
            exists = (
                c.table("agenda_items")
                .select("id")
                .eq("tenant_id", org_id)
                .eq("meeting_id", meeting_id)
                .eq("text", agenda["text"])
                .execute()
            )
            if not exists.data:
                c.table("agenda_items").insert({
                    "tenant_id": org_id,
                    "meeting_id": meeting_id,
                    "initiative_id": initiative_id,
                    "text": agenda["text"],
                    "sort_order": sort_order,
                }).execute()

        for session in meeting["sessions"]:
            existing_session = (
                c.table("meeting_sessions")
                .select("id")
                .eq("tenant_id", org_id)
                .eq("meeting_id", meeting_id)
                .eq("session_date", session["date"])
                .execute()
            )
            if existing_session.data:
                session_id = existing_session.data[0]["id"]
            else:
                inserted = c.table("meeting_sessions").insert({
                    "tenant_id": org_id,
                    "meeting_id": meeting_id,
                    "session_date": session["date"],
                    "status": session["status"],
                    "has_transcript": session["has_transcript"],
                    "ai_optimised": session["ai_optimised"],
                    "notes": session["notes"],
                }).execute()
                session_id = inserted.data[0]["id"]

            for action in session["actions"]:
                exists = (
                    c.table("action_items")
                    .select("id")
                    .eq("tenant_id", org_id)
                    .eq("session_id", session_id)
                    .eq("description", action["description"])
                    .execute()
                )
                if exists.data:
                    continue
                c.table("action_items").insert({
                    "tenant_id": org_id,
                    "session_id": session_id,
                    "initiative_id": init_ids.get(str(action["initiative"])),
                    "description": action["description"],
                    "assignee_id": user_ids.get(str(action["assignee"])),
                    "priority": action["priority"],
                    "status": action["status"],
                    "due_date": d(int(action["due_in_days"])),
                }).execute()

    print(f"  Seeded {len(meetings)} meetings with agenda, sessions, and actions")


# ── Main ───────────────────────────────────────────────────────────────────────

def main() -> None:
    target = os.environ.get("SUPABASE_TARGET", "cloud").strip().lower()
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_SERVICE_KEY")
    schema = os.environ.get("SUPABASE_SCHEMA") or "public"
    if target == "local":
        url = os.environ.get("SUPABASE_LOCAL_URL") or url
        key = os.environ.get("SUPABASE_LOCAL_SERVICE_KEY") or key
        schema = os.environ.get("SUPABASE_SCHEMA") or "transmuter"
    if not url or not key:
        print("ERROR: SUPABASE_URL and SUPABASE_SERVICE_KEY must be set.")
        sys.exit(1)

    c = create_client(url, key, options=ClientOptions(schema=schema))
    print("\n=== Transmuter Dev Seed ===\n")

    print("1. Organization...")
    org_id = seed_org(c)

    print("\n1b. Tenant bootstrap (financial metric catalogue, scenarios, settings)...")
    print(f"  {TenantBootstrapService(c).bootstrap_tenant(org_id)}")

    print("\n1c. Stage gates...")
    seed_stage_gates(c, org_id)

    print("\n2. Business Units...")
    bu_ids = seed_business_units(c, org_id)

    print("\n3. Workstreams...")
    ws_ids = seed_workstreams(c, org_id)

    print("\n4. Users...")
    user_ids = seed_users(c, org_id, ws_ids, required_seed_password())

    if not user_ids:
        print("\nERROR: No users created — cannot seed initiatives.")
        sys.exit(1)

    print("\n5. Initiatives...")
    init_ids = seed_initiatives(c, org_id, ws_ids, user_ids)
    link_initiative_business_units(c, org_id, bu_ids, ws_ids)

    print("\n6. Milestones...")
    seed_milestones(c, org_id, init_ids, user_ids)

    print("\n7. KPIs & Entries...")
    seed_kpis_and_entries(c, org_id, init_ids)

    print("\n8. Risks...")
    seed_risks(c, org_id, init_ids, user_ids)

    print("\n9. Status Updates...")
    seed_status_updates(c, org_id, init_ids, user_ids)

    print("\n10. Gate Criteria...")
    seed_gate_criteria(c, org_id)

    print("\n11. Financials...")
    seed_financials(c, org_id, init_ids)

    print("\n12. Executive Control Tower...")
    seed_executive_control_tower(c, org_id, init_ids, user_ids)

    print("\n13. Meetings...")
    seed_meetings(c, org_id, ws_ids, init_ids, user_ids)

    print("\n=== Seed complete ===")
    print(f"\n  Org ID   : {org_id}")
    print("  Seeded login identities are listed in scripts/seed_dev.py.")
    print("  Password source: local credential file or environment (value not printed).")
    print(f"\n  Initiatives: {len(init_ids)} seeded (TRN-001 through TRN-005)")


if __name__ == "__main__":
    main()
