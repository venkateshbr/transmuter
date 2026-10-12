from __future__ import annotations

# ruff: noqa: E402, I001

import json
import os
from uuid import UUID, uuid4

import psycopg
import pytest
from dotenv import load_dotenv
from psycopg import sql

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../../../.env"))

from app.core.config import settings  # noqa: E402


DEFAULT_DB_SCHEMA = "public"


pytestmark = pytest.mark.skipif(
    not settings.database_url,
    reason="DATABASE_URL is required for live PostgreSQL RLS behavior tests.",
)


def test_cross_tenant_select_is_filtered_by_rls_claims() -> None:
    tenant_a = uuid4()
    tenant_b = uuid4()
    user_id = uuid4()

    with _connect_database() as conn:
        with conn.cursor() as cur:
            _seed_tenants_and_business_units(cur, tenant_a, tenant_b)
            _seed_user(cur, user_id, tenant_a, role="transformation_office")
            _act_as_user(
                cur,
                user_id,
                {
                    "app_metadata": {
                        _authorization_key(): {
                            "tenant_id": str(tenant_a),
                            "role": "transformation_office",
                        }
                    }
                },
            )

            cur.execute("select name from business_units order by name")

            assert cur.fetchall() == [("Tenant A Unit",)]
        conn.rollback()


def test_wrong_tenant_insert_is_blocked_by_rls() -> None:
    tenant_a = uuid4()
    tenant_b = uuid4()
    user_id = uuid4()

    with _connect_database() as conn:
        with conn.cursor() as cur:
            _seed_tenants_and_business_units(cur, tenant_a, tenant_b)
            _seed_user(cur, user_id, tenant_a, role="transformation_office")
            _act_as_user(
                cur,
                user_id,
                {
                    "app_metadata": {
                        _authorization_key(): {
                            "tenant_id": str(tenant_a),
                            "role": "transformation_office",
                        }
                    }
                },
            )

            _assert_insert_blocked(cur, tenant_b)
        conn.rollback()


@pytest.mark.parametrize("mismatch", ["tenant", "tenant_format", "role"])
def test_mismatched_authorization_claims_have_no_rls_identity(mismatch: str) -> None:
    tenant_a = uuid4()
    tenant_b = uuid4()
    user_id = uuid4()
    claim_tenant_id = str(tenant_b if mismatch == "tenant" else tenant_a)
    if mismatch == "tenant_format":
        claim_tenant_id = f"{{{claim_tenant_id}}}"
    claim_role = "viewer" if mismatch == "role" else "transformation_office"

    with _connect_database() as conn:
        with conn.cursor() as cur:
            _seed_tenants_and_business_units(cur, tenant_a, tenant_b)
            _seed_user(cur, user_id, tenant_a, role="transformation_office")
            _act_as_user(
                cur,
                user_id,
                {
                    "app_metadata": {
                        _authorization_key(): {
                            "tenant_id": claim_tenant_id,
                            "role": claim_role,
                        }
                    },
                    "tenant_id": str(tenant_a),
                    "app_role": "transformation_office",
                    "user_metadata": {
                        "tenant_id": str(tenant_a),
                        "role": "transformation_office",
                    },
                },
            )

            _assert_rls_identity_rejected(cur, tenant_a)
        conn.rollback()


def test_user_metadata_only_claims_have_no_rls_identity() -> None:
    tenant_a = uuid4()
    tenant_b = uuid4()
    user_id = uuid4()

    with _connect_database() as conn:
        with conn.cursor() as cur:
            _seed_tenants_and_business_units(cur, tenant_a, tenant_b)
            _seed_user(cur, user_id, tenant_a, role="transformation_office")
            _act_as_user(
                cur,
                user_id,
                {
                    "app_metadata": {"provider": "email"},
                    "user_metadata": {
                        "tenant_id": str(tenant_a),
                        "role": "transformation_office",
                    },
                },
            )

            _assert_rls_identity_rejected(cur, tenant_a)
        conn.rollback()


