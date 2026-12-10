# Loaded by scripts/container.sh and scripts/run-tests.sh. Not an executable.
# aitos_worktree_env <root> exports unset keys from <root>/.env.worktree.
# aitos_compose_append adds one file to COMPOSE_FILE when it is not already listed.
# In a linked worktree, aitos_worktree_env appends docker-compose.worktree.yml.

# Read KEY=VALUE lines. Export a key only when it is unset. Never eval values.
aitos_worktree_load_file() {
  local file="$1"
  local line key value
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line%$'\r'}"
    [[ "$line" =~ ^[A-Z_][A-Z0-9_]*= ]] || continue
    key="${line%%=*}"
    value="${line#*=}"
    if [[ -z "${!key+x}" ]]; then
      printf -v "$key" '%s' "$value"
      export "$key"
    fi
  done < "$file"
}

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

# Append the worktree file in a linked worktree. lint in that file is profile
# tools and only supplies a volume, so commands that omit the tools file still
# resolve.
aitos_worktree_append_compose() {
  aitos_compose_append "docker-compose.worktree.yml"
}

# Return 0 on the main checkout and on an initialized linked worktree.
# Return 1 when this checkout is a linked worktree and AITOS_WORKTREE is unset.
aitos_worktree_env() {
  local root="$1"
  local env_file="${root}/.env.worktree"
  if [[ -f "$env_file" ]]; then
    aitos_worktree_load_file "$env_file"
  fi

  local git_out git_dir common_dir
  git_out="$(git -C "$root" rev-parse --path-format=absolute --git-dir --git-common-dir)" || return 1
  git_dir="${git_out%%$'\n'*}"
  common_dir="${git_out#*$'\n'}"
  if [[ "$git_dir" == "$common_dir" ]]; then
    return 0
  fi

  export AITOS_GIT_COMMON_DIR="$common_dir"
  aitos_worktree_append_compose

  if [[ -z "${AITOS_WORKTREE:-}" ]]; then
    echo "This is a git worktree without .env.worktree. Run scripts/worktree.sh init." >&2
    return 1
  fi
}
