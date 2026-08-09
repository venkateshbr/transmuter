"""Tenant financial semantic-role resolution and clean-model projections."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


class FinancialSemanticConfigurationError(ValueError):
    """Raised when an active tenant catalogue has ambiguous semantic meaning."""


def definitions_by_semantic_role(
    definitions: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Index active definitions by stable role and reject ambiguous bindings."""
    indexed: dict[str, dict[str, Any]] = {}
    for definition in definitions:
        if not definition.get("is_active", True):
            continue
        role = str(definition.get("semantic_role") or "").strip()
        if not role:
            continue
        if role in indexed:
            raise FinancialSemanticConfigurationError(
                f"Financial semantic role '{role}' is assigned to more than one active metric."
            )
        indexed[role] = definition
    return indexed


def missing_semantic_roles(
    definitions: list[dict[str, Any]], required_roles: set[str]
) -> list[str]:
    indexed = definitions_by_semantic_role(definitions)
    return sorted(required_roles - set(indexed))


def project_financial_entries(
    metric_values: list[dict[str, Any]],
    definitions: list[dict[str, Any]],
    scenarios: list[dict[str, Any]],
    *,
    initiative_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Project clean metric values into the established reporting response shape."""
    definitions_by_semantic_role(definitions)
    definitions_by_id = {
        str(row["id"]): row for row in definitions if row.get("is_active", True)
    }
    scenarios_by_id = {
        str(row["id"]): row for row in scenarios if row.get("is_active", True)
    }
    grouped: dict[tuple[str, int, int], dict[str, Any]] = {}

    for value_row in metric_values:
        initiative_id = str(value_row.get("initiative_id") or "")
        if not initiative_id or (initiative_ids is not None and initiative_id not in initiative_ids):
            continue
        definition = definitions_by_id.get(str(value_row.get("metric_definition_id")))
        scenario = scenarios_by_id.get(str(value_row.get("scenario_id")))
        if not definition or not scenario or definition.get("aggregation") == "formula":
            continue
        suffix = _scenario_suffix(scenario)
        slot_prefix = _slot_prefix(definition)
        if not suffix or not slot_prefix:
            continue
        year = int(value_row["year"])
        month = int(
            value_row.get("month")
            or ((int(value_row.get("quarter") or 1) - 1) * 3 + 1)
        )
        key = (initiative_id, year, month)
        entry = grouped.setdefault(
            key,
            {
                "initiative_id": initiative_id,
                "year": year,
                "quarter": ((month - 1) // 3) + 1,
                "month": month,
                "revenue_uplift_base": Decimal("0"),
                "revenue_uplift_high": Decimal("0"),
                "revenue_uplift_actual": Decimal("0"),
                "gm_uplift_base": Decimal("0"),
                "gm_uplift_high": Decimal("0"),
                "gm_uplift_actual": Decimal("0"),
            },
        )
        entry[f"{slot_prefix}_{suffix}"] += Decimal(str(value_row.get("value") or "0"))

    return [
        {
            key: _money(value) if isinstance(value, Decimal) else value
            for key, value in row.items()
        }
        for row in grouped.values()
    ]


def _slot_prefix(definition: dict[str, Any]) -> str | None:
    role = str(definition.get("semantic_role") or "")
    if role == "revenue_uplift":
        return "revenue_uplift"
    if role in {"gross_profit_uplift", "cost_savings"}:
        return "gm_uplift"
    return None


def _scenario_suffix(scenario: dict[str, Any]) -> str | None:
    key = str(scenario.get("key") or "")
    if key == "plan_base":
        return "base"
    if key == "plan_high":
        return "high"
    if key == "actual" or scenario.get("kind") == "actual":
        return "actual"
    if scenario.get("kind") == "plan" and scenario.get("is_primary"):
        return "base"
    return None


def _money(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.0001")))