@pytest.mark.parametrize("present_key", ["tenant_id", "role"])
def test_partial_app_metadata_does_not_fall_back_to_legacy_claims(
    present_key: str,
) -> None:
    tenant_a = uuid4()
    tenant_b = uuid4()
    user_id = uuid4()
    app_metadata = {
        _authorization_key(): {
            present_key: (str(tenant_a) if present_key == "tenant_id" else "transformation_office")
        }
    }

    with _connect_database() as conn:
        with conn.cursor() as cur:
            _seed_tenants_and_business_units(cur, tenant_a, tenant_b)
            _seed_user(cur, user_id, tenant_a, role="transformation_office")
            _act_as_user(
                cur,
                user_id,
                {
                    "app_metadata": app_metadata,
                    "tenant_id": str(tenant_a),
                    "app_role": "transformation_office",
                },
            )

            _assert_rls_identity_rejected(cur, tenant_a)
        conn.rollback()


def test_wrong_schema_authorization_scope_has_no_rls_identity() -> None:
    tenant_a = uuid4()
    tenant_b = uuid4()
    user_id = uuid4()

    with _connect_database() as conn:
        with conn.cursor() as cur:
            _seed_tenants_and_business_units(cur, tenant_a, tenant_b)
            _seed_user(cur, user_id, tenant_a, role="transformation_office")
            _act_as_user(
                cur,
                user_id,
                {
                    "app_metadata": {
                        "transmuter_authorization_wrong_schema": {
                            "tenant_id": str(tenant_a),
                            "role": "transformation_office",
                        }
                    }
                },
            )

            _assert_rls_identity_rejected(cur, tenant_a)
        conn.rollback()


@pytest.mark.parametrize("identity", ["inactive", "unknown"])
def test_inactive_or_unknown_user_has_no_rls_identity(identity: str) -> None:
    tenant_a = uuid4()
    tenant_b = uuid4()
    canonical_user_id = uuid4()
    token_user_id = uuid4() if identity == "unknown" else canonical_user_id

    with _connect_database() as conn:
        with conn.cursor() as cur:
            _seed_tenants_and_business_units(cur, tenant_a, tenant_b)
            _seed_user(
                cur,
                canonical_user_id,
                tenant_a,
                role="transformation_office",
                user_status="deactivated" if identity == "inactive" else "active",
            )
            _act_as_user(
                cur,
                token_user_id,
                {
                    "app_metadata": {
                        _authorization_key(): {
                            "tenant_id": str(tenant_a),
                            "role": "transformation_office",
                        }
                    }
                },
            )

            _assert_rls_identity_rejected(cur, tenant_a)
        conn.rollback()


def test_matching_legacy_signed_claims_resolve_canonical_rls_identity() -> None:
    tenant_a = uuid4()
    tenant_b = uuid4()
    user_id = uuid4()

    with _connect_database() as conn:
        with conn.cursor() as cur:
            _seed_tenants_and_business_units(cur, tenant_a, tenant_b)
            _seed_user(cur, user_id, tenant_a, role="transformation_office")
            _act_as_user(
                cur,
                user_id,
                {
                    "tenant_id": str(tenant_a),
                    "app_role": "transformation_office",
                },
            )

            cur.execute("select current_tenant_id(), current_user_role()")
            assert cur.fetchone() == (tenant_a, "transformation_office")
            cur.execute("select name from business_units order by name")
            assert cur.fetchall() == [("Tenant A Unit",)]
        conn.rollback()


