---
name: app-run-linter
description: >-
  Runs pre-commit, ruff (including the D docstring rules), doc8, frontend ESLint, svelte-check, actionlint, and zizmor.
  Use when linting, formatting, checking reStructuredText, or checking GitHub workflows.
---

# Lint and format

From the repository root. Leave uv, pre-commit, Node, and npm off the host.

## Pre-commit

The `lint` service is behind the `tools` profile in `docker-compose.tools.yml`.
`scripts/container.sh` appends that file when `COMPOSE_PROFILES` contains `tools`, so a normal `up` does not start it.

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint
```

In a linked worktree, `scripts/container.sh` appends `docker-compose.worktree-lint.yml` after `docker-compose.tools.yml`.
That file mounts the git common dir into `lint` at the same absolute path, so pre-commit can run git.
`docker-compose.worktree.yml` mounts the same directory into `backend` and `cli`.
The main checkout does not add that file.
Run `scripts/worktree.sh init` first. Without `.env.worktree`, `scripts/container.sh` exits before lint starts.

That runs every hook in `.pre-commit-config.yaml`: whitespace, newlines, YAML, TOML, CRLF, tabs,
markdownlint, doc8, ruff (including `D`), zizmor, the frontend ESLint hook, and hadolint plus shellcheck.
The Compose hook resolves the compose files with `docker:29.10.1-cli`.
The lint image has no Docker CLI, so that hook skips there. GitHub Actions runs it.
The hadolint and shellcheck hook also skips in that image, because it has no container CLI.
GitHub Actions fails that hook when the CLI is missing.
Hooks may modify the working tree. Run it a second time to confirm it is clean.

The ruff hook `rev` matches the `ruff` version in `uv.lock`. `app-bump-versions` updates both together.

The frontend ESLint hook covers `.js`, `.ts`, and `.svelte`, and installs dependencies with `npm ci`.

## Dockerfiles and shell scripts

`docker-compose.tools.yml` runs hadolint and shellcheck behind the `tools` profile.
The images are pinned by digest. The tag is a comment on the service:
`hadolint/hadolint:v2.16.1` and `koalaman/shellcheck:v0.12.0`.
`tool-bump-versions` bumps those digests.

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm hadolint
```

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm shellcheck
```

hadolint reads `.hadolint.yaml`. The failure threshold is warning.
Every ignore belongs in that file with a reason.
shellcheck stays on its default severity. The service passes `-P SCRIPTDIR -x` so a `source=`
directive resolves next to the script.

`scripts/pre-commit-docker-lint.sh` is the local hook. It passes the changed files through
`scripts/container.sh`. hadolint checks `docker/Dockerfile.backend`, `docker/Dockerfile.docs`,
`docker/Dockerfile.lint`, and `docker/Dockerfile.web`.
shellcheck checks `docker/backend/docker-entrypoint.sh` and `scripts/*.sh`.

## Backend ruff

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm backend uv run ruff check src tests migrations
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm backend uv run ruff format src tests migrations
```

`pyproject.toml` excludes `src/aitos/api/schemas/generated.py`.
Ruff selects `D` with the Google convention (`[tool.ruff.lint.pydocstyle] convention = "google"`).
`D107` is ignored because `__init__` arguments live on the class docstring.
`tests/**` and `src/aitos/migrations/**` ignore `D`.

## reStructuredText

doc8 checks `docs/aitos/**/*.rst` with `--max-line-length 180`.
The pre-commit hook runs it. The same limit is `[tool.doc8]` in `pyproject.toml`.
The page rules are in `app-build-docs`.

## Frontend

`--no-deps` avoids starting the backend chain.
The frontend image has to be built first.

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps frontend npm run lint
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps frontend npm run check
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps frontend npm run format:check
```

`npm run lint` runs ESLint with `--max-warnings 0`.
`npm run check` runs `svelte-kit sync` and `svelte-check`.
`npm run format:check` runs Prettier.

## Workflows

```bash
docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint:1.7.12
```

Use a pinned `rhysd/actionlint` tag. opossum cannot run that one-off image; use Docker or Apple `container` for this check.
Workflow files are `.github/workflows/tests-app.yml`, `.github/workflows/build-package.yml`,
`.github/workflows/tests-wheel.yml`, `.github/workflows/pre-commit.yml`,
`.github/workflows/build-docs.yml`, `.github/workflows/publish-wheel.yml`,
`.github/workflows/publish-docs.yml`, and `.github/workflows/zizmor.yml`.

## zizmor

The pre-commit hooks run zizmor offline. One fails on medium severity and medium confidence or higher.
The other uses the pedantic persona and reads `.github/workflows/publish-wheel.yml` and `.github/workflows/publish-docs.yml`.
`.github/zizmor.yml` requires a commit SHA for every action.
`.github/workflows/zizmor.yml` runs the online audits and uploads SARIF to the Security tab. It does not fail on findings.
A pull request from a fork cannot upload, because that token has no `security-events: write`.
`build-package.yml` calls `tests-wheel.yml` with `./`. actionlint 1.7.12 rejects `$/`, so that call ignores `self-repository`.

Keep the zizmor-pre-commit `rev`, the `version:` input in `zizmor.yml`, and the image tag below on the same zizmor release.

```bash
docker run --rm -v "$PWD:/repo" -w /repo ghcr.io/zizmorcore/zizmor:1.33.1 --offline .
```

```bash
docker run --rm -v "$PWD:/repo" -w /repo ghcr.io/zizmorcore/zizmor:1.33.1 \
  --offline --persona pedantic \
  .github/workflows/publish-wheel.yml .github/workflows/publish-docs.yml
```

Pass `GH_TOKEN` for the online audits. Do not print the token.

```bash
docker run --rm -e GH_TOKEN -v "$PWD:/repo" -w /repo ghcr.io/zizmorcore/zizmor:1.33.1 .
```
