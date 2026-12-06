---
name: tool-bump-versions
description: >-
  Bumps pinned versions in GitHub Actions workflows, .pre-commit-config.yaml, and Compose image tags.
  Use when updating action SHAs, pre-commit hook revisions, or Dockerfile and Compose base images.
  Python and npm bumps belong to app-bump-versions.
---

# Bump tool versions

Update only the surfaces the user named. When they ask to bump versions and do not name one, update all of them. Do not commit unless they ask.

Leave `runs-on` labels unchanged unless the request names them. Do not add image digests.

## GitHub workflows

Files:

- [`.github/workflows/tests-app.yml`](../../../.github/workflows/tests-app.yml)
- [`.github/workflows/pre-commit.yml`](../../../.github/workflows/pre-commit.yml)
- [`.github/workflows/tests-cli.yml`](../../../.github/workflows/tests-cli.yml)
- [`.github/workflows/tests-cli-docker.yml`](../../../.github/workflows/tests-cli-docker.yml)
- [`.github/workflows/release-cli.yml`](../../../.github/workflows/release-cli.yml)

Each action is pinned as `uses: owner/repo@<40-hex-sha> # vX.Y.Z`. Update the SHA and the version comment together. Keep the SHA pin.

For each `uses` line:

1. Read the latest release tag: `gh api repos/<owner>/<repo>/releases/latest --jq .tag_name`
2. Resolve that tag to a commit: `gh api repos/<owner>/<repo>/git/ref/tags/<tag> --jq .object.sha`
3. If the object type is `tag` (annotated), follow it once: `gh api repos/<owner>/<repo>/git/tags/<sha> --jq .object.sha`
4. Replace the SHA and set the comment to that tag.

## Pre-commit

File: [`.pre-commit-config.yaml`](../../../.pre-commit-config.yaml).

`scripts/container.sh run` passes extra arguments through, and Compose replaces the service command with them:

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint uvx pre-commit autoupdate
```

After autoupdate, if the ruff hook `rev` moved, match it to the `ruff` version from `app-bump-versions`. Do not leave the hook ahead of `uv.lock`.

## Images

Bump pulled `image:` tags in `docker-compose.yml`, `docker-compose.dev.yml`,
`docker-compose.test.yml`, and `docker-compose.cli.yml` only when the user asks.
The Tika and Ollama images are in `docker-compose.yml`.
Confirm the tag exists before writing it.

Base images named in `docker/Dockerfile.backend`, `docker/Dockerfile.web`, and `docker/Dockerfile.lint` (`python:3.12-slim`, `node:24-slim`, `node:24-bookworm`,
`nginxinc/nginx-unprivileged`, `ghcr.io/astral-sh/uv`) stay on those tags unless the request names them.

The Playwright image in `docker-compose.test.yml` (`mcr.microsoft.com/playwright`) follows the `@playwright/test` version.
The Compose pre-commit hook uses `docker:29.10.1-cli` in `scripts/pre-commit-compose-config.sh`.
Bump them together with `app-bump-versions`.
Do not bump one alone.