@pytest.mark.parametrize("role", ["viewer", "initiative_owner"])
def test_direct_operating_writes_and_derived_upstream_pressure(role: str) -> None:
    tenant_a, tenant_b, actor, other_owner = (uuid4() for _ in range(4))
    owned_init, upstream_init, downstream, upstream, indirect = (uuid4() for _ in range(5))
    foreign_init, foreign_milestone = uuid4(), uuid4()
    with _connect_database() as conn:
        with conn.cursor() as cur:
            _seed_tenants_and_business_units(cur, tenant_a, tenant_b)
            _seed_user(cur, actor, tenant_a, role=role)
            _seed_user(cur, other_owner, tenant_a, role="initiative_owner")
            for initiative, owner, code in [
                (owned_init, actor, "OWN-001"),
                (upstream_init, other_owner, "UP-001"),
            ]:
                cur.execute(
                    "INSERT INTO initiatives (id,tenant_id,initiative_code,name,stage,owner_id) VALUES (%s,%s,%s,'RLS fixture','identified',%s)",
                    (initiative, tenant_a, code, owner),
                )
            for milestone, initiative in [
                (downstream, owned_init),
                (upstream, upstream_init),
                (indirect, owned_init),
            ]:
                cur.execute(
                    "INSERT INTO milestones (id,tenant_id,initiative_id,name,planned_end,status) VALUES (%s,%s,%s,'Pressure fixture',current_date+365,'not_started')",
                    (milestone, tenant_a, initiative),
                )
            for before, after in [(upstream, downstream), (downstream, indirect)]:
                cur.execute(
                    "INSERT INTO milestone_dependencies (tenant_id,upstream_milestone_id,downstream_milestone_id) VALUES (%s,%s,%s)",
                    (tenant_a, before, after),
                )
            cur.execute(
                "INSERT INTO initiatives (id,tenant_id,initiative_code,name,stage) VALUES (%s,%s,'FOREIGN-001','Other tenant','identified')",
                (foreign_init, tenant_b),
            )
            cur.execute(
                "INSERT INTO milestones (id,tenant_id,initiative_id,name) VALUES (%s,%s,%s,'Foreign milestone')",
                (foreign_milestone, tenant_b, foreign_init),
            )
            for completed in [True, False]:
                cur.execute(
                    "INSERT INTO milestone_checklist (tenant_id,milestone_id,text,completed) VALUES (%s,%s,'Fixture check',%s)",
                    (tenant_a, upstream, completed),
                )
            _act_as_user(
                cur,
                actor,
                {
                    "app_metadata": {
                        _authorization_key(): {"tenant_id": str(tenant_a), "role": role}
                    }
                },
            )
            cur.execute(
                "UPDATE initiatives SET summary='Allowed owner edit' WHERE id=%s", (owned_init,)
            )
            assert cur.rowcount == (1 if role == "initiative_owner" else 0)
            with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                cur.execute("SELECT recalculate_milestone_pressure(%s)", (foreign_milestone,))
            cur.execute(
                "UPDATE initiatives SET summary='Forbidden upstream edit' WHERE id=%s",
                (upstream_init,),
            )
            assert cur.rowcount == 0
            if role == "viewer":
                with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                    cur.execute("SELECT recalculate_milestone_pressure(%s)", (upstream,))
            else:
                with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                    cur.execute(
                        "UPDATE initiatives SET owner_id=%s WHERE id=%s", (other_owner, owned_init)
                    )
                with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                    cur.execute(
                        "UPDATE milestones SET pressure_score=10 WHERE id=%s", (downstream,)
                    )
                cur.execute("SELECT recalculate_milestone_pressure(%s)", (upstream,))
                cur.execute(
                    "SELECT pressure_score::text, pressure_blast_radius::text, pressure_checklist::text FROM milestones WHERE id=%s",
                    (upstream,),
                )
                assert cur.fetchone() == ("1.8", "1.40", "0.25")
                cur.execute(
                    "DELETE FROM milestone_dependencies WHERE upstream_milestone_id=%s AND downstream_milestone_id=%s RETURNING id",
                    (upstream, downstream),
                )
                assert cur.fetchone() is not None
                cur.execute(
                    "SELECT pressure_score::text, pressure_blast_radius::text FROM milestones WHERE id=%s",
                    (upstream,),
                )
                assert cur.fetchone() == ("0.4", "0.00")
                with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                    cur.execute("SELECT recalculate_milestone_pressure(%s)", (upstream,))
        conn.rollback()


