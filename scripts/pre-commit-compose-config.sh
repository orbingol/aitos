#!/usr/bin/env bash
# Resolve the Compose files with the official Docker image.
# docker compose config understands !override and !reset. check-yaml does not.
# The lint image has no Docker CLI, so the hook skips there.
# GitHub Actions runs pre-commit on the runner, which has Docker, and must not skip.
set -euo pipefail

if ! command -v docker >/dev/null 2>&1; then
  if [[ -n "${GITHUB_ACTIONS:-}" ]]; then
    echo "compose-config: docker is required on GitHub Actions." >&2
    exit 1
  fi
  echo "compose-config: docker is not available, skipping." >&2
  exit 0
fi

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
image="docker:29.10.1-cli"

config() {
  local -a run_env=()
  while [[ $# -gt 0 && "$1" == "-e" ]]; do
    run_env+=(-e "$2")
    shift 2
  done
  docker run --rm \
    -v "$root:/work:ro" \
    -w /work \
    ${run_env[@]+"${run_env[@]}"} \
    "$image" \
    docker compose "$@" config >/dev/null
}

config -f docker-compose.yml
config -f docker-compose.yml -f docker-compose.dev.yml
config -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.test.yml --profile e2e
config -f docker-compose.yml -f docker-compose.tools.yml --profile tools
config -e AITOS_GIT_COMMON_DIR=/tmp/git -f docker-compose.yml -f docker-compose.worktree.yml
config -e AITOS_GIT_COMMON_DIR=/tmp/git -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.worktree.yml
config -e AITOS_GIT_COMMON_DIR=/tmp/git -f docker-compose.yml -f docker-compose.tools.yml -f docker-compose.worktree.yml -f docker-compose.worktree-lint.yml --profile tools
