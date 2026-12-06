#!/usr/bin/env bash
# ESLint for apps/web. pre-commit passes paths from the repository root.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root/apps/web"

# Install from the lockfile so a stale node_modules volume cannot keep an older plugin.
npm ci

files=()
for path in "$@"; do
  case "$path" in
    "$root"/apps/web/*) files+=("${path#"$root"/apps/web/}") ;;
    apps/web/*) files+=("${path#apps/web/}") ;;
    *) files+=("$path") ;;
  esac
done

if [[ ${#files[@]} -eq 0 ]]; then
  exit 0
fi

# pre-commit names every matching file, including paths eslint.config.js ignores.
npx eslint --max-warnings 0 --no-warn-ignored "${files[@]}"
