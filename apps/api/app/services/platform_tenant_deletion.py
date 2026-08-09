"""Atomic platform tenant deletion orchestration."""

from __future__ import annotations

import logging
from typing import Any, Final
from uuid import UUID

from fastapi import HTTPException, status
from supabase import Client

from app.repositories.platform_tenant import PlatformTenantRepository

logger = logging.getLogger(__name__)

PLATFORM_TENANT_ID: Final = UUID("00000000-0000-0000-0000-000000000000")

TENANT_OBJECT_GROUPS: Final[dict[str, tuple[str, ...]]] = {
    "users": ("users", "user_invites"),
    "initiatives": (
        "initiatives",
        "initiative_team",
        "initiative_dependencies",
        "initiative_intake_workflow_runs",
        "initiative_value_realization_notes",
    ),
    "financials": (
        "bankable_plans",
        "benefit_realization_ledger",
        "financial_attribute_definitions",
        "financial_benefit_line_validation_events",
        "financial_benefit_lines",
        "financial_bridge_metric_memberships",
        "financial_bridge_rows",
        "financial_cell_assumptions",
        "financial_config_groups",
        "financial_config_items",
        "financial_cost_categories",
        "financial_cost_lines",
        "financial_entries",
        "financial_forecasts",
        "financial_initiative_annual_baselines",
        "financial_metric_catalog_installations",
        "financial_metric_definitions",
        "financial_metric_formula_dependencies",
        "financial_metric_values",
        "financial_scenarios",
        "financial_tenant_annual_baselines",
        "initiative_financial_scope",
        "initiative_financial_selections",
        "shared_cost_allocation_audit_events",
        "shared_cost_allocation_exceptions",
        "shared_cost_allocation_rules",
        "shared_cost_allocation_runs",
        "shared_cost_allocation_targets",
        "shared_cost_allocation_weights",
        "shared_cost_allocations",
        "shared_cost_pool_periods",
        "shared_cost_pools",
        "shared_cost_reporting_settings",
        "workstream_target_locks",
    ),
    "kpis": ("kpis", "kpi_entries"),
    "risks": ("risks",),
    "milestones": ("milestones", "milestone_checklist", "milestone_dependencies"),
    "meetings": (
        "meetings",
        "meeting_attendees",
        "meeting_initiatives",
        "meeting_workstreams",
        "meeting_sessions",
        "meeting_session_agenda_items",
        "meeting_session_attendees",
        "meeting_artifacts",
        "meeting_external_events",
        "meeting_notes_workflow_runs",
        "agenda_items",
    ),
    "action_items": ("action_items",),
    "governance": (
        "gate_criteria",
        "gate_submissions",
        "stage_gates",
        "stage_gate_definitions",
    ),
    "billing": ("tenant_subscriptions", "signup_intents", "subscription_plans"),
    "status_updates": ("status_updates", "nudge_log"),
    "audit_and_ai": ("audit_log", "agent_audit_log", "agent_corrections", "agent_metrics"),
    "master_data": (
        "business_units",
        "workstreams",
        "user_workstreams",
        "initiative_business_units",
    ),
    "integrations": ("integration_connections", "integration_oauth_states"),
    "dashboards": ("tenant_dashboard_config", "dashboard_layouts"),
    "documents": ("portfolio_rag_documents",),
}


class PlatformTenantDeletionService:
    def __init__(self, client: Client) -> None:
        self._repository = PlatformTenantRepository(client)

    def preview(self, tenant_id: UUID) -> dict[str, Any]:
        self.validate_tenant_id(tenant_id)
        tenant = self._repository.get_tenant(tenant_id)
        if tenant is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
        table_counts = self._repository.tenant_data_counts(tenant_id)
        return {
            "tenant_id": str(tenant_id),
            "tenant_slug": tenant["slug"],
            "tenant_name": tenant["name"],
            "object_counts": object_counts(table_counts),
            "table_counts": table_counts,
        }

    def delete(self, tenant_id: UUID, confirmation_slug: str) -> dict[str, Any]:
        self.validate_tenant_id(tenant_id)
        result = self._repository.delete_tenant_data(tenant_id, confirmation_slug)
        deletion_status = result.get("status")
        if deletion_status == "not_found":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
        if deletion_status == "confirmation_mismatch":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Confirmation slug does not match tenant slug",
            )
        if deletion_status == "protected_platform_tenant":
            self.validate_tenant_id(tenant_id)
        if deletion_status != "deleted" or not result.get("deleted"):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Tenant data deletion did not complete",
            )

        auth_deleted = 0
        auth_errors: list[dict[str, str]] = []
        for user_id in result.pop("auth_user_ids", []) or []:
            try:
                self._repository.delete_auth_user(str(user_id))
                auth_deleted += 1
            except Exception:  # noqa: BLE001 - cross-system cleanup is reported.
                logger.exception(
                    "Supabase Auth cleanup failed after tenant database deletion",
                    extra={"tenant_id": str(tenant_id), "auth_user_id": str(user_id)},
                )
                auth_errors.append({"id": str(user_id), "error": "Auth account cleanup failed"})

        table_counts = {
            str(table): int(count)
            for table, count in (result.pop("table_counts", {}) or {}).items()
        }
        return {
            **result,
            "deleted_rows": table_counts,
            "object_counts": object_counts(table_counts),
            "auth_users_deleted": auth_deleted,
            "auth_user_errors": auth_errors,
            "cleanup_status": "complete"
            if not auth_errors
            else "database_deleted_auth_cleanup_incomplete",
        }

    @staticmethod
    def validate_tenant_id(tenant_id: UUID) -> None:
        if tenant_id == PLATFORM_TENANT_ID:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Platform pseudo-tenant cannot be deleted",
            )


def object_counts(table_counts: dict[str, int]) -> dict[str, int]:
    grouped_tables = {table for tables in TENANT_OBJECT_GROUPS.values() for table in tables}
    counts = {
        group: sum(table_counts.get(table, 0) for table in tables)
        for group, tables in TENANT_OBJECT_GROUPS.items()
    }
    counts["other"] = sum(
        count for table, count in table_counts.items() if table not in grouped_tables
    )
    return counts
