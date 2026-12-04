#!/usr/bin/env bash
# ESLint for the frontend. pre-commit passes paths from the repository root.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root/frontend"

# `corepack yarn` honors packageManager. The image's /usr/local/bin/yarn is Yarn 1.
# Always install so a stale node_modules volume cannot keep an older ESLint plugin.
corepack yarn install --immutable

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

corepack yarn eslint --max-warnings 0 "${files[@]}"
