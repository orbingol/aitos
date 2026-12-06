#!/bin/bash
set -euo pipefail

# AiToS containerized test runner.
# Layers docker-compose.test.yml on the dev set as project aitos-test.

cd "$(dirname "${BASH_SOURCE[0]}")/.."

export COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml:docker-compose.test.yml
export COMPOSE_PROJECT_NAME=aitos-test

cleanup() {
  COMPOSE_PROFILES=e2e scripts/container.sh down -v
}

trap cleanup EXIT

echo "Starting test environment (with Mock Ollama)..."
scripts/container.sh up --build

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
wait_for_service frontend http://localhost:3001

echo "Running backend tests with coverage..."
scripts/container.sh exec backend uv run pytest --cov=aitos --cov-report=term --cov-report=xml

echo "Running frontend tests with coverage..."
scripts/container.sh exec frontend npm run test:coverage

mkdir -p artifacts/coverage artifacts/frontend
scripts/container.sh cp backend:/app/coverage.xml artifacts/coverage/coverage.xml
scripts/container.sh cp frontend:/app/coverage artifacts/frontend

copy_e2e_artifacts() {
  mkdir -p artifacts/e2e
  if [[ -d apps/web/artifacts/e2e ]]; then
    cp -R apps/web/artifacts/e2e/. artifacts/e2e/
    return 0
  fi
  return 1
}

echo "Running end-to-end tests..."
e2e_status=0
runtime="$(scripts/container.sh runtime)"
if [[ "$runtime" == "docker" ]]; then
  docker rm -f aitos-test-e2e >/dev/null 2>&1 || true
  COMPOSE_PROFILES=e2e scripts/container.sh run --name aitos-test-e2e e2e || e2e_status=$?
  if [[ "$e2e_status" -ne 0 ]]; then
    mkdir -p artifacts/e2e
    if ! docker cp "aitos-test-e2e:/app/artifacts/e2e/." artifacts/e2e/ \
      && ! docker cp "aitos-test-e2e:/artifacts/e2e/." artifacts/e2e/; then
      copy_e2e_artifacts || echo "Could not copy artifacts/e2e from the e2e container." >&2
    fi
  fi
  docker rm -f aitos-test-e2e >/dev/null 2>&1 || true
else
  COMPOSE_PROFILES=e2e scripts/container.sh run --rm e2e || e2e_status=$?
  if [[ "$e2e_status" -ne 0 ]]; then
    copy_e2e_artifacts || echo "Could not copy artifacts/e2e from apps/web/artifacts/e2e." >&2
  fi
fi
if [[ "$e2e_status" -ne 0 ]]; then
  exit "$e2e_status"
fi

echo "Coverage reports generated."
echo "All tests passed!"