@pytest.mark.parametrize("table", ["users", "initiatives", "milestones", "user_workstreams"])
def test_authenticated_cannot_truncate_tenant_tables(table: str) -> None:
    with _connect_database() as conn:
        with conn.cursor() as cur:
            cur.execute("SET LOCAL ROLE authenticated")
            with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                cur.execute(sql.SQL("TRUNCATE {}").format(sql.Identifier(table)))
        conn.rollback()


def test_definer_identity_ignores_temporary_shadow_table() -> None:
    tenant_a, tenant_b, actor = (uuid4() for _ in range(3))
    with _connect_database() as conn:
        with conn.cursor() as cur:
            _seed_tenants_and_business_units(cur, tenant_a, tenant_b)
            _seed_user(cur, actor, tenant_a, role="viewer")
            cur.execute(
                sql.SQL("CREATE TEMP TABLE users (LIKE {}.users)").format(
                    sql.Identifier(_configured_schema())
                )
            )
            _act_as_user(
                cur,
                actor,
                {
                    "app_metadata": {
                        _authorization_key(): {"tenant_id": str(tenant_a), "role": "viewer"}
                    }
                },
            )
            cur.execute("SELECT current_tenant_id(), current_user_role()")
            assert cur.fetchone() == (tenant_a, "viewer")
            with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                cur.execute(
                    "SELECT calculate_milestone_pressure_internal(%s, %s)", (uuid4(), tenant_a)
                )
        conn.rollback()


def _connect_database() -> psycopg.Connection:
    conn = psycopg.connect(settings.database_url)
    db_schema = _configured_schema()
    with conn.cursor() as cur:
        cur.execute(
            sql.SQL("set search_path to {}, public, extensions").format(sql.Identifier(db_schema))
        )
    return conn


def _configured_schema() -> str:
    return os.environ.get("DB_SCHEMA", DEFAULT_DB_SCHEMA).strip() or DEFAULT_DB_SCHEMA


def _authorization_key() -> str:
    return f"transmuter_authorization_{_configured_schema()}"


def _seed_tenants_and_business_units(cur: psycopg.Cursor, tenant_a: UUID, tenant_b: UUID) -> None:
    cur.execute(
        """
        insert into organizations (id, name, slug)
        values (%s, %s, %s), (%s, %s, %s)
        """,
        (
            tenant_a,
            "RLS Tenant A",
            f"rls-tenant-a-{tenant_a}",
            tenant_b,
            "RLS Tenant B",
            f"rls-tenant-b-{tenant_b}",
        ),
    )
    cur.execute(
        """
        insert into business_units (tenant_id, name, code)
        values (%s, %s, %s), (%s, %s, %s)
        """,
        (
            tenant_a,
            "Tenant A Unit",
            "A",
            tenant_b,
            "Tenant B Unit",
            "B",
        ),
    )


def _seed_user(
    cur: psycopg.Cursor,
    user_id: UUID,
    tenant_id: UUID,
    *,
    role: str,
    user_status: str = "active",
) -> None:
    email = f"rls-{user_id}@example.invalid"
    cur.execute(
        """
        insert into auth.users (
          instance_id,
          id,
          aud,
          role,
          email,
          encrypted_password,
          email_confirmed_at,
          raw_app_meta_data,
          raw_user_meta_data,
          created_at,
          updated_at,
          confirmation_token,
          email_change,
          email_change_token_new,
          recovery_token
        )
        values (
          '00000000-0000-0000-0000-000000000000',
          %s,
          'authenticated',
          'authenticated',
          %s,
          '',
          now(),
          '{}'::jsonb,
          '{}'::jsonb,
          now(),
          now(),
          '',
          '',
          '',
          ''
        )
        """,
        (user_id, email),
    )
    cur.execute(
        """
        insert into users (id, tenant_id, email, role, status)
        values (%s, %s, %s, %s, %s)
        """,
        (user_id, tenant_id, email, role, user_status),
    )


