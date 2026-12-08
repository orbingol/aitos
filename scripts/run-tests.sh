#!/bin/bash
set -euo pipefail

# AiToS containerized test runner.
# Layers docker-compose.test.yml on the dev set as project aitos-test,
# or aitos-test-<name> when .env.worktree sets AITOS_WORKTREE.
# The test set publishes no host ports. Readiness uses exec.
#
# AITOS_SUITES is a comma-separated list with no spaces. The default is
# backend,cli,frontend,integration,e2e. backend, cli, and frontend run
# concurrently. Integration and Playwright run after them because they share
# the stack. CI passes a single suite (cli, integration, or e2e).
# PLAYWRIGHT_SHARD, when set, must look like 1/3 and is passed to Playwright.
#
# CLI subprocess tests run inside the backend container, where the aitos
# executable is on PATH and the test stack's Tika and mock Ollama are
# reachable. This script does not enable the tools profile and does not start
# the compose cli service. Enable COMPOSE_PROFILES=tools only if a test has to
# invoke that service.

cd "$(dirname "${BASH_SOURCE[0]}")/.."

# shellcheck source=lib/worktree-env.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/worktree-env.sh"
aitos_worktree_env "$(pwd)"

export COMPOSE_PROJECT_NAME="aitos-test${AITOS_WORKTREE:+-$AITOS_WORKTREE}"
export COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml:docker-compose.test.yml

# Keep this marker aligned with the backend-unit job in
# .github/workflows/tests-app.yml and with the test-cov poe task.
UNIT_MARKER="not integration and not contract and not cli_subprocess and not system and not live"

suites="${AITOS_SUITES:-backend,cli,frontend,integration,e2e}"
if [[ -z "$suites" ]]; then
  suites="backend,cli,frontend,integration,e2e"
fi

if [[ -n "${PLAYWRIGHT_SHARD:-}" && ! "${PLAYWRIGHT_SHARD}" =~ ^[1-9][0-9]*/[1-9][0-9]*$ ]]; then
  echo "PLAYWRIGHT_SHARD must look like 1/3." >&2
  exit 1
fi

IFS=',' read -r -a suite_list <<< "$suites"
for suite_name in "${suite_list[@]}"; do
  case "$suite_name" in
    backend | cli | frontend | integration | e2e) ;;
    *)
      echo "Unknown AITOS_SUITES entry: ${suite_name}" >&2
      exit 1
      ;;
  esac
done

suite_enabled() {
  local name=$1
  local entry
  for entry in "${suite_list[@]}"; do
    if [[ "$entry" == "$name" ]]; then
      return 0
    fi
  done
  return 1
}

provider_key=""
key_check_files=()
pids=()

write_provider_key() {
  mkdir -p .secrets
  provider_key="aitos-ci-$(openssl rand -hex 16)"
  local old_umask
  old_umask="$(umask)"
  umask 077
  printf '%s\n' "$provider_key" > .secrets/ci_openai_compat_api_key
  umask "$old_umask"
  chmod 600 .secrets/ci_openai_compat_api_key
}

