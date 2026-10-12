#!/usr/bin/env python3
"""Compare tables/columns referenced by API code against the migrated local database.

Usage: python3 scripts/local/verify_schema.py [--scripts]   (exit 1 if drift found)
Static check: finds `.table("x")`, `.from_("x")` and `.select("a, b(c)")` / `.eq("col", ..)` style
literals in the same fluent chain. Dynamic/computed names are skipped, so a clean result is
necessary, not sufficient; pytest and the E2E suite cover the rest.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = "supabase_db_transmuter"
COL_METHODS = ("eq", "neq", "in_", "gte", "lte", "gt", "lt", "is_", "ilike", "like", "order", "contains")


def psql(sql: str) -> list[list[str]]:
    out = subprocess.run(
        ["docker", "exec", DB, "psql", "-U", "postgres", "-tA", "-F", "\t", "-c", sql],
        capture_output=True, text=True, check=True,
    ).stdout
    return [line.split("\t") for line in out.splitlines() if line]


def load_schema() -> dict[str, set[str]]:
    schema: dict[str, set[str]] = {}
    for t, c in psql("select table_name, column_name from information_schema.columns where table_schema='public'"):
        schema.setdefault(t, set()).add(c)
    return schema


def split_top(s: str) -> list[str]:
    parts, depth, cur = [], 0, ""
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur); cur = ""
        else:
            cur += ch
    return parts + [cur]


def select_columns(sel: str) -> list[str]:
    cols = []
    for part in split_top(sel):
        part = part.strip()
        if not part or part == "*" or "(" in part or "!" in part or part.startswith("count"):
            continue  # embedded resources / aggregates: skip
        part = part.split(":")[-1] if ":" in part and "::" not in part else part
        part = part.split("::")[0].strip()
        if re.fullmatch(r"[a-z_][a-z0-9_]*", part):
            cols.append(part)
    return cols


def main() -> int:
    schema = load_schema()
    dirs = [ROOT / "apps/api/app"] + ([ROOT / "apps/api/scripts"] if "--scripts" in sys.argv else [])
    problems: list[str] = []
    for d in dirs:
        for path in sorted(d.rglob("*.py")):
            src = path.read_text(encoding="utf-8")
            for m in re.finditer(r"""\.(?:table|from_)\(\s*["']([a-z_][a-z0-9_]*)["']\s*\)""", src):
                table, line = m.group(1), src.count("\n", 0, m.start()) + 1
                rel = path.relative_to(ROOT)
                if table not in schema:
                    problems.append(f"{rel}:{line}: table '{table}' does not exist")
                    continue
                # fluent chain = until the first `.execute(` (bounded)
                ends = [e for e in (src.find(".execute(", m.end()), re.search(r"\.(?:table|from_)\(", src[m.end():]) and m.end() + re.search(r"\.(?:table|from_)\(", src[m.end():]).start()) if e and e > 0]
                chain = src[m.end(): min(ends + [m.end() + 1500])]
                for sm in re.finditer(r"\.select\(\s*(?:\"([^\"]*)\"|'([^']*)')", chain):
                    for col in select_columns(sm.group(1) or sm.group(2)):
                        if col not in schema[table]:
                            problems.append(f"{rel}:{line}: {table}.{col} (select) does not exist")
                for cm in re.finditer(r"\.(%s)\(\s*[\"']([a-z_][a-z0-9_]*)[\"']" % "|".join(COL_METHODS), chain):
                    if cm.group(2) not in schema[table]:
                        problems.append(f"{rel}:{line}: {table}.{cm.group(2)} ({cm.group(1)}) does not exist")
    problems = sorted(set(problems))
    print(f"Checked {len(schema)} tables in public; {len(problems)} drift finding(s)")
    for p in problems:
        print("  ✘", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
