# Loaded by scripts/container.sh. Not an executable.
# aitos_compose_append adds one file to COMPOSE_FILE when it is not already listed.

# Append <file> to COMPOSE_FILE when that name is not already listed.
aitos_compose_append() {
  local file="$1"
  local compose="${COMPOSE_FILE:-docker-compose.yml}"
  case ":${compose}:" in
    *:"${file}":*) ;;
    *)
      COMPOSE_FILE="${compose}:${file}"
      export COMPOSE_FILE
      ;;
  esac
}
