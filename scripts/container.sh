#!/usr/bin/env bash
# Dispatch compose commands to Docker Compose or opossum.
# AITOS_COMPOSE_RUNTIME=docker|opossum overrides detection.
# When unset, docker compose wins if `docker compose version` succeeds; otherwise opossum.
# Both runtimes discover docker-compose.yml (production).
# Dev: COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml
# Tests: scripts/run-tests.sh
# When COMPOSE_PROFILES contains tools, this script appends
# docker-compose.tools.yml.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

# shellcheck source=lib/compose-file.sh
source "$root/scripts/lib/compose-file.sh"
case ",${COMPOSE_PROFILES:-}," in
  *,tools,*)
    aitos_compose_append "docker-compose.tools.yml"
    ;;
esac

# Compose Ollama is profile `ollama` (see docker-compose.yml). Enable it unless
# the caller asked for host Ollama. Do not default AITOS_OLLAMA_URL here: the
# runtime is unknown until main() runs, and opossum needs the Compose gateway
# (host.docker.internal does not resolve). See aitos_host_ollama_url.
# Ollama URL/MLX/context tunables live in docker-compose.config.yml.
aitos_compose_ollama_profile() {
  case "${AITOS_HOST_OLLAMA:-}" in
    1 | true | TRUE | yes | YES)
      return 0
      ;;
  esac
  case ",${COMPOSE_PROFILES:-}," in
    *,ollama,*) ;;
    *)
      if [[ -n "${COMPOSE_PROFILES:-}" ]]; then
        export COMPOSE_PROFILES="${COMPOSE_PROFILES},ollama"
      else
        export COMPOSE_PROFILES=ollama
      fi
      ;;
  esac
}
aitos_compose_ollama_profile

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
COMPOSE_PROFILES=tools appends docker-compose.tools.yml (the lint service).
Unless AITOS_HOST_OLLAMA is set, the script adds profile ollama so Compose
Ollama starts. AITOS_HOST_OLLAMA=1 keeps Compose ollama off and defaults
AITOS_OLLAMA_URL to host.docker.internal (opossum: Compose network gateway
when unset). Ollama settings live in docker-compose.config.yml.
run -e KEY=VALUE works on opossum by exporting KEY. The compose file must reference it.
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

# Default host-Ollama URL once the runtime is known. opossum ignores
# extra_hosts / host-gateway, so use the Compose network IPv4 gateway.
# Docker Compose keeps host.docker.internal. A user-set AITOS_OLLAMA_URL wins.
aitos_host_ollama_url() {
  case "${AITOS_HOST_OLLAMA:-}" in
    1 | true | TRUE | yes | YES) ;;
    *) return 0 ;;
  esac
  [[ -z "${AITOS_OLLAMA_URL:-}" ]] || return 0
  if [[ "$RUNTIME" == "opossum" ]] && command -v container >/dev/null 2>&1; then
    local net_name gw
    net_name="${COMPOSE_PROJECT_NAME:-aitos}-net"
    gw="$(
      container network inspect "$net_name" 2>/dev/null | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    raise SystemExit(0)
items = data if isinstance(data, list) else [data]
for item in items:
    gw = (item.get("status") or {}).get("ipv4Gateway") or ""
    if gw:
        print(gw)
        break
' || true
    )"
    if [[ -n "$gw" ]]; then
      export AITOS_OLLAMA_URL="http://${gw}:11434"
      return 0
    fi
  fi
  export AITOS_OLLAMA_URL="http://host.docker.internal:11434"
}

# After opossum up the network exists; replace a missing or broken default URL
# and recreate backend so it picks up the gateway.
aitos_refresh_host_ollama_after_up() {
  case "${AITOS_HOST_OLLAMA:-}" in
    1 | true | TRUE | yes | YES) ;;
    *) return 0 ;;
  esac
  [[ "$RUNTIME" == "opossum" ]] || return 0
  local prev="${AITOS_OLLAMA_URL:-}"
  unset AITOS_OLLAMA_URL
  aitos_host_ollama_url
  if [[ -z "${AITOS_OLLAMA_URL:-}" || "${AITOS_OLLAMA_URL}" == "$prev" ]]; then
    return 0
  fi
  # Recreate API (and frontend so nginx does not keep a stale backend address).
  # One-off CLI runs inherit AITOS_OLLAMA_URL from this shell on the next invoke.
  opossum up backend frontend >/dev/null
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

# opossum has no docker compose -e flag. Export KEY=VALUE and drop the flag.
# Compose files that reference the variable then pass it into the container.
cmd_pass() {
  local sub="$1"
  shift
  case "$RUNTIME" in
    docker) docker compose "$sub" "$@" ;;
    opossum)
      local -a args=()
      local pair key value
      while [[ $# -gt 0 ]]; do
        case "$1" in
          -e | --env)
            if [[ $# -lt 2 ]]; then
              echo "container.sh: $1 needs a KEY=VALUE argument." >&2
              return 1
            fi
            pair="$2"
            key="${pair%%=*}"
            value="${pair#*=}"
            if [[ ! "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
              echo "container.sh: invalid environment name: $key" >&2
              return 1
            fi
            printf -v "$key" '%s' "$value"
            # ${key?} is an indirect export of the name in key. The opossum -e path depends on it.
            export "${key?}"
            shift 2
            ;;
          *)
            args+=("$1")
            shift
            ;;
        esac
      done
      opossum "$sub" ${args[@]+"${args[@]}"}
      ;;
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
  aitos_host_ollama_url
  case "$cmd" in
    up)
      cmd_up "$@"
      aitos_refresh_host_ollama_after_up
      ;;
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
