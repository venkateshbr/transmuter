from uuid import UUID

from app.services.dashboard import DashboardService


class _Repo:
    pass


def test_value_matrix_groups_workstreams_tags_and_selected_year() -> None:
    service = DashboardService(_Repo())  # type: ignore[arg-type]
    initiatives = [
        {
            "id": "init-1",
            "name": "Automation Savings",
            "initiative_code": "AUT-001",
            "stage": "in_progress",
            "rag_status": "green",
            "workstream_id": "ws-1",
            "tag": "automation",
            "workstreams": {"name": "Operations"},
            "initiative_business_units": [
                {
                    "business_unit_id": "bu-1",
                    "business_units": {"id": "bu-1", "name": "North America"},
                }
            ],
        },
        {
            "id": "init-2",
            "name": "Commercial Lift",
            "initiative_code": "COM-001",
            "stage": "scoping",
            "rag_status": "amber",
            "workstream_id": "ws-1",
            "tag": "commercial",
            "workstreams": {"name": "Operations"},
            "initiative_business_units": [
                {
                    "business_unit_id": "bu-1",
                    "business_units": {"id": "bu-1", "name": "North America"},
                }
            ],
        },
        {
            "id": "init-3",
            "name": "No FY28 Value",
            "initiative_code": "OFF-001",
            "stage": "scoping",
            "rag_status": "green",
            "workstream_id": "ws-2",
            "tag": "offshoring",
            "workstreams": {"name": "Finance"},
            "initiative_business_units": [
                {
                    "business_unit_id": "bu-2",
                    "business_units": {"id": "bu-2", "name": "Shared Services"},
                }
            ],
        },
    ]
    entries = [
        {
            "initiative_id": "init-1",
            "year": 2028,
            "quarter": 1,
            "gm_uplift_base": "100.0000",
            "gm_uplift_high": "150.0000",
            "gm_uplift_actual": "25.0000",
        },
        {
            "initiative_id": "init-1",
            "year": 2028,
            "quarter": 2,
            "gm_uplift_base": "50.0000",
            "gm_uplift_high": "75.0000",
            "gm_uplift_actual": None,
        },
        {
            "initiative_id": "init-2",
            "year": 2028,
            "quarter": None,
            "gm_uplift_base": "200.0000",
            "gm_uplift_high": "300.0000",
            "gm_uplift_actual": "125.0000",
        },
        {
            "initiative_id": "init-3",
            "year": 2027,
            "quarter": None,
            "gm_uplift_base": "999.0000",
            "gm_uplift_high": "999.0000",
            "gm_uplift_actual": "999.0000",
        },
    ]
    costs = [
        {
            "initiative_id": "init-1",
            "year": 2028,
            "quarter": None,
            "amount_plan": "10.0000",
            "amount_actual": "4.0000",
            "is_recurring": True,
        },
        {
            "initiative_id": "init-1",
            "year": 2028,
            "quarter": None,
            "amount_plan": "5.0000",
            "amount_actual": "2.0000",
            "is_recurring": False,
        },
    ]

    matrix = service._calculate_value_matrix(initiatives, entries, costs, 2028)
    operations = next(row for row in matrix["rows"] if row["workstream_name"] == "Operations")
    finance = next(row for row in matrix["rows"] if row["workstream_name"] == "Finance")
    automation_initiative = operations["cells"]["automation"]["initiatives"][0]

    assert matrix["selected_year"] == 2028
    assert matrix["available_years"] == [2027, 2028]
    assert operations["cells"]["automation"]["base"] == "150.0000"
    assert operations["cells"]["automation"]["high"] == "225.0000"
    assert operations["cells"]["automation"]["initiative_count"] == 1
    assert operations["cells"]["commercial"]["base"] == "200.0000"
    assert operations["total"]["base"] == "350.0000"
    assert automation_initiative["gross_margin_base"] == "150.0000"
    assert automation_initiative["recurring_costs_plan"] == "10.0000"
    assert automation_initiative["one_time_costs_plan"] == "5.0000"
    assert automation_initiative["net_value_base"] == "135.0000"
    assert finance["cells"]["offshoring"]["initiative_count"] == 0
    assert matrix["totals"]["total"]["high"] == "525.0000"