cleanup() {
  local pid
  set +e
  if [[ ${#pids[@]} -gt 0 ]]; then
    for pid in "${pids[@]}"; do
      kill "$pid" 2>/dev/null || true
    done
  fi
  if [[ ${#key_check_files[@]} -gt 0 ]]; then
    rm -f "${key_check_files[@]}"
  fi
  COMPOSE_PROFILES=e2e scripts/container.sh down -v
  rm -f .secrets/ci_openai_compat_api_key
}

trap cleanup EXIT

write_provider_key

echo "Starting test environment (project ${COMPOSE_PROJECT_NAME}, suites ${suites})..."
up_services=(backend ollama tika mock-openai)
if suite_enabled frontend || suite_enabled e2e; then
  up_services+=(frontend)
fi
scripts/container.sh up --build "${up_services[@]}"

wait_for_service() {
  local name=$1
  local attempts=0
  local -a probe
  case "$name" in
    backend)
      probe=(python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:3000/health', timeout=2)")
      ;;
    ollama)
      probe=(python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=2)")
      ;;
    frontend)
      probe=(node -e "fetch('http://127.0.0.1:3001').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))")
      ;;
    *)
      echo "Unknown service: ${name}" >&2
      exit 1
      ;;
  esac
  echo "Waiting for ${name}..."
  until scripts/container.sh exec "$name" "${probe[@]}" >/dev/null 2>&1 || [ "$attempts" -ge 90 ]; do
    attempts=$((attempts + 1))
    echo "  waiting for ${name} (attempt ${attempts})"
    sleep 2
  done

  if [ "$attempts" -ge 90 ]; then
    echo "${name} did not become ready in time" >&2
    exit 1
  fi
}

wait_for_service backend
wait_for_service ollama
if suite_enabled frontend || suite_enabled e2e; then
  wait_for_service frontend
fi

reject_provider_key() {
  local label=$1
  local path=$2
  if grep -F -q -- "$provider_key" "$path"; then
    echo "Provider key appeared in ${label}." >&2
    return 1
  fi
}

capture_backend_inspect() {
  local runtime
  runtime="$(scripts/container.sh runtime)"
  if [[ "$runtime" == "docker" ]]; then
    local cid
    cid="$(docker compose ps -q backend)"
    if [[ -z "$cid" ]]; then
      echo "Backend container id is empty." >&2
      exit 1
    fi
    docker inspect "$cid"
    return
  fi
  container inspect "backend.${COMPOSE_PROJECT_NAME}.opossum"
}

check_provider_key() {
  local health providers logs inspect actual expected
  health="$(mktemp)"
  providers="$(mktemp)"
  logs="$(mktemp)"
  inspect="$(mktemp)"
  key_check_files=("$health" "$providers" "$logs" "$inspect")
  scripts/container.sh exec backend python3 -c \
    "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:3000/health', timeout=2).read().decode())" \
    > "$health"
  scripts/container.sh exec backend python3 -c \
    "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:3000/api/providers', timeout=2).read().decode())" \
    > "$providers"
  scripts/container.sh logs backend > "$logs" 2>&1
  capture_backend_inspect > "$inspect"
  actual="$(
    scripts/container.sh exec backend python -c \
      "import hashlib, pathlib; print(hashlib.sha256(pathlib.Path('/run/secrets/openai_compat_api_key').read_text().strip().encode()).hexdigest())"
  )"
  expected="$(printf '%s' "$provider_key" | openssl dgst -sha256 | awk '{print $NF}')"
  if [[ "$actual" != "$expected" ]]; then
    echo "Backend secret file does not match the test key." >&2
    exit 1
  fi
  if ! grep -F -q 'OPENAI_COMPAT_API_KEY_FILE=/run/secrets/openai_compat_api_key' "$inspect"; then
    echo "Backend environment does not point at the secret file." >&2
    exit 1
  fi
  if ! reject_provider_key /health "$health" \
    || ! reject_provider_key /api/providers "$providers" \
    || ! reject_provider_key "backend logs" "$logs" \
    || ! reject_provider_key "container inspect" "$inspect"; then
    exit 1
  fi
  rm -f "${key_check_files[@]}"
  key_check_files=()
  echo "Provider key stayed out of the API, logs, and container environment."
}

echo "Checking the provider key..."
check_provider_key

final_status=0
note_status() {
  local label=$1
  local code=$2
  if [[ "$code" -ne 0 ]]; then
    echo "${label} failed with status ${code}." >&2
    if [[ "$final_status" -eq 0 ]]; then
      final_status=$code
    fi
  fi
}

run_backend() {
  local status=0
  echo "Running backend unit tests..."
  scripts/container.sh exec backend \
    env COVERAGE_FILE=/tmp/aitos-unit.coverage \
    uv run pytest -n auto \
    -m "$UNIT_MARKER" \
    -o cache_dir=/tmp/pytest-cache-unit \
    --cov=aitos \
    --cov-report=term \
    --cov-report=xml:/tmp/aitos-unit-coverage.xml \
    --junitxml=/tmp/aitos-unit-junit.xml \
    || status=$?
  mkdir -p artifacts/coverage artifacts/junit
  scripts/container.sh cp backend:/tmp/aitos-unit.coverage artifacts/coverage/unit.coverage || true
  scripts/container.sh cp backend:/tmp/aitos-unit-coverage.xml artifacts/coverage/unit.xml || true
  scripts/container.sh cp backend:/tmp/aitos-unit-junit.xml artifacts/junit/unit.xml || true
  return "$status"
}

run_cli() {
  local found="" status=0
  if [[ -d tests/cli_subprocess ]]; then
    found="$(find tests/cli_subprocess -type f \( -name 'test_*.py' -o -name '*_test.py' \) -print -quit)"
  fi
  if [[ -z "$found" ]]; then
    echo "No CLI subprocess tests; skipping. The tools profile is not started."
    return 0
  fi
  echo "Running CLI subprocess tests in the backend container."
  echo "The tools profile is not started. The aitos executable on PATH is used."
  scripts/container.sh exec backend \
    env COVERAGE_FILE=/tmp/aitos-cli.coverage \
    uv run pytest -m cli_subprocess tests/cli_subprocess \
    -o cache_dir=/tmp/pytest-cache-cli \
    --cov=aitos \
    --cov-fail-under=0 \
    --cov-report=term \
    --cov-report=xml:/tmp/aitos-cli-coverage.xml \
    --junitxml=/tmp/aitos-cli-junit.xml \
    || status=$?
  mkdir -p artifacts/coverage artifacts/junit
  scripts/container.sh cp backend:/tmp/aitos-cli.coverage artifacts/coverage/cli.coverage || true
  scripts/container.sh cp backend:/tmp/aitos-cli-coverage.xml artifacts/coverage/cli.xml || true
  scripts/container.sh cp backend:/tmp/aitos-cli-junit.xml artifacts/junit/cli.xml || true
  return "$status"
}

run_frontend() {
  local status=0
  echo "Running frontend tests with coverage..."
  scripts/container.sh exec frontend npm run test:coverage || status=$?
  mkdir -p artifacts/frontend
  scripts/container.sh cp frontend:/app/coverage artifacts/frontend || true
  return "$status"
}

run_integration() {
  local status=0
  echo "Running integration tests..."
  scripts/container.sh exec backend \
    env COVERAGE_FILE=/tmp/aitos-integration.coverage \
    uv run pytest -m integration \
    -o cache_dir=/tmp/pytest-cache-integration \
    --cov=aitos \
    --cov-fail-under=0 \
    --cov-report=term \
    --cov-report=xml:/tmp/aitos-integration-coverage.xml \
    --junitxml=/tmp/aitos-integration-junit.xml \
    || status=$?
  mkdir -p artifacts/coverage artifacts/junit
  scripts/container.sh cp backend:/tmp/aitos-integration.coverage artifacts/coverage/integration.coverage || true
  scripts/container.sh cp backend:/tmp/aitos-integration-coverage.xml artifacts/coverage/integration.xml || true
  scripts/container.sh cp backend:/tmp/aitos-integration-junit.xml artifacts/junit/integration.xml || true
  return "$status"
}

copy_e2e_artifacts() {
  mkdir -p artifacts/e2e
  if [[ -d apps/web/artifacts/e2e ]]; then
    cp -R apps/web/artifacts/e2e/. artifacts/e2e/
    return 0
  fi
  return 1
}

run_e2e() {
  local e2e_status=0
  local runtime e2e_name playwright_cmd
  echo "Running end-to-end tests..."
  playwright_cmd='mkdir -p /app/artifacts/e2e && export PLAYWRIGHT_JUNIT_OUTPUT_FILE=/app/artifacts/e2e/junit.xml && npm ci && node e2e/fixtures/generate.mjs && npx playwright test --reporter=list --reporter=html --reporter=junit'
  if [[ -n "${PLAYWRIGHT_SHARD:-}" ]]; then
    echo "Playwright shard ${PLAYWRIGHT_SHARD}"
    playwright_cmd="${playwright_cmd} --shard=${PLAYWRIGHT_SHARD}"
  fi
  runtime="$(scripts/container.sh runtime)"
  e2e_name="${COMPOSE_PROJECT_NAME}-e2e"
  if [[ -n "${PLAYWRIGHT_SHARD:-}" ]]; then
    e2e_name="${e2e_name}-${PLAYWRIGHT_SHARD//\//-}"
  fi
  if [[ "$runtime" == "docker" ]]; then
    docker rm -f "$e2e_name" >/dev/null 2>&1 || true
    COMPOSE_PROFILES=e2e scripts/container.sh run --name "$e2e_name" e2e \
      sh -c "$playwright_cmd" || e2e_status=$?
    if [[ "$e2e_status" -ne 0 ]]; then
      mkdir -p artifacts/e2e
      if ! copy_e2e_artifacts \
        && ! docker cp "${e2e_name}:/app/artifacts/e2e/." artifacts/e2e/ \
        && ! docker cp "${e2e_name}:/artifacts/e2e/." artifacts/e2e/; then
        echo "Could not copy artifacts/e2e from the e2e container." >&2
      fi
    fi
    docker rm -f "$e2e_name" >/dev/null 2>&1 || true
  else
    COMPOSE_PROFILES=e2e scripts/container.sh run --rm e2e \
      sh -c "$playwright_cmd" || e2e_status=$?
    if [[ "$e2e_status" -ne 0 ]]; then
      copy_e2e_artifacts || echo "Could not copy artifacts/e2e from apps/web/artifacts/e2e." >&2
    fi
  fi
  copy_e2e_artifacts || true
  return "$e2e_status"
}

spawn() {
  local label=$1
  shift
  "$@" &
  pids+=("$!")
  spawn_labels+=("$label")
}

mkdir -p artifacts/coverage artifacts/junit artifacts/frontend artifacts/e2e
spawn_labels=()
if suite_enabled backend; then
  spawn backend run_backend
fi
if suite_enabled cli; then
  spawn cli run_cli
fi
if suite_enabled frontend; then
  spawn frontend run_frontend
fi

if [[ ${#pids[@]} -gt 0 ]]; then
  for index in "${!pids[@]}"; do
    code=0
    wait "${pids[$index]}" || code=$?
    note_status "${spawn_labels[$index]}" "$code"
  done
fi
pids=()

if suite_enabled integration; then
  code=0
  run_integration || code=$?
  note_status integration "$code"
fi

if suite_enabled e2e; then
  code=0
  run_e2e || code=$?
  note_status e2e "$code"
fi

echo "Coverage reports are in artifacts/coverage and artifacts/frontend."
if [[ "$final_status" -ne 0 ]]; then
  exit "$final_status"
fi
echo "All requested tests passed."
