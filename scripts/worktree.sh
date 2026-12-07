#!/usr/bin/env bash
# Create, initialize, list, and remove git worktrees for parallel Compose projects.
# The main checkout is the parent of the git common dir. Every command works from any checkout.
# Bash 3.2 (macOS /bin/bash) is enough. Do not eval .env.worktree.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: scripts/worktree.sh <command> [args]

  add <branch> [<base>] [--show|--no-show] [--open]
                                     create .worktree/<name> on <branch>
                                     <base> defaults to origin/main
  init [<path>]                      write .env.worktree for a linked worktree
  list                               path, branch, slot, ports, dirty state, workspace
  remove <name|path> [--keep-volumes] [--show|--no-show]
                                     stop dev and test projects, then git worktree remove

The main checkout is slot 0. remove does not delete the branch.
Slot N (1-9) adds 100*N to the host ports. See docs/aitos/development/worktrees.rst.
--show runs a VS Code-compatible editor with --add (add) or --remove (remove).
--no-show skips that. With neither flag, show only when stdout is a terminal.
AITOS_EDITOR_BIN names that command. When it is unset, the helper uses the
editor that started the shell, then the first of code, code-insiders, codium,
cursor, windsurf, and positron on PATH. add --open runs that command with -n.
EOF
}

# Parent of the git common dir. That directory is the main checkout.
main_root() {
  local common
  common="$(git rev-parse --path-format=absolute --git-common-dir)"
  dirname "$common"
}

# Branch name to a directory slug: lowercase, [a-z0-9-] only, runs collapsed, 40 chars.
worktree_name_for_branch() {
  local branch="$1"
  local name
  name="$(printf '%s' "$branch" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9-]+/-/g; s/-+/-/g; s/^-+//; s/-+$//')"
  name="${name:0:40}"
  name="$(printf '%s' "$name" | sed -E 's/-+$//')"
  printf '%s\n' "$name"
}

# Rewrite <main-root>/aitos.code-workspace. Keep settings and extensions.
rewrite_workspace() {
  local root dest tmp
  root="$(main_root)"
  dest="${root}/aitos.code-workspace"
  tmp="$(mktemp /tmp/aitos.code-workspace.XXXXXX)"
  git -C "$root" worktree list --porcelain | python3 -c '
import json, os, sys
root = os.path.abspath(sys.argv[1])
existing_path = sys.argv[2]
records = []
current = {}
for line in sys.stdin:
    line = line.rstrip("\n")
    if line.startswith("worktree "):
        if current:
            records.append(current)
        current = {"path": line[len("worktree "):]}
    elif line.startswith("branch "):
        branch = line[len("branch "):]
        prefix = "refs/heads/"
        if branch.startswith(prefix):
            branch = branch[len(prefix):]
        current["branch"] = branch
    elif line == "detached":
        current["branch"] = "(detached)"
if current:
    records.append(current)

def worktree_label(path):
    env_path = os.path.join(path, ".env.worktree")
    if os.path.isfile(env_path):
        with open(env_path, encoding="utf-8") as handle:
            for env_line in handle:
                if env_line.startswith("AITOS_WORKTREE="):
                    return env_line.split("=", 1)[1].strip() or os.path.basename(path)
    return os.path.basename(path)

folders = []
for record in records:
    path = record.get("path", "")
    if os.path.abspath(path) == root:
        folders.append({"name": "aitos (main checkout)", "path": "."})
        continue
    branch = record.get("branch") or "unknown"
    relative = os.path.relpath(path, root)
    folders.append({"name": "%s (%s)" % (worktree_label(path), branch), "path": relative})

existing = {}
if os.path.isfile(existing_path):
    with open(existing_path, encoding="utf-8") as handle:
        loaded = json.load(handle)
    if isinstance(loaded, dict):
        existing = loaded
out = {"folders": folders}
for key in ("settings", "extensions"):
    if key in existing:
        out[key] = existing[key]
json.dump(out, sys.stdout, indent=2)
sys.stdout.write("\n")
' "$root" "$dest" > "$tmp"
  mv "$tmp" "$dest"
  sync_indexing_ignore
}

# True when every entry is blank, a comment, or .worktree/.
indexing_ignore_is_generated() {
  local dest="$1"
  local other
  other="$(grep -v -E '^[[:space:]]*(#|$)' "$dest" | grep -v -E '^[[:space:]]*\.worktree/?[[:space:]]*$' || true)"
  [[ -z "$other" ]]
}

