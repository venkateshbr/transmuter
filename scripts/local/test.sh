#!/usr/bin/env bash
# "Test locally": start the local stack (clean DB + seed) and run every check against it.
# Usage: scripts/local/test.sh [--keep-data]   (--keep-data skips the DB reset)
source "$(dirname "$0")/lib.sh"
require_tools
if [ "${1:-}" = "--keep-data" ]; then "$(dirname "$0")/up.sh"; else "$(dirname "$0")/up.sh" --reset; fi
load_env
# Pin every E2E to the local stack. Several specs default to the remote dev site; never let
# local credentials or test writes reach it.
export TRANSMUTER_UI_BASE_URL=http://localhost:4300 TRANSMUTER_API_BASE_URL=http://localhost:8000
export TRANSMUTER_RBAC_EMAIL=rbac-transformation-office@ishirock.dev TRANSMUTER_RBAC_EMAIL_DOMAIN=ishirock.dev TRANSMUTER_RBAC_SAMPLE_PASSWORD="$TRANSMUTER_SEED_PASSWORD"
export TRANSMUTER_E2E_EMAIL=rbac-transformation-office@ishirock.dev TRANSMUTER_E2E_PASSWORD="$TRANSMUTER_SEED_PASSWORD" TRANSMUTER_E2E_SUPABASE_SCHEMA=public
WEB="$REPO_ROOT/apps/web"; API="$REPO_ROOT/apps/api"
[ -d "$WEB/node_modules" ] || (cd "$WEB" && npm ci --legacy-peer-deps)

FAILED=()
run() { local name=$1; shift; log "▶ $name"; if "$@"; then log "✔ $name"; else FAILED+=("$name"); log "✘ $name"; fi; }

run "schema: code vs migrations" python3 -I "$REPO_ROOT/scripts/local/verify_schema.py"
run "api: compile"      bash -c "cd '$API' && uv run python -m compileall -q app"
run "api: ruff"         bash -c "cd '$API' && uv run --extra dev ruff check app/"
run "api: pytest"       bash -c "cd '$API' && uv run --extra dev pytest tests/ -q"
# This fixture is the deterministic seed_dev portfolio. The separate imported-workbook
# acceptance suite requires a different fixture and is not silently counted as passed.
run "api: real HTTP acceptance" bash -c "cd '$API' && RUN_REAL_ACCEPTANCE=1 uv run --extra dev pytest tests/acceptance/test_real_api_sample_data.py tests/acceptance/test_real_api_financial_metric_deletion.py -q"
run "web: tsc"          bash -c "cd '$WEB' && ./node_modules/.bin/tsc -p tsconfig.app.json --noEmit"
run "web: build"        bash -c "cd '$WEB' && npm run build"
run "e2e: real UI"      bash -c "cd '$WEB' && npm run e2e:real"
run "e2e: permissions"  bash -c "cd '$WEB' && npm run e2e:permissions"
run "e2e: visible user browser" bash -c "cd '$WEB' && ./node_modules/.bin/playwright test --config playwright.local-user.config.mjs"

echo
if [ ${#FAILED[@]} -eq 0 ]; then log "ALL CHECKS PASSED"; else
  die "FAILED: ${FAILED[*]}"
fi
