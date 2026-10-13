#!/usr/bin/env python3
"""Dev-only pinned offline schema backup/apply through Hostinger (#505).

Default prints a plan. --backup saves a verified private custom-format dev dump
on the VPS. --apply stops only dev API/web/worker, backs up, applies all reviewed
SQL in one transaction, and leaves the app stopped for immutable deployment.
Hermes, named volumes, shared Auth and production are not modified. A VPS dump
does not substitute for an off-VPS backup or a tested production restore.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import importlib.util
import re
import subprocess
import uuid
from pathlib import Path

import yaml

spec = importlib.util.spec_from_file_location(
    "dev_deploy", Path(__file__).with_name("deploy-candidate-via-api.py")
)
assert spec and spec.loader
deploy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deploy)


def transaction_body(text: str, name: str) -> str:
    """Remove only an exact outer BEGIN/COMMIT; reject other control statements."""

    def blank(match: re.Match[str]) -> str:
        return re.sub(r"[^\n]", " ", match.group())

    masked = re.sub(r"(?s)(\$[A-Za-z_0-9]*\$).*?\1", blank, text)
    masked = re.sub(r"(?s)'(?:''|[^'])*'", blank, masked)
    masked = re.sub(r"(?s)/\*.*?\*/|--[^\n]*", blank, masked)
    controls = list(re.finditer(r"(?im)\b(BEGIN|COMMIT|ROLLBACK)\s*;", masked))
    if not controls:
        return text
    if (
        len(controls) != 2
        or controls[0].group(1).upper() != "BEGIN"
        or controls[1].group(1).upper() != "COMMIT"
        or masked[: controls[0].start()].strip()
        or masked[controls[1].end() :].strip()
    ):
        raise ValueError(f"Only an exact outer BEGIN/COMMIT pair is permitted: {name}")
    return (
        text[: controls[0].start()]
        + text[controls[0].end() : controls[1].start()]
        + text[controls[1].end() :]
    )


def pinned_sql(commit: str, files: list[str]) -> bytes:
    sql_parts = []
    seen = set()
    for name in files:
        path = (deploy.ROOT / name).resolve()
        relative = path.relative_to(deploy.ROOT).as_posix()
        if relative in seen:
            raise ValueError(f"Duplicate migration argument: {relative}")
        seen.add(relative)
        if not relative.startswith("supabase/migrations/") or not relative.endswith(
            ".sql"
        ):
            raise ValueError("Only canonical committed migration SQL is permitted")
        sql = subprocess.check_output(
            ["git", "show", f"{commit}:{relative}"], cwd=deploy.ROOT
        )
        if path.read_bytes() != sql:
            raise ValueError(f"Working SQL differs from reviewed commit: {relative}")
        text = sql.decode()
        # Explicit production qualifiers and transaction-breaking statements are
        # forbidden. This preflight supplements review; it is not a SQL sandbox.
        if re.search(r"(?i)\btransmuter\s*\.", text):
            raise ValueError(f"Production schema reference in {relative}")
        if re.search(r"(?im)^\s*\\", text):
            raise ValueError(f"psql meta-command is forbidden: {relative}")
        sql_parts.append(transaction_body(text, relative).encode())
    return b"\n".join(sql_parts)


def job_content(commit: str, sql: bytes, apply: bool) -> tuple[str, str, str]:
    digest = hashlib.sha256(sql).hexdigest()
    encoded_sql = base64.b64encode(gzip.compress(sql)).decode()
    prefix = encoded_sql[:6000]
    suffix = encoded_sql[6000:]
    marker = f"TRANSMUTER_DEV_SCHEMA_OK:{digest}"
    script = """set -eu
umask 077
"""
    if apply:
        # Both API fields have an 8192-byte limit. Split only the nonsecret
        # compressed SQL; validate reconstructed bytes before stopping services.
        script += f"""printf '%s%s' "$TRANSMUTER_SCHEMA_SQL_PREFIX" '{suffix}' | base64 -d | gzip -d > /tmp/change.sql
test "$(sha256sum /tmp/change.sql | cut -d ' ' -f1)" = {digest}
"""
    script += """\
mkdir -p /backups
chmod 700 /backups
hermes_before=$(docker ps -aq --filter label=com.docker.compose.project=transmuter-dev-hostinger --filter label=com.docker.compose.service=hermes)
"""
    if apply:
        script += """for service in api web worker; do
  ids=$(docker ps -q --filter label=com.docker.compose.project=transmuter-dev-hostinger --filter label=com.docker.compose.service=$service)
  if [ -n "$ids" ]; then docker stop --time 30 $ids >/dev/null; fi