# The main checkout's .cursorindexingignore is local. Create it while a linked
# worktree exists, and remove it when the last one is gone if we wrote it.
sync_indexing_ignore() {
  local root dest count path line
  root="$(main_root)"
  dest="${root}/.cursorindexingignore"
  count=0
  while IFS= read -r line || [[ -n "$line" ]]; do
    case "$line" in
      worktree\ *)
        path="${line#worktree }"
        if [[ "$path" != "$root" ]]; then
          count=$((count + 1))
        fi
        ;;
    esac
  done < <(git -C "$root" worktree list --porcelain)
  if [[ "$count" -eq 0 ]]; then
    if [[ -f "$dest" ]] && indexing_ignore_is_generated "$dest"; then
      rm -f "$dest"
    fi
    return 0
  fi
  if [[ ! -f "$dest" ]]; then
    cat > "$dest" <<'EOF'
# Keep linked worktrees out of the main window index. Agents can still read them.
.worktree/
EOF
    return 0
  fi
  if ! grep -q -E '^[[:space:]]*\.worktree/?[[:space:]]*$' "$dest"; then
    printf '\n.worktree/\n' >> "$dest"
  fi
}

# Empty means "decide from the terminal". 1 shows, 0 does not.
should_show() {
  case "${1:-}" in
    1) return 0 ;;
    0) return 1 ;;
    *) [[ -t 1 ]] ;;
  esac
}

# VS Code and the forks that ship its CLI (--add, --remove, -n).
editor_names() {
  printf '%s\n' code code-insiders codium cursor windsurf positron
}

# App bundle name (without .app) to the CLI file name those forks ship.
editor_cli_name() {
  local app="$1"
  case "$app" in
    "Visual Studio Code") printf '%s\n' code ;;
    "Visual Studio Code - Insiders") printf '%s\n' code-insiders ;;
    "VSCodium") printf '%s\n' codium ;;
    *) printf '%s' "$app" | tr '[:upper:]' '[:lower:]' | tr -d ' ' ;;
  esac
}

# Print an executable in dir. Prefer the name of the running app when we know it.
editor_bin_in_dir() {
  local dir="$1" app="${2:-}" name
  [[ -d "$dir" ]] || return 1
  if [[ -n "$app" ]]; then
    name="$(editor_cli_name "$app")"
    if [[ -x "$dir/$name" ]]; then
      printf '%s\n' "$dir/$name"
      return 0
    fi
  fi
  while IFS= read -r name; do
    if [[ -x "$dir/$name" ]]; then
      printf '%s\n' "$dir/$name"
      return 0
    fi
  done < <(editor_names)
  return 1
}

# Application Support/<product> is how these editors name their config directory.
editor_bin_from_support_path() {
  local hint="$1" name=""
  case "$hint" in
    *"/Application Support/Code - Insiders/"*) name="code-insiders" ;;
    *"/Application Support/Code/"*) name="code" ;;
    *"/Application Support/Cursor/"*) name="cursor" ;;
    *"/Application Support/VSCodium/"*) name="codium" ;;
    *"/Application Support/Windsurf/"*) name="windsurf" ;;
    *"/Application Support/Positron/"*) name="positron" ;;
    *) return 1 ;;
  esac
  if command -v "$name" >/dev/null 2>&1; then
    command -v "$name"
    return 0
  fi
  return 1
}

