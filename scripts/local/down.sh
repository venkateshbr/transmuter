#!/usr/bin/env bash
# Stop API + web. Add --all to stop Supabase too (data kept). Add --purge to also delete DB volumes.
source "$(dirname "$0")/lib.sh"
compose down 2>/dev/null || docker compose -f "$COMPOSE_FILE" down
case "${1:-}" in
  --all)   sb stop;;
  --purge) sb stop --no-backup;;
esac
log "Stopped"