def _act_as_user(
    cur: psycopg.Cursor, user_id: UUID, authorization_claims: dict[str, object]
) -> None:
    claims = {"sub": str(user_id), "role": "authenticated", **authorization_claims}
    cur.execute("set local role authenticated")
    cur.execute("select set_config(%s, %s, true)", ("request.jwt.claims", json.dumps(claims)))


def _assert_rls_identity_rejected(cur: psycopg.Cursor, tenant_id: UUID) -> None:
    cur.execute("select current_tenant_id(), current_user_role()")
    assert cur.fetchone() == (None, None)
    cur.execute("select name from business_units order by name")
    assert cur.fetchall() == []
    _assert_insert_blocked(cur, tenant_id)


def _assert_insert_blocked(cur: psycopg.Cursor, tenant_id: UUID) -> None:
    cur.execute("savepoint rejected_rls_insert")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        cur.execute(
            """
            insert into business_units (tenant_id, name, code)
            values (%s, %s, %s)
            """,
            (tenant_id, "Rejected RLS Unit", "REJECTED"),
        )
    cur.execute("rollback to savepoint rejected_rls_insert")


@pytest.mark.parametrize(
    "foreign_field",
    [
        "metric_definition_id",
        "scenario_id",
        "benefit_line_id",
        "created_by",
        "updated_by",
    ],
)
def test_financial_values_reject_cross_tenant_catalogue_and_audit_references(
    foreign_field: str,
) -> None:
    tenant_a, tenant_b, actor, other_actor = (uuid4() for _ in range(4))
    initiatives, definitions, scenarios, lines = ([uuid4(), uuid4()] for _ in range(4))
    with _connect_database() as conn:
        with conn.cursor() as cur:
            _seed_tenants_and_business_units(cur, tenant_a, tenant_b)
            _seed_user(cur, actor, tenant_a, role="finance_lead")
            _seed_user(cur, other_actor, tenant_b, role="finance_lead")
            for index, tenant in enumerate((tenant_a, tenant_b)):
                cur.execute(
                    "INSERT INTO initiatives(id,tenant_id,initiative_code,name,stage) VALUES (%s,%s,'FIN-REFERENCE','Reference fixture','identified')",
                    (initiatives[index], tenant),
                )
                cur.execute(
                    "INSERT INTO financial_metric_definitions(id,tenant_id,key,label,value_type) VALUES (%s,%s,'reference_value','Reference value','currency')",
                    (definitions[index], tenant),
                )
                cur.execute(
                    "INSERT INTO financial_scenarios(id,tenant_id,key,label,kind) VALUES (%s,%s,'plan_base','Base','plan')",
                    (scenarios[index], tenant),
                )
                cur.execute(
                    "INSERT INTO financial_benefit_lines(id,tenant_id,initiative_id,metric_definition_id,name) VALUES (%s,%s,%s,%s,'Reference line')",
                    (lines[index], tenant, initiatives[index], definitions[index]),
                )
            _act_as_user(
                cur,
                actor,
                {
                    "app_metadata": {
                        _authorization_key(): {"tenant_id": str(tenant_a), "role": "finance_lead"}
                    }
                },
            )
            payload = dict(
                tenant_id=tenant_a,
                initiative_id=initiatives[0],
                metric_definition_id=definitions[0],
                scenario_id=scenarios[0],
                benefit_line_id=lines[0],
                created_by=actor,
                updated_by=actor,
            )
            columns = list(payload)
            statement = sql.SQL(
                "INSERT INTO financial_metric_values ({},year,month,value) VALUES ({},2028,1,123.4567) RETURNING id"
            ).format(
                sql.SQL(",").join(map(sql.Identifier, columns)),
                sql.SQL(",").join(sql.Placeholder() for _ in columns),
            )
            cur.execute(statement, list(payload.values()))
            row_id = cur.fetchone()[0]
            foreign = {
                "metric_definition_id": definitions[1],
                "scenario_id": scenarios[1],
                "benefit_line_id": lines[1],
                "created_by": other_actor,
                "updated_by": other_actor,
            }[foreign_field]
            with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                cur.execute(
                    sql.SQL("UPDATE financial_metric_values SET {}=%s WHERE id=%s").format(
                        sql.Identifier(foreign_field)
                    ),
                    (foreign, row_id),
                )
            payload[foreign_field] = foreign
            with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                cur.execute(statement, list(payload.values()))
            cur.execute("SELECT value::text FROM financial_metric_values WHERE id=%s", (row_id,))
            assert cur.fetchone() == ("123.4567",)
        conn.rollback()