# The CLI of the editor that started this shell. VS Code and its forks record
# their install path in the environment. A machine with several of them then
# uses the one that is open, not whichever `code` comes first on PATH.
editor_bin_from_session() {
  local hint bundle app path dir base app_re path_re
  # Paths in these variables are double-quoted. Stop at the quote so spaces in
  # "Visual Studio Code.app" stay part of the path.
  app_re='(/[^"]+\.app)'
  path_re='(/[^"]+)'
  while IFS= read -r hint || [[ -n "$hint" ]]; do
    [[ -n "$hint" ]] || continue
    if [[ "$hint" =~ $app_re ]]; then
      bundle="${BASH_REMATCH[1]}"
      app="$(basename "$bundle" .app)"
      if editor_bin_in_dir "$bundle/Contents/Resources/app/bin" "$app"; then
        return 0
      fi
    fi
    if [[ "$hint" =~ $path_re ]]; then
      path="${BASH_REMATCH[1]}"
    else
      continue
    fi
    case "$path" in
      *.app/*|*/[Rr]esources/app/*) ;;
      *) continue ;;
    esac
    app=""
    case "$path" in
      *.app/*)
        app="${path%.app/*}"
        app="${app##*/}"
        ;;
    esac
    dir="$path"
    while [[ -n "$dir" && "$dir" != "/" ]]; do
      if editor_bin_in_dir "$dir/bin" "$app"; then
        return 0
      fi
      if [[ "$(basename "$dir")" == "app" ]]; then
        base="$(dirname "$(dirname "$dir")")"
        if editor_bin_in_dir "$base/bin" "$app"; then
          return 0
        fi
      fi
      base="$(dirname "$dir")"
      [[ "$base" == "$dir" ]] && break
      case "$base" in
        /|/usr|/usr/share|/usr/lib|/Applications|/Users|/home) break ;;
      esac
      dir="$base"
    done
  done <<EOF
${VSCODE_GIT_ASKPASS_MAIN:-}
${VSCODE_GIT_ASKPASS_NODE:-}
${VSCODE_NLS_CONFIG:-}
${CURSOR_CLI:-}
EOF
  while IFS= read -r hint || [[ -n "$hint" ]]; do
    [[ -n "$hint" ]] || continue
    if editor_bin_from_support_path "$hint"; then
      return 0
    fi
  done <<EOF
${VSCODE_CODE_CACHE_PATH:-}
${VSCODE_IPC_HOOK:-}
EOF
  return 1
}

# AITOS_EDITOR_BIN, else the current editor, else the first known CLI on PATH.
resolve_editor_bin() {
  local name
  if [[ -n "${AITOS_EDITOR_BIN:-}" ]]; then
    printf '%s\n' "$AITOS_EDITOR_BIN"
    return 0
  fi
  if editor_bin_from_session; then
    return 0
  fi
  while IFS= read -r name; do
    if command -v "$name" >/dev/null 2>&1; then
      command -v "$name"
      return 0
    fi
  done < <(editor_names)
  return 1
}

# Never fail the caller. A missing command prints what to run and returns.
editor_run() {
  local editor_bin
  editor_bin="$(resolve_editor_bin 2>/dev/null || true)"
  if [[ -z "$editor_bin" ]]; then
    printf 'No VS Code-compatible editor is on PATH. Set AITOS_EDITOR_BIN and run it with:' >&2
    printf ' %s' "$@" >&2
    printf '\n' >&2
    return 0
  fi
  if ! command -v "$editor_bin" >/dev/null 2>&1; then
    printf 'Editor command not found. Run: %s' "$editor_bin" >&2
    printf ' %s' "$@" >&2
    printf '\n' >&2
    return 0
  fi
  "$editor_bin" "$@" || true
}

env_value() {
  local file="$1"
  local want="$2"
  local line
  [[ -f "$file" ]] || return 1
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line%$'\r'}"
    case "$line" in
      "$want"=*)
        printf '%s\n' "${line#"$want"=}"
        return 0
        ;;
    esac
  done < "$file"
  return 1
}

used_slot_list() {
  local line path slot
  while IFS= read -r line || [[ -n "$line" ]]; do
    case "$line" in
      worktree\ *)
        path="${line#worktree }"
        if [[ -f "$path/.env.worktree" ]]; then
          slot="$(env_value "$path/.env.worktree" AITOS_WORKTREE_SLOT || true)"
          if [[ "$slot" =~ ^[1-9]$ ]]; then
            printf '%s\n' "$slot"
          fi
        fi
        ;;
    esac
  done < <(git worktree list --porcelain)
}

pick_slot() {
  local used s
  used="$(used_slot_list | tr '\n' ' ')"
  for s in 1 2 3 4 5 6 7 8 9; do
    case " ${used} " in
      *" ${s} "*) ;;
      *)
        printf '%s\n' "$s"
        return 0
        ;;
    esac
  done
  return 1
}

