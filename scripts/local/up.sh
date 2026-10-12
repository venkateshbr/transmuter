#!/usr/bin/env bash
# Start the full local stack: Supabase + API + web. Usage: scripts/local/up.sh [--reset] [--no-seed]
source "$(dirname "$0")/lib.sh"
RESET=0; SEED=1
for a in "$@"; do case $a in --reset) RESET=1;; --no-seed) SEED=0;; *) die "unknown arg $a";; esac; done

require_tools
start_supabase
if [ "$RESET" = 1 ]; then
  log "Resetting database from supabase/migrations (destroys local data)"
  (sb db reset --local --no-seed 2>&1 | tail -3) || die "db reset failed"
  apply_migrations
fi
if [ "$RESET" = 0 ] && ! docker exec "$SUPABASE_DB_CONTAINER" psql -U postgres -tAc "select to_regclass('public.initiatives')" | grep -q initiatives; then
  log "Database has no app schema yet"; apply_migrations
fi
write_env
ensure_credentials
log "Building and starting API + web"
compose up -d --build --wait
wait_healthy http://localhost:8000/health
wait_healthy http://localhost:4300/health
[ "$SEED" = 1 ] && seed
log "Ready:  UI http://localhost:4300   API http://localhost:8000   Supabase http://127.0.0.1:54321 (Studio :54323)"
