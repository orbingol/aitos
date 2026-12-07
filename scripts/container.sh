#!/usr/bin/env bash
# Dispatch compose commands to Docker Compose or opossum.
# AITOS_COMPOSE_RUNTIME=docker|opossum overrides detection.
# When unset, docker compose wins if `docker compose version` succeeds; otherwise opossum.
# Both runtimes discover docker-compose.yml (production).
# Dev: COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml
# Tests: scripts/run-tests.sh
# In a linked worktree, scripts/lib/worktree-env.sh loads .env.worktree and
# appends docker-compose.worktree.yml. Without that file, every command
# except runtime exits 1.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

# shellcheck source=lib/worktree-env.sh
source "$root/scripts/lib/worktree-env.sh"
if ! aitos_worktree_env "$root"; then
  if [[ "${1:-}" != "runtime" ]]; then
    exit 1
  fi
fi

# setuptools-scm reads this when the image cannot see .git. The latest tag wins; 1.0.0 is the default.
if [[ -z "${SETUPTOOLS_SCM_PRETEND_VERSION:-}" ]]; then
  tag="$(git describe --tags --abbrev=0 2>/dev/null || true)"
  tag="${tag#v}"
  export SETUPTOOLS_SCM_PRETEND_VERSION="${tag:-1.0.0}"
fi

usage() {
  cat <<'EOF'
Usage: scripts/container.sh <command> [args]

  up [--build] [--foreground] [service...]   start detached (opossum up / docker compose up -d)
  run [args...]                              one-off container (pass --rm)
  logs [args...]
  ps [args...]
  stop [args...]
  down [args...]
  exec [args...]
  cp [args...]
  config [args...]
  build [args...]                            build images and exit
  runtime                                    print docker or opossum

AITOS_COMPOSE_RUNTIME=docker|opossum selects the runtime.
When unset, docker compose is used if it runs, otherwise opossum.
Both runtimes discover docker-compose.yml (production).
Dev: COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml
Tests: scripts/run-tests.sh
EOF
}

docker_ok() {
  command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1
}

opossum_ok() {
  command -v opossum >/dev/null 2>&1
}

select_runtime() {
  local choice="${AITOS_COMPOSE_RUNTIME:-}"
  case "$choice" in
    "")
      if docker_ok; then
        printf '%s\n' docker
      elif opossum_ok; then
        printf '%s\n' opossum
      else
        echo "Neither docker compose nor opossum is available." >&2
        exit 1
      fi
      ;;
    docker)
      if ! docker_ok; then
        echo "AITOS_COMPOSE_RUNTIME=docker but docker compose is not available." >&2
        exit 1
      fi
      printf '%s\n' docker
      ;;
    opossum)
      if ! opossum_ok; then
        echo "AITOS_COMPOSE_RUNTIME=opossum but opossum is not available." >&2
        exit 1
      fi
      printf '%s\n' opossum
      ;;
    *)
      echo "AITOS_COMPOSE_RUNTIME must be docker or opossum." >&2
      exit 1
      ;;
  esac
}

cmd_up() {
  local foreground=0
  local -a args=()
  local arg
  for arg in "$@"; do
    case "$arg" in
      --foreground) foreground=1 ;;
      -d | --detach) ;;
      *) args+=("$arg") ;;
    esac
  done
  # Bash 3.2 (macOS /usr/bin/env bash) errors on "${args[@]}" when the array is empty under set -u.
  case "$RUNTIME" in
    docker)
      if ((foreground)); then
        docker compose up ${args[@]+"${args[@]}"}
      else
        docker compose up -d ${args[@]+"${args[@]}"}
      fi
      ;;
    opossum)
      if ((foreground)); then
        opossum up --foreground ${args[@]+"${args[@]}"}
      else
        opossum up ${args[@]+"${args[@]}"}
      fi
      ;;
  esac
}

cmd_pass() {
  local sub="$1"
  shift
  case "$RUNTIME" in
    docker) docker compose "$sub" "$@" ;;
    opossum) opossum "$sub" "$@" ;;
  esac
}

main() {
  if [[ $# -lt 1 || "$1" == "-h" || "$1" == "--help" || "$1" == "help" ]]; then
    usage
    return 0
  fi
  local cmd="$1"
  shift
  RUNTIME="$(select_runtime)"
  case "$cmd" in
    up) cmd_up "$@" ;;
    run | logs | ps | stop | down | exec | cp | config | build) cmd_pass "$cmd" "$@" ;;
    runtime)
      printf '%s\n' "$RUNTIME"
      ;;
    *)
      echo "Unknown command: $cmd" >&2
      usage >&2
      return 1
      ;;
  esac
}

main "$@"
