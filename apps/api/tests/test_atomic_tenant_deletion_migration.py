from pathlib import Path

MIGRATION = (
    Path(__file__).parents[3]
    / "supabase"
    / "migrations"
    / "20260809000001_atomic_tenant_deletion.sql"
)


def test_atomic_tenant_deletion_is_service_role_only_and_transactional() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")

    assert "BEGIN;" in sql[:256]
    assert sql.rstrip().endswith("COMMIT;")
    assert "CREATE OR REPLACE FUNCTION platform_delete_tenant_data" in sql
    assert "FOR UPDATE;" in sql
    assert "DELETE FROM organizations WHERE id = p_tenant_id;" in sql
    assert (
        "GRANT EXECUTE ON FUNCTION platform_delete_tenant_data(UUID, TEXT) TO service_role" in sql
    )
    assert "FROM PUBLIC, anon, authenticated" in sql


def test_every_tenant_table_is_discovered_and_global_price_config_is_excluded() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")

    assert "information_schema.columns" in sql
    assert "columns.column_name = 'tenant_id'" in sql
    assert "columns.table_name <> 'platform_billing_price_config'" in sql
    assert "Tenant tables without ON DELETE CASCADE organization FK" in sql
    assert "REFERENCES %I.organizations(id) ON DELETE CASCADE" in sql


def test_preview_counts_and_auth_user_ids_are_captured_before_delete() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")

    counts_index = sql.index("table_counts := platform_tenant_data_counts(p_tenant_id);")
    users_index = sql.index("FROM users\n  WHERE tenant_id = p_tenant_id;")
    delete_index = sql.index("DELETE FROM organizations WHERE id = p_tenant_id;")

    assert counts_index < delete_index
    assert users_index < delete_index
    assert "'auth_user_ids', auth_user_ids" in sql
