#!/usr/bin/env bash
# Clean slate: re-apply all migrations, rebuild images, reseed.
exec "$(dirname "$0")/up.sh" --reset "$@"
