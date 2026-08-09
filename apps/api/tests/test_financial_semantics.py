from __future__ import annotations

import pytest

from app.domain.financial_semantics import (
    FinancialSemanticConfigurationError,
    definitions_by_semantic_role,
    missing_semantic_roles,
    project_financial_entries,
)


def test_projection_uses_semantic_role_not_key_or_label() -> None:
    definitions = [
        {
            "id": "metric-1",
            "key": "tenant_metric_renamed",
            "label": "My renamed value",
            "semantic_role": "gross_profit_uplift",
            "aggregation": "sum",
            "is_active": True,
        }
    ]
    scenarios = [
        {
            "id": "scenario-1",
            "key": "plan_base",
            "kind": "plan",
            "is_primary": True,
            "is_active": True,
        }
    ]
    values = [
        {
            "initiative_id": "initiative-1",
            "metric_definition_id": "metric-1",
            "scenario_id": "scenario-1",
            "year": 2028,
            "month": 4,
            "value": "9999999999.9999",
        }
    ]

    projected = project_financial_entries(values, definitions, scenarios)

    assert projected[0]["gm_uplift_base"] == "9999999999.9999"
    assert projected[0]["quarter"] == 2


def test_duplicate_active_semantic_role_is_rejected() -> None:
    definitions = [
        {"id": "one", "semantic_role": "revenue_uplift", "is_active": True},
        {"id": "two", "semantic_role": "revenue_uplift", "is_active": True},
    ]

    with pytest.raises(FinancialSemanticConfigurationError):
        definitions_by_semantic_role(definitions)


def test_missing_semantic_roles_are_explicit() -> None:
    definitions = [
        {"id": "one", "semantic_role": "revenue_uplift", "is_active": True}
    ]

    assert missing_semantic_roles(
        definitions, {"revenue_uplift", "gross_profit_uplift"}
    ) == ["gross_profit_uplift"]
