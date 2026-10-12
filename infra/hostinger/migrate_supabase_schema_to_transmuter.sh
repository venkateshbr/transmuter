#!/usr/bin/env bash
set -euo pipefail

SOURCE_SCHEMA="${SOURCE_SCHEMA:-public}"
TARGET_SCHEMA="${TARGET_SCHEMA:-transmuter}"
RESET_TARGET_SCHEMA="${RESET_TARGET_SCHEMA:-false}"
POSTGRES_DOCKER_IMAGE="${POSTGRES_DOCKER_IMAGE:-postgres:15-alpine}"
POSTGRES_DOCKER_NETWORK="${POSTGRES_DOCKER_NETWORK:-host}"

usage() {
  cat <<'USAGE'
Migrate a Supabase PostgreSQL schema into a separate local schema.

Required environment variables:
  SOURCE_DATABASE_URL  PostgreSQL URL for the existing Supabase Cloud database.
  TARGET_DATABASE_URL  PostgreSQL URL for the local Supabase Docker database.

Optional:
  SOURCE_SCHEMA=public
  TARGET_SCHEMA=transmuter
  RESET_TARGET_SCHEMA=false
  POSTGRES_DOCKER_IMAGE=postgres:15-alpine
  POSTGRES_DOCKER_NETWORK=host

This is schema-only. It does not migrate table data, Supabase Auth users, storage
objects, secrets, edge functions, or realtime configuration.
USAGE
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

require_env() {
  local name="$1"
  if [[ -z "${!name:-}" ]]; then
    echo "Missing required environment variable: ${name}" >&2
    exit 1
  fi
}

validate_identifier() {
  local name="$1"
  local value="$2"
  if [[ ! "${value}" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
    echo "${name} must be a simple PostgreSQL identifier; got '${value}'." >&2
    exit 1
  fi
}

require_env SOURCE_DATABASE_URL
require_env TARGET_DATABASE_URL
validate_identifier SOURCE_SCHEMA "${SOURCE_SCHEMA}"
validate_identifier TARGET_SCHEMA "${TARGET_SCHEMA}"

if [[ "${RESET_TARGET_SCHEMA}" != "true" && "${RESET_TARGET_SCHEMA}" != "false" ]]; then
  echo "RESET_TARGET_SCHEMA must be either true or false." >&2
  exit 1
fi

if [[ "${SOURCE_DATABASE_URL}" == "${TARGET_DATABASE_URL}" ]]; then
  echo "SOURCE_DATABASE_URL and TARGET_DATABASE_URL must not be the same." >&2
  exit 1
fi

USE_DOCKER_TOOLS=0
if ! command -v pg_dump >/dev/null 2>&1 || ! command -v psql >/dev/null 2>&1; then
  if ! command -v docker >/dev/null 2>&1; then
    echo "Install pg_dump/psql or Docker before running this script." >&2
    exit 1
  fi
  USE_DOCKER_TOOLS=1
fi

run_psql_target() {
  if [[ "${USE_DOCKER_TOOLS}" == "1" ]]; then
    docker run --rm --network "${POSTGRES_DOCKER_NETWORK}" \
      -e TARGET_DATABASE_URL="${TARGET_DATABASE_URL}" \
      "${POSTGRES_DOCKER_IMAGE}" \
      sh -c 'psql "$TARGET_DATABASE_URL" "$@"' sh "$@"
  else
    psql "${TARGET_DATABASE_URL}" "$@"
  fi
}

run_psql_source() {
  if [[ "${USE_DOCKER_TOOLS}" == "1" ]]; then
    docker run --rm --network "${POSTGRES_DOCKER_NETWORK}" \
      -e SOURCE_DATABASE_URL="${SOURCE_DATABASE_URL}" \
      "${POSTGRES_DOCKER_IMAGE}" \
      sh -c 'psql "$SOURCE_DATABASE_URL" "$@"' sh "$@"
  else
    psql "${SOURCE_DATABASE_URL}" "$@"
  fi
}

run_pg_dump_source() {
  if [[ "${USE_DOCKER_TOOLS}" == "1" ]]; then
    docker run --rm --network "${POSTGRES_DOCKER_NETWORK}" \
      -e SOURCE_DATABASE_URL="${SOURCE_DATABASE_URL}" \
      "${POSTGRES_DOCKER_IMAGE}" \
      sh -c 'pg_dump "$SOURCE_DATABASE_URL" "$@"' sh "$@"
  else
    pg_dump "${SOURCE_DATABASE_URL}" "$@"
  fi
}

run_psql_file_target() {
  local file_path="$1"
  local file_dir
  local file_name
  file_dir="$(cd "$(dirname "${file_path}")" && pwd)"
  file_name="$(basename "${file_path}")"

  if [[ "${USE_DOCKER_TOOLS}" == "1" ]]; then
    docker run --rm --network "${POSTGRES_DOCKER_NETWORK}" \
      -e TARGET_DATABASE_URL="${TARGET_DATABASE_URL}" \
      -v "${file_dir}:/work:ro" \
      "${POSTGRES_DOCKER_IMAGE}" \
      sh -c 'psql "$TARGET_DATABASE_URL" -v ON_ERROR_STOP=1 -f "/work/$1"' sh "${file_name}"
  else
    psql "${TARGET_DATABASE_URL}" -v ON_ERROR_STOP=1 -f "${file_path}"
  fi
}

TMP_DIR="$(mktemp -d)"
cleanup() {
  rm -rf "${TMP_DIR}"
}
trap cleanup EXIT

# Verify target can restore source default ACL owners before any target changes.
SOURCE_DEFAULT_OWNERS="${TMP_DIR}/source_default_owners.json"
ACL_PREFLIGHT_SQL="${TMP_DIR}/acl_preflight.sql"
run_psql_source -v ON_ERROR_STOP=1 -Atc "
SELECT coalesce(json_agg(DISTINCT r.rolname), '[]'::json)
FROM pg_default_acl d JOIN pg_namespace n ON n.oid=d.defaclnamespace
JOIN pg_roles r ON r.oid=d.defaclrole WHERE n.nspname='${SOURCE_SCHEMA}';" > "${SOURCE_DEFAULT_OWNERS}"
python3 - "${SOURCE_DEFAULT_OWNERS}" "${ACL_PREFLIGHT_SQL}" <<'PY_PREFLIGHT'
import json
import sys
from pathlib import Path
owners = json.loads(Path(sys.argv[1]).read_text())
quote = lambda value: "'" + value.replace("'", "''") + "'"
checks = " AND ".join(
    "EXISTS (SELECT 1 FROM pg_roles WHERE rolname=" + quote(owner) + ") AND "
    "(pg_has_role(current_user," + quote(owner) + ",'MEMBER') OR "
    "(SELECT rolsuper FROM pg_roles WHERE rolname=current_user))"
    for owner in owners
) or "TRUE"
Path(sys.argv[2]).write_text("DO $preflight$ BEGIN IF NOT (" + checks +
    ") THEN RAISE EXCEPTION 'Target connection cannot preserve source default ACLs'; END IF; END $preflight$;")
PY_PREFLIGHT
run_psql_file_target "${ACL_PREFLIGHT_SQL}"

RAW_DUMP="${TMP_DIR}/source_schema.sql"
REWRITTEN_DUMP="${TMP_DIR}/target_schema.sql"
PREPARE_SQL="${TMP_DIR}/prepare_target_schema.sql"
GRANTS_SQL="${TMP_DIR}/target_schema_grants.sql"

cat > "${PREPARE_SQL}" <<SQL
DO \$\$
BEGIN
  IF '${RESET_TARGET_SCHEMA}' = 'true' THEN
    EXECUTE 'DROP SCHEMA IF EXISTS "${TARGET_SCHEMA}" CASCADE';
  END IF;
END
\$\$;

CREATE SCHEMA IF NOT EXISTS "${TARGET_SCHEMA}";
SQL

cat > "${GRANTS_SQL}" <<SQL
-- Source ACLs are preserved; ordinary roles never receive RLS-bypassing privileges.
REVOKE TRUNCATE, REFERENCES, TRIGGER ON ALL TABLES IN SCHEMA "${TARGET_SCHEMA}" FROM PUBLIC, anon, authenticated;
DO \$private_rpc\$
DECLARE fn RECORD;
BEGIN
 FOR fn IN SELECT p.oid::regprocedure AS signature FROM pg_proc p
 JOIN pg_namespace n ON n.oid=p.pronamespace
 WHERE n.nspname='${TARGET_SCHEMA}'
 AND p.proname IN ('calculate_milestone_pressure_internal','refresh_deleted_dependency_pressure') LOOP
   EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC, anon, authenticated, service_role', fn.signature);
 END LOOP;
END \$private_rpc\$;
SQL

echo "Dumping schema '${SOURCE_SCHEMA}' from Supabase Cloud."
run_pg_dump_source \
  --schema-only \
  --schema="${SOURCE_SCHEMA}" \
  --no-owner \
  --no-comments \
  --quote-all-identifiers \
  > "${RAW_DUMP}"

echo "Rewriting schema-qualified SQL from '${SOURCE_SCHEMA}' to '${TARGET_SCHEMA}'."
python3 - "${RAW_DUMP}" "${REWRITTEN_DUMP}" "${SOURCE_SCHEMA}" "${TARGET_SCHEMA}" <<'PY_REBIND'
import re
import sys
from pathlib import Path

raw, rewritten, source, target = sys.argv[1:]
text = Path(raw).read_text()
text = re.sub(r'^CREATE SCHEMA "' + re.escape(source) + r'";\n', '', text, flags=re.MULTILINE)
text = re.sub(r'^DROP SCHEMA "' + re.escape(source) + r'";\n', '', text, flags=re.MULTILINE)
text = text.replace(f'"{source}".', f'"{target}".')
text = text.replace(f'SCHEMA "{source}"', f'SCHEMA "{target}"')
text = text.replace(f'transmuter_authorization_{source}', f'transmuter_authorization_{target}')
# pg_dump quotes search_path with --quote-all-identifiers, including paths
# whose first entry is pg_catalog. Rewrite each schema token in those lines.
pattern = r'(?im)^.*SET\s+"?search_path"?\s+(?:TO|=)\s+[^\n]*'
def rebind_path(match):
    line = match.group(0)
    return re.sub(r"(?<![\w])(['\"]?)" + re.escape(source) + r"\1(?![\w])",
                  lambda token: token.group(1) + target + token.group(1), line)
text = re.sub(pattern, rebind_path, text)
if re.search(pattern, text) and any(
    re.search(r"['\"]" + re.escape(source) + r"['\"]", line)
    for line in text.splitlines() if re.search(r'SET\s+"?search_path"?', line, re.I)
):
    raise SystemExit('Unrebound source search_path; import refused')
Path(rewritten).write_text(text)
PY_REBIND

echo "Preparing target schema '${TARGET_SCHEMA}'."
run_psql_file_target "${PREPARE_SQL}"

echo "Importing schema into '${TARGET_SCHEMA}'."
run_psql_file_target "${REWRITTEN_DUMP}"

echo "Preserving source Supabase API grants for '${TARGET_SCHEMA}'."
run_psql_file_target "${GRANTS_SQL}"

echo "Verifying imported objects."
run_psql_target -v ON_ERROR_STOP=1 -Atc \
  "select count(*) from information_schema.tables where table_schema = '${TARGET_SCHEMA}';"

echo "Schema migration completed. Ensure the self-hosted Supabase REST configuration exposes '${TARGET_SCHEMA}' first."
