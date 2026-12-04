#!/bin/bash
set -euo pipefail

if [[ $# -gt 0 ]]; then
  MAINT_CMD="$*"
else
  MAINT_CMD="yarn install"
fi

compose() {
  local runtime="${AITOS_COMPOSE_RUNTIME:-}"
  if [[ -z "$runtime" ]]; then
    if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
      runtime=docker
    elif command -v opossum >/dev/null 2>&1; then
      runtime=opossum
    else
      echo "Neither docker compose nor opossum is available." >&2
      exit 1
    fi
  fi
  case "$runtime" in
    docker) docker compose "$@" ;;
    opossum) opossum "$@" ;;
    *)
      echo "AITOS_COMPOSE_RUNTIME must be docker or opossum." >&2
      exit 1
      ;;
  esac
}

MAINT_CMD="$MAINT_CMD" compose -f docker-compose.maint.yml run --rm yarn-update
