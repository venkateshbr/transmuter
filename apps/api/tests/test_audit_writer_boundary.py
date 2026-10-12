from __future__ import annotations

from types import SimpleNamespace
from uuid import UUID

from app.repositories.audit import AuditRepository


class ReadClient:
    def table(self, name: str) -> ReadClient:
        assert name == "audit_log"
        return self

    def select(self, columns: str) -> ReadClient:
        return self

    def eq(self, key: str, value: str) -> ReadClient:
        assert (key, value) == ("tenant_id", str(UUID(int=1)))
        return self

    def order(self, *args: object, **kwargs: object) -> ReadClient:
        return self

    def limit(self, limit: int) -> ReadClient:
        return self

    def execute(self) -> object:
        return SimpleNamespace(data=[{"action": "scoped_read"}])

    def insert(self, data: dict) -> ReadClient:
        raise AssertionError("User-scoped clients must never author system audit events")


class SystemWriter:
    payload: dict

    def table(self, name: str) -> SystemWriter:
        assert name == "audit_log"
        return self

    def insert(self, data: dict) -> SystemWriter:
        self.payload = data
        return self

    def execute(self) -> object:
        return SimpleNamespace(data=[self.payload])


def test_audit_reads_stay_scoped_and_writes_use_separate_trusted_writer() -> None:
    writer = SystemWriter()
    repo = AuditRepository(ReadClient(), UUID(int=1), writer_factory=lambda: writer)
    assert repo.list_logs() == [{"action": "scoped_read"}]
    result = repo.log_change(
        action="update",
        entity_type="initiative",
        entity_id=str(UUID(int=3)),
        actor_id=str(UUID(int=2)),
        after_data={"email": "synthetic@example.invalid", "amount": "123.4567"},
    )
    assert result["tenant_id"] == str(UUID(int=1))
    assert result["user_id"] == str(UUID(int=2))
    assert result["entity_id"] == str(UUID(int=3))
    assert result["after_data"] == {"email": "[redacted]", "amount": "123.4567"}


def test_allocation_audit_uses_system_writer_and_cannot_override_server_tenant() -> None:
    from app.repositories.executive_control import ExecutiveControlRepository

    class AllocationWriter(SystemWriter):
        def table(self, name: str) -> AllocationWriter:
            assert name == "shared_cost_allocation_audit_events"
            return self

    writer = AllocationWriter()
    repo = ExecutiveControlRepository(
        ReadClient(), UUID(int=1), audit_writer_factory=lambda: writer
    )
    repo.create_audit_event(
        {"tenant_id": str(UUID(int=999)), "action": "allocate", "actor_id": str(UUID(int=2))}
    )
    assert writer.payload["tenant_id"] == str(UUID(int=1))
    assert writer.payload["action"] == "allocate"
    assert writer.payload["actor_id"] == str(UUID(int=2))