def test_value_matrix_uses_latest_available_year_when_target_missing() -> None:
    service = DashboardService(_Repo())  # type: ignore[arg-type]

    matrix = service._calculate_value_matrix(
        initiatives=[
            {
                "id": "init-1",
                "name": "Automation Savings",
                "initiative_code": "AUT-001",
                "stage": "in_progress",
                "rag_status": "green",
                "workstream_id": "ws-1",
                "tag": "automation",
                "workstreams": {"name": "Operations"},
                "initiative_business_units": [
                    {
                        "business_unit_id": "bu-1",
                        "business_units": {"id": "bu-1", "name": "North America"},
                    }
                ],
            }
        ],
        entries=[
            {
                "initiative_id": "init-1",
                "year": 2027,
                "quarter": None,
                "gm_uplift_base": "100.0000",
                "gm_uplift_high": "125.0000",
                "gm_uplift_actual": None,
            }
        ],
        costs=[],
        target_year=2030,
    )

    assert matrix["selected_year"] == 2027
    assert matrix["totals"]["total"]["base"] == "100.0000"


def test_configurable_financial_values_feed_dashboard_bridge_and_matrix() -> None:
    service = DashboardService(_Repo())  # type: ignore[arg-type]
    initiatives = [
        {
            "id": "init-1",
            "name": "Manufacturing Throughput",
            "initiative_code": "OPS-001",
            "stage": "realized",
            "rag_status": "green",
            "workstream_id": "ws-1",
            "tag": "automation",
            "workstreams": {"name": "Operations"},
            "initiative_business_units": [],
        }
    ]
    metric_definitions = [
        {
            "id": "metric-revenue",
            "key": "revenue_uplift",
            "semantic_role": "revenue_uplift",
            "aggregation": "sum",
            "is_active": True,
            "is_benefit": True,
            "benefit_class": "revenue",
        },
        {
            "id": "metric-gm",
            "key": "gm_uplift",
            "semantic_role": "gross_profit_uplift",
            "aggregation": "sum",
            "is_active": True,
            "is_benefit": True,
            "benefit_class": "margin",
        },
        {
            "id": "metric-savings",
            "key": "opex_savings",
            "semantic_role": "cost_savings",
            "aggregation": "sum",
            "is_active": True,
            "is_benefit": True,
            "benefit_class": "savings",
        },
        {
            "id": "metric-formula",
            "key": "gm_pct",
            "semantic_role": "target_gross_margin_pct",
            "aggregation": "formula",
            "is_active": True,
            "is_benefit": True,
            "benefit_class": "margin",
        },
    ]
    scenarios = [
        {"id": "scenario-base", "key": "plan_base", "is_active": True},
        {"id": "scenario-high", "key": "plan_high", "is_active": True},
        {"id": "scenario-actual", "key": "actual", "is_active": True},
        {"id": "scenario-archived", "key": "plan_base", "is_active": False},
    ]
    metric_values = [
        {
            "initiative_id": "init-1",
            "metric_definition_id": "metric-revenue",
            "scenario_id": "scenario-base",
            "year": 2028,
            "quarter": 1,
            "month": None,
            "value": "100.0000",
        },
        {
            "initiative_id": "init-1",
            "metric_definition_id": "metric-gm",
            "scenario_id": "scenario-base",
            "year": 2028,
            "quarter": 1,
            "month": None,
            "value": "40.0000",
        },
        {
            "initiative_id": "init-1",
            "metric_definition_id": "metric-savings",
            "scenario_id": "scenario-base",
            "year": 2028,
            "quarter": 1,
            "month": None,
            "value": "10.0000",
        },
        {
            "initiative_id": "init-1",
            "metric_definition_id": "metric-gm",
            "scenario_id": "scenario-high",
            "year": 2028,
            "quarter": 1,
            "month": None,
            "value": "60.0000",
        },
        {
            "initiative_id": "init-1",
            "metric_definition_id": "metric-savings",
            "scenario_id": "scenario-actual",
            "year": 2028,
            "quarter": 1,
            "month": None,
            "value": "8.0000",
        },
        {
            "initiative_id": "init-1",
            "metric_definition_id": "metric-formula",
            "scenario_id": "scenario-base",
            "year": 2028,
            "quarter": 1,
            "month": None,
            "value": "999.0000",
        },
        {
            "initiative_id": "init-1",
            "metric_definition_id": "metric-savings",
            "scenario_id": "scenario-archived",
            "year": 2028,
            "quarter": 1,
            "month": None,
            "value": "999.0000",
        },
    ]
    costs = [
        {
            "initiative_id": "init-1",
            "year": 2028,
            "quarter": 1,
            "month": None,
            "amount_plan": "5.0000",
            "amount_actual": "2.0000",
            "is_recurring": True,
        }
    ]

    entries = service._configurable_financial_entries(
        metric_values,
        metric_definitions,
        scenarios,
    )
    bridge = service._calculate_value_bridge(entries, costs, {"init-1"}, 2028)
    matrix = service._calculate_value_matrix(initiatives, entries, costs, 2028)

    assert bridge["benefits_base"] == "50.0000"
    assert bridge["benefits_high"] == "60.0000"
    assert bridge["benefits_actual"] == "8.0000"
    assert bridge["net_base"] == "45.0000"
    assert bridge["net_actual"] == "6.0000"
    assert matrix["totals"]["total"]["base"] == "50.0000"
    assert matrix["totals"]["total"]["high"] == "60.0000"
    assert matrix["totals"]["total"]["actual"] == "8.0000"


