from __future__ import annotations

from typing import Any
from uuid import UUID

import pytest
from fastapi import HTTPException

from app.services.platform_tenant_deletion import PlatformTenantDeletionService

TENANT_ID = UUID("b7a91745-5542-4aeb-8125-474e221b8f37")


class _FakeRepository:
    def __init__(self) -> None:
        self.auth_deleted: list[str] = []
        self.auth_failure_ids: set[str] = set()
        self.delete_result: dict[str, Any] = {
            "status": "deleted",
            "deleted": True,
            "tenant_id": str(TENANT_ID),
            "tenant_slug": "disposable-tenant",
            "tenant_name": "Disposable tenant",
            "table_counts": {
                "financial_metric_definitions": 13,
                "integration_connections": 1,
                "future_tenant_table": 2,
                "users": 2,
            },
            "auth_user_ids": ["user-one", "user-two"],
            "organization_deleted": 1,
        }

    def get_tenant(self, tenant_id: UUID) -> dict[str, Any] | None:
        return {
            "id": str(tenant_id),
            "slug": "disposable-tenant",
            "name": "Disposable tenant",
        }

    def tenant_data_counts(self, tenant_id: UUID) -> dict[str, int]:
        assert tenant_id == TENANT_ID
        return dict(self.delete_result["table_counts"])

    def delete_tenant_data(self, tenant_id: UUID, confirmation_slug: str) -> dict[str, Any]:
        assert tenant_id == TENANT_ID
        assert confirmation_slug == "disposable-tenant"
        return dict(self.delete_result)

    def delete_auth_user(self, user_id: str) -> None:
        if user_id in self.auth_failure_ids:
            raise RuntimeError("Auth provider unavailable")
        self.auth_deleted.append(user_id)


def _service(repository: _FakeRepository) -> PlatformTenantDeletionService:
    service = PlatformTenantDeletionService.__new__(PlatformTenantDeletionService)
    service._repository = repository
    return service


def test_preview_groups_known_data_and_surfaces_future_tables_as_other() -> None:
    repository = _FakeRepository()

    preview = _service(repository).preview(TENANT_ID)

    assert preview["object_counts"]["financials"] == 13
    assert preview["object_counts"]["integrations"] == 1
    assert preview["object_counts"]["users"] == 2
    assert preview["object_counts"]["other"] == 2


def test_database_deletion_remains_successful_when_auth_cleanup_needs_retry() -> None:
    repository = _FakeRepository()
    repository.auth_failure_ids.add("user-two")

    result = _service(repository).delete(TENANT_ID, "disposable-tenant")

    assert result["deleted"] is True
    assert result["cleanup_status"] == "database_deleted_auth_cleanup_incomplete"
    assert result["auth_users_deleted"] == 1
    assert result["auth_user_errors"] == [
        {"id": "user-two", "error": "Auth account cleanup failed"}
    ]
    assert repository.auth_deleted == ["user-one"]


def test_confirmation_mismatch_is_reported_as_bad_request() -> None:
    repository = _FakeRepository()
    repository.delete_result = {"status": "confirmation_mismatch", "deleted": False}

    with pytest.raises(HTTPException) as error:
        _service(repository).delete(TENANT_ID, "disposable-tenant")

    assert error.value.status_code == 400