write_env_file() {
  local path="$1"
  local name="$2"
  local slot="$3"
  local backend frontend docs_port http tika ollama
  backend=$((3000 + 100 * slot))
  frontend=$((3001 + 100 * slot))
  docs_port=$((3002 + 100 * slot))
  http=$((8080 + 100 * slot))
  tika=$((9998 + 100 * slot))
  ollama=$((11434 + 100 * slot))
  {
    printf '%s\n' "# Generated by scripts/worktree.sh. Read by scripts/container.sh and scripts/run-tests.sh."
    printf 'AITOS_WORKTREE=%s\n' "$name"
    printf 'AITOS_WORKTREE_SLOT=%s\n' "$slot"
    printf 'COMPOSE_PROJECT_NAME=aitos-%s\n' "$name"
    printf 'AITOS_IMAGE_SUFFIX=-%s\n' "$name"
    printf 'AITOS_BACKEND_PORT=%s\n' "$backend"
    printf 'AITOS_FRONTEND_PORT=%s\n' "$frontend"
    printf 'AITOS_DOCS_PORT=%s\n' "$docs_port"
    printf 'AITOS_HTTP_PORT=%s\n' "$http"
    printf 'AITOS_TIKA_PORT=%s\n' "$tika"
    printf 'AITOS_OLLAMA_PORT=%s\n' "$ollama"
    if [[ -n "${OLLAMA_MODELS_PATH:-}" ]]; then
      printf 'OLLAMA_MODELS_PATH=%s\n' "$OLLAMA_MODELS_PATH"
    fi
  } > "$path/.env.worktree"
}

toplevel_of() {
  local path="$1"
  git -C "$path" rev-parse --show-toplevel
}

cmd_init() {
  local path="${1:-}"
  if [[ -z "$path" ]]; then
    path="$(git rev-parse --show-toplevel)"
  else
    path="$(toplevel_of "$path")"
  fi
  local root
  root="$(main_root)"
  if [[ "$path" == "$root" ]]; then
    echo "Refusing to init the main checkout. It stays on slot 0." >&2
    exit 1
  fi
  local git_out git_dir common_dir
  git_out="$(git -C "$path" rev-parse --path-format=absolute --git-dir --git-common-dir)"
  git_dir="${git_out%%$'\n'*}"
  common_dir="${git_out#*$'\n'}"
  if [[ "$git_dir" == "$common_dir" ]]; then
    echo "Refusing to init a checkout that is not a linked worktree." >&2
    exit 1
  fi
  if [[ -f "$path/.env.worktree" ]]; then
    cat "$path/.env.worktree"
    rewrite_workspace
    exit 0
  fi
  local branch name slot
  branch="$(git -C "$path" rev-parse --abbrev-ref HEAD)"
  if [[ "$branch" == "HEAD" ]]; then
    echo "This worktree has a detached HEAD. Check out a branch, or create it with scripts/worktree.sh add." >&2
    exit 1
  fi
  name="$(worktree_name_for_branch "$branch")"
  if [[ -z "$name" ]]; then
    echo "Branch ${branch} does not produce a worktree directory name." >&2
    exit 1
  fi
  slot="$(pick_slot)" || {
    echo "All worktree slots 1-9 are in use." >&2
    exit 1
  }
  write_env_file "$path" "$name" "$slot"
  if [[ -z "${OLLAMA_MODELS_PATH:-}" ]]; then
    echo "Set OLLAMA_MODELS_PATH to a host directory to share Ollama models across checkouts." >&2
  fi
  rewrite_workspace
  cat "$path/.env.worktree"
}

