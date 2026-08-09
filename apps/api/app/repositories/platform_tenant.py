"""Platform-only tenant lifecycle data access."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from supabase import Client


class PlatformTenantRepository:
    def __init__(self, client: Client) -> None:
        self._client = client

    def get_tenant(self, tenant_id: UUID) -> dict[str, Any] | None:
        response = (
            self._client.table("organizations")
            .select("id, name, slug")
            .eq("id", str(tenant_id))
            .maybe_single()
            .execute()
        )
        return response.data if response else None

    def tenant_data_counts(self, tenant_id: UUID) -> dict[str, int]:
        response = self._client.rpc(
            "platform_tenant_data_counts",
            {"p_tenant_id": str(tenant_id)},
        ).execute()
        data = response.data if response else {}
        if isinstance(data, list):
            data = data[0] if data else {}
        return {str(table): int(count) for table, count in (data or {}).items()}

    def delete_tenant_data(self, tenant_id: UUID, confirmation_slug: str) -> dict[str, Any]:
        response = self._client.rpc(
            "platform_delete_tenant_data",
            {
                "p_tenant_id": str(tenant_id),
                "p_confirm_slug": confirmation_slug,
            },
        ).execute()
        data = response.data if response else {}
        if isinstance(data, list):
            data = data[0] if data else {}
        return dict(data or {})

    def delete_auth_user(self, user_id: str) -> None:
        self._client.auth.admin.delete_user(user_id)
