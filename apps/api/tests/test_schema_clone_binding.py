"""Exercise the clone's actual SQL transformation without database mutation."""

import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "script_name",
    [
        "clone_schema_to_dev.sh",
        "migrate_supabase_schema_to_transmuter.sh",
    ],
)
@pytest.mark.parametrize(
    "source,target", [("transmuter", "transmuter_dev"), ("public", "transmuter")]
)
def test_clone_rebinds_function_paths_claims_and_preserves_acl(
    tmp_path: Path,
    script_name: str,
    source: str,
    target: str,
) -> None:
    root = Path(__file__).resolve().parents[3]
    script = (root / "infra/hostinger" / script_name).read_text()
    transform = script.split("<<'PY_REBIND'\n", 1)[1].split("\nPY_REBIND", 1)[0]
    raw = tmp_path / "source.sql"
    rewritten = tmp_path / "target.sql"
    raw.write_text(
        """CREATE SCHEMA "transmuter";
CREATE FUNCTION "transmuter"."current_tenant_id"() RETURNS uuid
    LANGUAGE sql SECURITY DEFINER
    SET "search_path" TO 'pg_catalog', 'transmuter', 'pg_temp'
    AS $$ SELECT tenant_id FROM "transmuter"."users"
      WHERE auth.jwt()->'app_metadata'->'transmuter_authorization_transmuter' IS NOT NULL $$;
REVOKE ALL ON FUNCTION "transmuter"."current_tenant_id"() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION "transmuter"."current_tenant_id"() TO "authenticated";
GRANT SELECT ("id") ON TABLE "transmuter"."integration_connections" TO "authenticated";
ALTER DEFAULT PRIVILEGES FOR ROLE "postgres" IN SCHEMA "transmuter" REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
""".replace('"transmuter"', f'"{source}"')
        .replace("'transmuter'", f"'{source}'")
        .replace("transmuter_authorization_transmuter", f"transmuter_authorization_{source}")
    )
    subprocess.run(
        [sys.executable, "-c", transform, str(raw), str(rewritten), source, target], check=True
    )
    result = rewritten.read_text()
    assert f"SET \"search_path\" TO 'pg_catalog', '{target}', 'pg_temp'" in result
    assert f"'transmuter_authorization_{target}'" in result
    assert f'GRANT SELECT ("id") ON TABLE "{target}"."integration_connections"' in result
    assert f'IN SCHEMA "{target}" REVOKE EXECUTE' in result
    assert f'"{source}".' not in result
    assert f"'{source}'" not in result
    assert "--no-privileges" not in script
    assert "GRANT EXECUTE ON ALL FUNCTIONS" not in script
    assert "REVOKE TRUNCATE, REFERENCES, TRIGGER ON ALL TABLES" in script
    assert "REVOKE ALL ON FUNCTION %s FROM PUBLIC, anon, authenticated, service_role" in script