done
for service in api web worker; do
  test -z "$(docker ps -q --filter label=com.docker.compose.project=transmuter-dev-hostinger --filter label=com.docker.compose.service=$service)"
done
"""
    script += f"""test "$(docker inspect --format '{{{{.State.Running}}}}' supabase-db)" = true
backup=/backups/transmuter-dev-{commit[:12]}-{digest[:12]}-{uuid.uuid4().hex[:8]}.dump
test ! -e "$backup"
docker exec supabase-db sh -ec 'export PGPASSWORD="$POSTGRES_PASSWORD"; pg_dump -U postgres -d postgres --schema=transmuter_dev --format=custom' > "$backup.partial"
test -s "$backup.partial"
chmod 600 "$backup.partial"
docker exec -i supabase-db pg_restore --list < "$backup.partial" > /tmp/backup-list
grep -q 'transmuter_dev' /tmp/backup-list
mv "$backup.partial" "$backup"
echo "BACKUP|$(basename "$backup")|$(sha256sum "$backup" | cut -d ' ' -f1)"
"""
    if apply:
        script += """\
docker exec -i supabase-db sh -ec 'export PGPASSWORD="$POSTGRES_PASSWORD"; export PGOPTIONS="-c search_path=transmuter_dev,public,extensions -c lock_timeout=15s -c statement_timeout=120s"; psql -X -U postgres -d postgres --set=ON_ERROR_STOP=1 --single-transaction --file=-' < /tmp/change.sql
for service in api web worker; do
  test -z "$(docker ps -q --filter label=com.docker.compose.project=transmuter-dev-hostinger --filter label=com.docker.compose.service=$service)"
done
"""
    script += f"""hermes_after=$(docker ps -aq --filter label=com.docker.compose.project=transmuter-dev-hostinger --filter label=com.docker.compose.service=hermes)
test "$hermes_before" = "$hermes_after"
echo {marker}
"""
    service = {
        "image": "docker:27-cli",
        "restart": "no",
        "volumes": [
            "/var/run/docker.sock:/var/run/docker.sock",
            "/docker/transmuter-dev/baseline-backups:/backups",
        ],
        "command": ["sh", "-ec", script.replace("$", "$$")],
    }
    environment = ""
    if apply:
        service["environment"] = {
            "TRANSMUTER_SCHEMA_SQL_PREFIX": "${TRANSMUTER_SCHEMA_SQL_PREFIX:?}"
        }
        environment = f"TRANSMUTER_SCHEMA_SQL_PREFIX={prefix}\n"
    content = yaml.safe_dump({"services": {"schema": service}}, sort_keys=False)
    if any(len(value.encode()) > 8192 for value in (content, environment)):
        raise ValueError(
            "Schema job exceeds Hostinger's 8192-byte content/environment limits; no job submitted"
        )
    return content, environment, marker


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("commit")
    parser.add_argument("sql", nargs="+")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--backup", action="store_true")
    mode.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    commit = deploy.checked_commit(args.commit)
    saved = deploy.saved_project()
    # Fail before stopping services if the subsequent immutable deployment
    # cannot be represented within Hostinger's payload bounds.
    deploy.candidate_payload(saved, commit)
    sql = pinned_sql(commit, args.sql)
    digest = hashlib.sha256(sql).hexdigest()
    for name in args.sql:
        source = (deploy.ROOT / name).read_bytes()
        print(
            f"Pinned migration: {name}; source sha256 {hashlib.sha256(source).hexdigest()}"
        )
    if not (args.backup or args.apply):
        print(
            f"Plan for dev only: pin {commit}, SQL sha256 {digest}; snapshot saved project privately; stop API/web/worker; dump transmuter_dev to private VPS file; verify pg_restore catalogue and sha256; apply one transaction; retain stopped app until immutable candidate deployment. No mutation performed."
        )
        return
    if args.apply:
        images = deploy.inspect_runtime(commit)
        if any(
            images.get("CANDIDATE:" + kind, [None, None])[1] != commit
            for kind in ("api", "web")
        ):
            raise RuntimeError(
                "Build the exact candidate images before taking dev offline"
            )
    print(
        f"Private project rollback snapshot: {deploy.private_snapshot(saved, commit)}"
    )
    content, environment, marker = job_content(commit, sql, args.apply)
    lines = deploy.temporary_job(content, environment, "schema", marker, timeout=900)
    for line in lines:
        if line.startswith("BACKUP|"):
            print(line)
    print(f"Verified dev schema {'application' if args.apply else 'backup'}: {digest}")
    if args.apply:
        print(
            "Dev API/web/worker remain stopped. Deploy the reviewed immutable candidate; do not restart old code after schema changes."
        )


if __name__ == "__main__":
    main()
