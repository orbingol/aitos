#!/usr/bin/env bash
# Lint Dockerfiles with hadolint and shell scripts with shellcheck.
# Both services are in docker-compose.tools.yml (profile tools).
# The lint image has no container CLI, so the hook skips there.
# GitHub Actions runs pre-commit on the runner and must not skip.
set -euo pipefail

container_cli() {
  if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    return 0
  fi
  command -v opossum >/dev/null 2>&1
}

if ! container_cli; then
  if [[ -n "${GITHUB_ACTIONS:-}" ]]; then
    echo "docker-lint: a container CLI is required on GitHub Actions." >&2
    exit 1
  fi
  echo "docker-lint: container CLI is not available, skipping." >&2
  exit 0
fi

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

is_dockerfile() {
  case "$1" in
    docker/Dockerfile.backend | docker/Dockerfile.docs | docker/Dockerfile.lint | docker/Dockerfile.web)
      return 0
      ;;
  esac
  return 1
}

is_shell() {
  case "$1" in
    docker/backend/docker-entrypoint.sh | scripts/*.sh) return 0 ;;
  esac
  return 1
}

dockerfiles=()
shells=()

collect() {
  local path="$1"
  case "$path" in
    "$root"/*) path="${path#"$root"/}" ;;
  esac
  if is_dockerfile "$path"; then
    dockerfiles+=("$path")
  elif is_shell "$path"; then
    shells+=("$path")
  fi
}

if [[ $# -eq 0 ]]; then
  dockerfiles=(
    docker/Dockerfile.backend
    docker/Dockerfile.docs
    docker/Dockerfile.lint
    docker/Dockerfile.web
  )
  shells=(docker/backend/docker-entrypoint.sh)
  for path in scripts/*.sh; do
    shells+=("$path")
  done
else
  for path in "$@"; do
    collect "$path"
  done
fi

export COMPOSE_PROFILES=tools

if [[ ${#dockerfiles[@]} -gt 0 ]]; then
  scripts/container.sh run --rm hadolint "${dockerfiles[@]}"
fi
if [[ ${#shells[@]} -gt 0 ]]; then
  scripts/container.sh run --rm shellcheck "${shells[@]}"
fi
