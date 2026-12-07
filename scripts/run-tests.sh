#!/bin/bash
set -euo pipefail

# AiToS containerized test runner.
# Layers docker-compose.test.yml on the dev set as project aitos-test.

cd "$(dirname "${BASH_SOURCE[0]}")/.."

export COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml:docker-compose.test.yml:docker-compose.test-secret.yml
export COMPOSE_PROJECT_NAME=aitos-test

provider_key=""
key_check_files=()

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
  set +e
  if [[ ${#key_check_files[@]} -gt 0 ]]; then
    rm -f "${key_check_files[@]}"
  fi
  COMPOSE_PROFILES=e2e scripts/container.sh down -v
  rm -f .secrets/ci_openai_compat_api_key
}

trap cleanup EXIT

write_provider_key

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
  curl -fsS http://localhost:3000/health > "$health"
  curl -fsS http://localhost:3000/api/providers > "$providers"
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