@pytest.mark.parametrize(
    "table",
    [
        "stage_gates",
        "gate_criteria",
        "gate_submissions",
        "meeting_artifacts",
        "meeting_external_events",
    ],
)
@pytest.mark.parametrize("role", ["viewer", "transformation_office"])
def test_governance_and_meeting_support_writes_require_authority(table: str, role: str) -> None:
    tenant, other_tenant, actor, initiative, meeting, session = (uuid4() for _ in range(6))
    with _connect_database() as conn:
        with conn.cursor() as cur:
            _seed_tenants_and_business_units(cur, tenant, other_tenant)
            _seed_user(cur, actor, tenant, role=role)
            cur.execute(
                "INSERT INTO initiatives(id,tenant_id,initiative_code,name,stage) VALUES (%s,%s,'SUPPORT-TEST','Support fixture','identified')",
                (initiative, tenant),
            )
            cur.execute(
                "INSERT INTO meetings(id,tenant_id,name) VALUES (%s,%s,'Support fixture')",
                (meeting, tenant),
            )
            cur.execute(
                "INSERT INTO meeting_sessions(id,tenant_id,meeting_id,session_date) VALUES (%s,%s,%s,'2028-01-01')",
                (session, tenant, meeting),
            )
            cur.execute(
                "INSERT INTO stage_gate_definitions(tenant_id,gate_number,key,label,from_stage,to_stage,approver_roles) VALUES (%s,1,'reference_gate','Reference gate','identified','scoping',ARRAY['transformation_office'])",
                (tenant,),
            )
            statements = {
                "stage_gates": (
                    "INSERT INTO stage_gates(tenant_id,initiative_id,gate_number,label,from_stage,to_stage) VALUES (%s,%s,1,'Fixture','identified','scoping')",
                    (tenant, initiative),
                ),
                "gate_criteria": (
                    "INSERT INTO gate_criteria(tenant_id,gate_number,criterion_id,label) VALUES (%s,1,'fixture','Fixture')",
                    (tenant,),
                ),
                "gate_submissions": (
                    "INSERT INTO gate_submissions(tenant_id,initiative_id,gate_number,submitted_by_id) VALUES (%s,%s,1,%s)",
                    (tenant, initiative, actor),
                ),
                "meeting_artifacts": (
                    "INSERT INTO meeting_artifacts(tenant_id,meeting_id,session_id,artifact_type,title) VALUES (%s,%s,%s,'decision','Fixture')",
                    (tenant, meeting, session),
                ),
                "meeting_external_events": (
                    "INSERT INTO meeting_external_events(tenant_id,meeting_id,provider) VALUES (%s,%s,'microsoft')",
                    (tenant, meeting),
                ),
            }
            _act_as_user(
                cur,
                actor,
                {"app_metadata": {_authorization_key(): {"tenant_id": str(tenant), "role": role}}},
            )
            statement, params = statements[table]
            if role == "viewer":
                with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                    cur.execute(statement, params)
            else:
                cur.execute(statement, params)
                assert cur.rowcount == 1
        conn.rollback()


