#!/bin/bash
set -euo pipefail

# AiToS containerized test runner.
# Uses Docker Compose when it is available, otherwise opossum.
# AITOS_COMPOSE_RUNTIME=docker|opossum overrides detection.

COMPOSE_FILES=(-f docker-compose.yml -f docker-compose.test.yml)

if [[ -z "${SETUPTOOLS_SCM_PRETEND_VERSION:-}" ]]; then
  tag="$(git describe --tags --abbrev=0 2>/dev/null || true)"
  tag="${tag#v}"
  export SETUPTOOLS_SCM_PRETEND_VERSION="${tag:-1.0.0}"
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
    docker) docker compose "${COMPOSE_FILES[@]}" "$@" ;;
    opossum) opossum "${COMPOSE_FILES[@]}" "$@" ;;
    *)
      echo "AITOS_COMPOSE_RUNTIME must be docker or opossum." >&2
      exit 1
      ;;
  esac
}

cleanup() {
  compose down -v
}

trap cleanup EXIT

echo "Starting test environment (with Mock Ollama)..."
if [[ "${AITOS_COMPOSE_RUNTIME:-}" == "docker" ]] || { [[ -z "${AITOS_COMPOSE_RUNTIME:-}" ]] && command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; }; then
  compose up -d --build
else
  compose up --build
fi

wait_for_service() {
  local name=$1
  local url=$2
  local attempts=0
  echo "Waiting for ${name}..."
  until curl -fsS "$url" >/dev/null 2>&1 || [ "$attempts" -ge 90 ]; do
    attempts=$((attempts + 1))
    echo "  waiting for ${name} (attempt ${attempts})"
    sleep 2
  done

  if [ "$attempts" -ge 90 ]; then
    echo "${name} did not become ready in time" >&2
    exit 1
  fi
}

wait_for_service backend http://localhost:3000/health
wait_for_service ollama http://localhost:11434/api/tags

echo "Running backend tests with coverage..."
compose exec backend uv run pytest --cov=aitos --cov-report=term --cov-report=xml

echo "Running frontend tests with coverage..."
compose exec frontend yarn test:coverage

mkdir -p artifacts/backend artifacts/frontend
compose cp backend:/app/coverage.xml artifacts/backend/coverage.xml
compose cp frontend:/app/coverage artifacts/frontend

echo "Coverage reports generated."
echo "All tests passed!"
