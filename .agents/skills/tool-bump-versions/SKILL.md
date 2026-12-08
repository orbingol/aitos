---
name: tool-bump-versions
description: >-
  Bumps pinned versions in GitHub Actions workflows, .pre-commit-config.yaml, and Compose image tags.
  Use when updating action SHAs, pre-commit hook revisions, or Dockerfile and Compose base images.
  Workflows include build-docs.yml. The docs image is python:3.12-slim plus nginxinc/nginx-unprivileged:1.31-alpine.
  Python and npm bumps belong to app-bump-versions.
---

# Bump tool versions

Update only the surfaces the user named. When they ask to bump versions and do not name one, update all of them. Do not commit unless they ask.

Leave `runs-on` labels unchanged unless the request names them. Do not add image digests except the hadolint and shellcheck pins in the Images section.

## GitHub workflows

Files:

- [`.github/workflows/tests-app.yml`](../../../.github/workflows/tests-app.yml)
- [`.github/workflows/build-package.yml`](../../../.github/workflows/build-package.yml)
- [`.github/workflows/tests-wheel.yml`](../../../.github/workflows/tests-wheel.yml)
- [`.github/workflows/pre-commit.yml`](../../../.github/workflows/pre-commit.yml)
- [`.github/workflows/publish-wheel.yml`](../../../.github/workflows/publish-wheel.yml)
- [`.github/workflows/publish-docs.yml`](../../../.github/workflows/publish-docs.yml)
- [`.github/workflows/build-docs.yml`](../../../.github/workflows/build-docs.yml)
- [`.github/workflows/zizmor.yml`](../../../.github/workflows/zizmor.yml)

Each action is pinned as `uses: owner/repo@<40-hex-sha> # vX.Y.Z`. Update the SHA and the version comment together. Keep the SHA pin.

For each `uses` line:

1. Read the latest release tag: `gh api repos/<owner>/<repo>/releases/latest --jq .tag_name`
2. Resolve that tag to a commit: `gh api repos/<owner>/<repo>/git/ref/tags/<tag> --jq .object.sha`
3. If the object type is `tag` (annotated), follow it once: `gh api repos/<owner>/<repo>/git/tags/<sha> --jq .object.sha`
4. Replace the SHA and set the comment to that tag.

[`.github/dependabot.yml`](../../../.github/dependabot.yml) opens one grouped pull request a week for these action SHAs, after a 7-day cooldown.
Review that pull request. When you bump a pin by hand, still update the SHA and the version comment together.

Keep these three on the same zizmor release:

- the `zizmorcore/zizmor-pre-commit` `rev` in [`.pre-commit-config.yaml`](../../../.pre-commit-config.yaml)
- the `version:` input in [`.github/workflows/zizmor.yml`](../../../.github/workflows/zizmor.yml)
- the `ghcr.io/zizmorcore/zizmor` tag in [`app-run-linter`](../app-run-linter/SKILL.md)

## Pre-commit

File: [`.pre-commit-config.yaml`](../../../.pre-commit-config.yaml).

`scripts/container.sh run` passes extra arguments through, and Compose replaces the service command with them:

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint uvx pre-commit autoupdate
```

After autoupdate, if the ruff hook `rev` moved, match it to the `ruff` version from `app-bump-versions`. Do not leave the hook ahead of `uv.lock`.

## Images

Bump pulled `image:` tags in `docker-compose.yml`, `docker-compose.tools.yml`, `docker-compose.dev.yml`, and `docker-compose.test.yml` only when the user asks.
hadolint and shellcheck in `docker-compose.tools.yml` are digest pins. Bump those with the list below. Do not replace them with a floating tag.
The Tika and Ollama images are in `docker-compose.yml`.
Confirm the tag exists before writing it.

Base images named in `docker/Dockerfile.backend`, `docker/Dockerfile.web`, `docker/Dockerfile.lint`, and `docker/Dockerfile.docs`
(`python:3.12-slim`, `node:26-slim`, `node:26-bookworm`, `nginxinc/nginx-unprivileged:1.31-alpine`, `ghcr.io/astral-sh/uv`)
stay on those tags unless the request names them.
The docs image is `python:3.12-slim` plus `nginxinc/nginx-unprivileged:1.31-alpine`.
`docker/Dockerfile.docs` copies uv from `ghcr.io/astral-sh/uv:latest`.
Local wheel builds use `ghcr.io/astral-sh/uv:python3.12-bookworm-slim` (`app-build-cli-wheel`).
`publish-wheel.yml` and `publish-docs.yml` install uv with the setup-uv action. Bump that action SHA with the workflow list above.

The Playwright image in `docker-compose.test.yml` (`mcr.microsoft.com/playwright`) follows the `@playwright/test` version.
`tests/mock_openai/Dockerfile` and `tests/mock_ollama` use `python:3.12-slim`.
The test Compose file names the built images `aitos-mock-openai` and `aitos-mock-ollama`.
Bump that base image with the other `python:3.12-slim` tags.
The Compose pre-commit hook uses `docker:29.10.1-cli` in `scripts/pre-commit-compose-config.sh`.
Bump them together with `app-bump-versions`.
Do not bump one alone.

`docker-compose.tools.yml` pins these two images by digest. The tag is the comment above the service.
Update that comment, the `image:` digest, and this list together.
Resolve the tag's multi-arch index digest (`Docker-Content-Digest`).
This host has Apple `container` and opossum, not Docker. Pull the tag with `container image pull`, then confirm the digest against the registry.

- `hadolint/hadolint:v2.16.1` at `sha256:e34c5043282e5d76212d5aff8e0cf002fb9348d6ccf19bd487b4a4675a16ff6d`
- `koalaman/shellcheck:v0.12.0` at `sha256:58f379f5dc85dd049c9795f66706745f7cf9c8638f5149f4a5b87c0d42de4149`

`docker/Dockerfile.lint` pins `ca-certificates=20250419~deb12u2` and `git=1:2.39.5-0+deb12u3` so hadolint DL3008 stays quiet.
Re-resolve those versions when `node:26-bookworm` moves.
