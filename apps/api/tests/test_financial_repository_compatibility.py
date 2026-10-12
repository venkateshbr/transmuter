"""Regression checks for the compatibility grid over the canonical monthly model."""

from __future__ import annotations

from copy import deepcopy
from uuid import UUID

import pytest

from app.domain.financial_semantics import FinancialSemanticConfigurationError
from app.repositories.financial import FinancialRepository


class CanonicalClient:
    """Reject queries using columns absent from the migrated metric-values table."""

    def __init__(self, values: list[dict]) -> None:
        self.values = values
        self.filters: dict[str, str] = {}

    def table(self, name: str) -> CanonicalClient:
        assert name == "financial_metric_values"
        return self

    def select(self, columns: str) -> CanonicalClient:
        assert columns == "*"
        return self

    def eq(self, column: str, value: str) -> CanonicalClient:
        assert column in {"tenant_id", "initiative_id"}
        self.filters[column] = value
        return self

    def order(self, column: str) -> CanonicalClient:
        assert column in {"year", "month"}
        return self

    def execute(self) -> object:
        from types import SimpleNamespace

        return SimpleNamespace(
            data=[
                row
                for row in self.values
                if all(row[key] == val for key, val in self.filters.items())
            ]
        )


class Repository(FinancialRepository):
    def __init__(self, values: list[dict]) -> None:
        super().__init__(CanonicalClient(values), UUID(int=1))
        self.saved: list[dict] = []

    def list_metric_definitions(self) -> list[dict]:
        return [{"id": "definition", "key": "tenant_savings"}]

    def list_financial_scenarios(self) -> list[dict]:
        return [{"id": key, "key": key} for key in ("plan_base", "plan_high", "actual")]

    def upsert_configurable_metric_values_batch(
        self, initiative_id: str, rows: list[dict], user_id: str | None = None
    ) -> list[dict]:
        assert initiative_id == "initiative"
        self.saved.extend(rows)
        return rows


def value(scenario: str, amount: str, **extra: object) -> dict:
    return {
        "id": f"canonical-{scenario}",
        "tenant_id": str(UUID(int=1)),
        "initiative_id": "initiative",
        "metric_definition_id": "definition",
        "scenario_id": scenario,
        "year": 2028,
        "month": 4,
        "benefit_line_id": None,
        "value": amount,
        **extra,
    }


def test_scalar_projection_preserves_precision_scope_and_detailed_values() -> None:
    values = [
        value("plan_base", "9999999999.9999"),
        value("plan_high", "10000000000.0000"),
        value("actual", "0.0000"),
        value("plan_base", "123.4567", benefit_line_id="detailed-line"),
        value("plan_base", "999.0000", tenant_id=str(UUID(int=2))),
        value("plan_base", "888.0000", initiative_id="other-initiative"),
    ]
    original = deepcopy(values)
    repo = Repository(values)

    projected = repo.list_metric_values("initiative")

    assert projected == [
        {
            "tenant_id": str(UUID(int=1)),
            "initiative_id": "initiative",
            "metric_definition_id": "definition",
            "benefit_line_id": None,
            "source_value_ids": {
                key: f"canonical-{key}" for key in ("plan_base", "plan_high", "actual")
            },
            "metric_key": "tenant_savings",
            "year": 2028,
            "quarter": 2,
            "month": 4,
            "value_base": "9999999999.9999",
            "value_high": "10000000000.0000",
            "value_actual": "0.0000",
        }
    ]
    from app.services.financial import FinancialService

    assert FinancialService._reporting_metric_values(projected) == projected
    assert "id" not in projected[0]  # A grouped row has several canonical source IDs.
    assert values == original
    repo.upsert_metric_values_batch("initiative", projected)
    assert [row["value"] for row in repo.saved] == [
        "9999999999.9999",
        "10000000000.0000",
        "0.0000",
    ]
    assert all(row["benefit_line_id"] is None for row in repo.saved)
    assert all("metric_key" not in row and "quarter" not in row for row in repo.saved)
    assert values == original


def test_unsubmitted_actuals_remain_absent_and_quarter_maps_to_first_month() -> None:
    repo = Repository([value("plan_base", "12.3456")])
    assert repo.list_metric_values("initiative")[0]["value_actual"] is None
    row = {
        "metric_key": "tenant_savings",
        "year": 2028,
        "quarter": 3,
        "value_base": "12.3456",
        "value_high": "13.0000",
        "value_actual": None,
    }
    original = deepcopy(row)
    repo.upsert_metric_values_batch("initiative", [row])
    assert [item["month"] for item in repo.saved] == [7, 7]
    assert [item["scenario_id"] for item in repo.saved] == ["plan_base", "plan_high"]
    assert row == original


def test_unknown_metric_rejects_batch_before_any_write() -> None:
    repo = Repository([])
    with pytest.raises(FinancialSemanticConfigurationError, match="configured metric"):
        repo.upsert_metric_values_batch(
            "initiative",
            [
                {"metric_key": "tenant_savings", "year": 2028, "month": 1, "value_base": "1"},
                {"metric_key": "missing", "year": 2028, "month": 1, "value_base": "2"},
            ],
        )
    assert repo.saved == []


def test_database_errors_are_visible_instead_of_an_empty_financial_grid() -> None:
    class BrokenRepository(Repository):
        def list_configurable_metric_values(self, initiative_id: str) -> list[dict]:
            raise RuntimeError("canonical financial query failed")

    with pytest.raises(RuntimeError, match="canonical financial query failed"):
        BrokenRepository([]).list_metric_values("initiative")