def test_stage_options_include_full_configured_gate_order_and_extra_actual_stage() -> None:
    service = DashboardService(_Repo())  # type: ignore[arg-type]

    options = service._stage_options(
        [
            {
                "gate_number": 2,
                "from_stage": "validated",
                "to_stage": "planned",
                "label": "Gate 2",
            },
            {
                "gate_number": 1,
                "from_stage": "identified",
                "to_stage": "validated",
                "label": "Gate 1",
            },
            {
                "gate_number": 3,
                "from_stage": "planned",
                "to_stage": "realized",
                "label": "Gate 3",
            },
        ],
        [
            {"stage": "identified"},
            {"stage": "custom_exception"},
        ],
    )

    assert [option["id"] for option in options] == [
        "identified",
        "validated",
        "planned",
        "realized",
        "custom_exception",
    ]
    assert options[0]["name"] == "Identified"


def test_stage_gate_waterline_uses_configured_terminal_stage() -> None:
    service = DashboardService(_Repo())  # type: ignore[arg-type]

    waterline = service._calculate_stage_gate_waterline(
        workstream_targets={
            "items": [
                {
                    "workstream_id": "ws-1",
                    "locked_run_rate_value": "100.0000",
                    "actual_total": "25.0000",
                }
            ]
        },
        value_matrix={
            "rows": [
                {
                    "workstream_id": "ws-1",
                    "workstream_name": "Operations",
                    "total": {
                        "initiatives": [
                            {
                                "id": "init-1",
                                "stage": "identified",
                                "net_value_base": "10.0000",
                            },
                            {
                                "id": "init-2",
                                "stage": "executing",
                                "net_value_base": "20.0000",
                            },
                            {
                                "id": "init-3",
                                "stage": "realized",
                                "net_value_base": "30.0000",
                            },
                        ]
                    },
                }
            ]
        },
        stage_definitions=[
            {"gate_number": 1, "from_stage": "identified", "to_stage": "validated"},
            {"gate_number": 2, "from_stage": "validated", "to_stage": "planned"},
            {"gate_number": 3, "from_stage": "planned", "to_stage": "committed"},
            {"gate_number": 4, "from_stage": "committed", "to_stage": "executing"},
            {"gate_number": 5, "from_stage": "executing", "to_stage": "realized"},
        ],
    )

    item = waterline["items"][0]
    assert item["l1"] == "10.0000"
    assert item["l3"] == "20.0000"
    assert item["below_waterline"] == "30.0000"
    assert item["above_waterline"] == "100.0000"


def test_executive_summary_pdf_uses_dashboard_context() -> None:
    service = DashboardService(_Repo())  # type: ignore[arg-type]

    def fake_dashboard_data(**_: object) -> dict[str, object]:
        return {
            "summary": {"total_initiatives": 3, "at_risk": 1, "pending_approvals": 2},
            "value_bridge": {
                "benefits_base": "100.0000",
                "benefits_high": "150.0000",
                "benefits_actual": "80.0000",
                "costs_plan": "25.0000",
                "costs_actual": "30.0000",
                "net_base": "75.0000",
                "net_actual": "50.0000",
            },
            "kpi_pulse": {"health_score": "66.7", "missing_base": 1},
            "risk_heatmap": {"high_medium": 1},
            "recent_activity": [{"initiative_id": "init-1", "rag_status": "red"}],
            "value_matrix": {
                "totals": {
                    "total": {
                        "initiatives": [
                            {"id": "init-1", "name": "Korea pricing launch", "actual": "80.0000"}
                        ]
                    }
                }
            },
        }

    service.get_dashboard_data = fake_dashboard_data  # type: ignore[method-assign]

    pdf = service.generate_executive_summary_pdf(
        user_id=UUID("22222222-2222-2222-2222-222222222222"),
        role="transformation_office",
    )

    assert pdf.startswith(b"%PDF-1.4")
    assert b"Transmuter Executive Summary" in pdf
    assert b"Resolve 2 pending gate approvals" in pdf
