#!/usr/bin/env bash
# ESLint for the frontend. pre-commit passes paths from the repository root.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root/frontend"

# Install from the lockfile so a stale node_modules volume cannot keep an older plugin.
npm ci

files=()
for path in "$@"; do
  case "$path" in
    "$root"/frontend/*) files+=("${path#"$root"/frontend/}") ;;
    frontend/*) files+=("${path#frontend/}") ;;
    *) files+=("$path") ;;
  esac
done

if [[ ${#files[@]} -eq 0 ]]; then
  exit 0
fi

# pre-commit names every matching file, including paths eslint.config.js ignores.
npx eslint --max-warnings 0 --no-warn-ignored "${files[@]}"