cmd_add() {
  local branch="" base="origin/main" show="" open=0
  local -a positionals=()
  local arg
  for arg in "$@"; do
    case "$arg" in
      --show) show=1 ;;
      --no-show) show=0 ;;
      --open) open=1 ;;
      --)
        ;;
      -*)
        echo "Unknown option: ${arg}" >&2
        usage >&2
        exit 1
        ;;
      *) positionals+=("$arg") ;;
    esac
  done
  if [[ ${#positionals[@]} -lt 1 || ${#positionals[@]} -gt 2 ]]; then
    usage >&2
    exit 1
  fi
  branch="${positionals[0]}"
  if [[ ${#positionals[@]} -eq 2 ]]; then
    base="${positionals[1]}"
  fi
  local root name path
  root="$(main_root)"
  name="$(worktree_name_for_branch "$branch")"
  if [[ -z "$name" ]]; then
    echo "Branch ${branch} does not produce a worktree directory name." >&2
    exit 1
  fi
  path="${root}/.worktree/${name}"
  if [[ -e "$path" ]]; then
    echo "Worktree already exists: ${path}" >&2
    exit 1
  fi
  mkdir -p "${root}/.worktree"
  # -c belongs on git, not on worktree add. Absolute gitdir paths let the
  # lint container mount the common dir at the same path the .git file records.
  if git -C "$root" show-ref --verify --quiet "refs/heads/${branch}"; then
    git -C "$root" -c worktree.useRelativePaths=false worktree add "$path" "$branch"
  else
    git -C "$root" -c worktree.useRelativePaths=false worktree add --no-track -b "$branch" "$path" "$base"
  fi
  cmd_init "$path"
  local slot backend frontend docs_port
  slot="$(env_value "$path/.env.worktree" AITOS_WORKTREE_SLOT)"
  backend="$(env_value "$path/.env.worktree" AITOS_BACKEND_PORT)"
  frontend="$(env_value "$path/.env.worktree" AITOS_FRONTEND_PORT)"
  docs_port="$(env_value "$path/.env.worktree" AITOS_DOCS_PORT)"
  printf 'path: %s\nbranch: %s\nslot: %s\nfrontend: http://localhost:%s\nbackend: http://localhost:%s/api/docs\ndocs: http://localhost:%s\n' \
    "$path" "$branch" "$slot" "$frontend" "$backend" "$docs_port"
  if should_show "$show"; then
    echo "Adding a second folder to a window that has only one turns it into a multi-folder workspace, which can restart that window's extensions." >&2
    editor_run --add "$path"
  fi
  if [[ "$open" -eq 1 ]]; then
    editor_run -n "$path"
  fi
}

print_worktree_row() {
  local path="$1"
  local branch="$2"
  local root slot backend frontend state
  root="$(main_root)"
  if [[ "$path" == "$root" ]]; then
    slot=0
    backend=3000
    frontend=3001
  elif [[ -f "$path/.env.worktree" ]]; then
    slot="$(env_value "$path/.env.worktree" AITOS_WORKTREE_SLOT || true)"
    backend="$(env_value "$path/.env.worktree" AITOS_BACKEND_PORT || true)"
    frontend="$(env_value "$path/.env.worktree" AITOS_FRONTEND_PORT || true)"
    [[ -n "$slot" ]] || slot="-"
    [[ -n "$backend" ]] || backend="-"
    [[ -n "$frontend" ]] || frontend="-"
  else
    slot="-"
    backend="-"
    frontend="-"
  fi
  if [[ -n "$(git -C "$path" status --porcelain)" ]]; then
    state="dirty"
  else
    state="clean"
  fi
  printf '%s  %s  slot=%s  backend=%s  frontend=%s  %s\n' \
    "$path" "${branch:-unknown}" "$slot" "$backend" "$frontend" "$state"
}

cmd_list() {
  if [[ $# -gt 0 ]]; then
    usage >&2
    exit 1
  fi
  local line path="" branch=""
  while IFS= read -r line || [[ -n "$line" ]]; do
    case "$line" in
      worktree\ *)
        if [[ -n "$path" ]]; then
          print_worktree_row "$path" "$branch"
        fi
        path="${line#worktree }"
        branch=""
        ;;
      branch\ *)
        branch="${line#branch }"
        branch="${branch#refs/heads/}"
        ;;
      detached)
        branch="(detached)"
        ;;
    esac
  done < <(git worktree list --porcelain)
  if [[ -n "$path" ]]; then
    print_worktree_row "$path" "$branch"
  fi
  printf 'workspace: %s/aitos.code-workspace\n' "$(main_root)"
}

resolve_worktree() {
  local root="$1"
  local target="$2"
  local path name
  if [[ -d "$target" ]]; then
    path="$(git -C "$target" rev-parse --show-toplevel 2>/dev/null || true)"
    if [[ -n "$path" ]]; then
      printf '%s\n' "$path"
      return 0
    fi
  fi
  if [[ -d "${root}/.worktree/${target}" ]]; then
    printf '%s\n' "${root}/.worktree/${target}"
    return 0
  fi
  while IFS= read -r line || [[ -n "$line" ]]; do
    case "$line" in
      worktree\ *)
        path="${line#worktree }"
        name="$(env_value "$path/.env.worktree" AITOS_WORKTREE || true)"
        if [[ "$name" == "$target" || "$(basename "$path")" == "$target" ]]; then
          printf '%s\n' "$path"
          return 0
        fi
        ;;
    esac
  done < <(git -C "$root" worktree list --porcelain)
  echo "No worktree matches ${target}." >&2
  return 1
}

image_tags() {
  local runtime="$1"
  if [[ "$runtime" == "docker" ]]; then
    docker images --format '{{.Repository}}:{{.Tag}}'
    return 0
  fi
  # Apple container prints a table: NAME TAG DIGEST. Tags have no spaces.
  container image list | awk 'NR > 1 && NF >= 2 { print $1 ":" $2 }'
}

print_leftover_images() {
  local runtime="$1"
  local suffix="$2"
  local tags tag
  local -a found=()
  tags="$(image_tags "$runtime" 2>/dev/null | grep -F -- "$suffix" || true)"
  if [[ -z "$tags" ]]; then
    echo "No local images carry suffix ${suffix}."
    return 0
  fi
  echo "Images still tagged with ${suffix}:"
  printf '%s\n' "$tags"
  while IFS= read -r tag; do
    [[ -n "$tag" ]] && found+=("$tag")
  done <<EOF
$tags
EOF
  if [[ "$runtime" == "docker" ]]; then
    printf 'Remove them with: docker image rm'
  else
    printf 'Remove them with: container image delete'
  fi
  printf ' %s' "${found[@]}"
  printf '\n'
}

cmd_remove() {
  local target="" keep=0 show="" arg
  for arg in "$@"; do
    case "$arg" in
      --keep-volumes) keep=1 ;;
      --show) show=1 ;;
      --no-show) show=0 ;;
      -*)
        echo "Unknown option: ${arg}" >&2
        usage >&2
        exit 1
        ;;
      *)
        if [[ -n "$target" ]]; then
          echo "remove takes one worktree." >&2
          exit 1
        fi
        target="$arg"
        ;;
    esac
  done
  if [[ -z "$target" ]]; then
    usage >&2
    exit 1
  fi
  local root path
  root="$(main_root)"
  path="$(resolve_worktree "$root" "$target")"
  if [[ "$path" == "$root" ]]; then
    echo "Refusing to remove the main checkout." >&2
    exit 1
  fi
  local name suffix
  name="$(env_value "$path/.env.worktree" AITOS_WORKTREE || true)"
  if [[ -z "$name" ]]; then
    name="$(basename "$path")"
  fi
  suffix="$(env_value "$path/.env.worktree" AITOS_IMAGE_SUFFIX || true)"
  if [[ -z "$suffix" ]]; then
    suffix="-${name}"
  fi
  local -a down_args=(down)
  if [[ "$keep" -eq 0 ]]; then
    down_args+=(-v)
  fi
  local script="${path}/scripts/container.sh"
  local runtime="opossum"
  if [[ -f "$script" ]]; then
    COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
      "$script" "${down_args[@]}" || true
    COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml:docker-compose.test.yml \
      COMPOSE_PROJECT_NAME="aitos-test-${name}" \
      COMPOSE_PROFILES=e2e \
      "$script" "${down_args[@]}" || true
    runtime="$("$script" runtime 2>/dev/null || printf '%s\n' opossum)"
  fi
  local cwd
  cwd="$(pwd -P)"
  case "${cwd}/" in
    "${path}/"*)
      echo "git worktree remove cannot run from inside ${path}. The projects were stopped. Run scripts/worktree.sh remove again from the main checkout." >&2
      exit 1
      ;;
  esac
  if should_show "$show"; then
    editor_run --remove "$path"
  fi
  if ! git -C "$root" worktree remove "$path"; then
    echo "git worktree remove failed for ${path}. The branch was kept." >&2
    exit 1
  fi
  rewrite_workspace
  echo "Removed ${path}. The branch was kept."
  print_leftover_images "$runtime" "$suffix"
}

main() {
  local cmd="${1:-}"
  if [[ -z "$cmd" || "$cmd" == "-h" || "$cmd" == "--help" || "$cmd" == "help" ]]; then
    usage
    exit 0
  fi
  shift
  case "$cmd" in
    add) cmd_add "$@" ;;
    init) cmd_init "$@" ;;
    list) cmd_list "$@" ;;
    remove) cmd_remove "$@" ;;
    *)
      echo "Unknown command: ${cmd}" >&2
      usage >&2
      exit 1
      ;;
  esac
}

main "$@"