@pytest.mark.parametrize(
    "table",
    [
        "audit_log",
        "agent_audit_log",
        "agent_corrections",
        "agent_metrics",
        "initiative_intake_workflow_runs",
        "meeting_notes_workflow_runs",
        "portfolio_rag_documents",
        "shared_cost_allocation_audit_events",
    ],
)
def test_ordinary_roles_cannot_author_system_audit_or_internal_agent_state(table: str) -> None:
    with _connect_database() as conn:
        with conn.cursor() as cur:
            for role in ("anon", "authenticated"):
                for command in ("INSERT", "UPDATE", "DELETE"):
                    cur.execute(
                        "SELECT has_table_privilege(%s,%s,%s)",
                        (role, f"{_configured_schema()}.{table}", command),
                    )
                    assert cur.fetchone() == (False,)
        conn.rollback()


def test_ordinary_authenticated_user_cannot_forge_audit_record() -> None:
    tenant, other_tenant, actor = (uuid4() for _ in range(3))
    with _connect_database() as conn:
        with conn.cursor() as cur:
            _seed_tenants_and_business_units(cur, tenant, other_tenant)
            _seed_user(cur, actor, tenant, role="transformation_office")
            _act_as_user(
                cur,
                actor,
                {
                    "app_metadata": {
                        _authorization_key(): {
                            "tenant_id": str(tenant),
                            "role": "transformation_office",
                        }
                    }
                },
            )
            with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                cur.execute(
                    "INSERT INTO audit_log(tenant_id,user_id,action,entity_type,entity_id) VALUES (%s,%s,'update','initiative',%s)",
                    (tenant, actor, uuid4()),
                )
        conn.rollback()


@pytest.mark.parametrize("role", ["viewer", "pmo_lead"])
def test_nudge_log_requires_program_cadence_authority(role: str) -> None:
    tenant, other_tenant, actor, initiative = (uuid4() for _ in range(4))
    with _connect_database() as conn:
        with conn.cursor() as cur:
            _seed_tenants_and_business_units(cur, tenant, other_tenant)
            _seed_user(cur, actor, tenant, role=role)
            cur.execute(
                "INSERT INTO initiatives(id,tenant_id,initiative_code,name,stage) VALUES (%s,%s,'NUDGE-FIXTURE','Nudge fixture','identified')",
                (initiative, tenant),
            )
            _act_as_user(
                cur,
                actor,
                {"app_metadata": {_authorization_key(): {"tenant_id": str(tenant), "role": role}}},
            )
            statement = "INSERT INTO nudge_log(tenant_id,initiative_id,sent_by_id,channel) VALUES (%s,%s,%s,'email')"
            if role == "viewer":
                with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                    cur.execute(statement, (tenant, initiative, actor))
            else:
                cur.execute(statement, (tenant, initiative, actor))
                assert cur.rowcount == 1
        conn.rollback()


@pytest.mark.parametrize("role", ["viewer", "transformation_office"])
def test_audit_log_reads_require_the_api_audit_capability(role: str) -> None:
    tenant, other_tenant, actor = (uuid4() for _ in range(3))
    with _connect_database() as conn:
        with conn.cursor() as cur:
            _seed_tenants_and_business_units(cur, tenant, other_tenant)
            _seed_user(cur, actor, tenant, role=role)
            cur.execute(
                "INSERT INTO audit_log(tenant_id,user_id,action,entity_type,entity_id) VALUES (%s,%s,'update','initiative',%s)",
                (tenant, actor, uuid4()),
            )
            _act_as_user(
                cur,
                actor,
                {"app_metadata": {_authorization_key(): {"tenant_id": str(tenant), "role": role}}},
            )
            cur.execute("SELECT action FROM audit_log WHERE tenant_id=%s", (tenant,))
            assert cur.fetchall() == ([] if role == "viewer" else [("update",)])
        conn.rollback()
