---
name: app-build-cli-wheel
description: >-
  Builds the aitos wheel and sdist locally in a container, checks the wheel's files, license, and metadata and the sdist's files
  against the source tree, and smoke-tests the installed CLI on Python 3.12 and 3.15. Use when building the wheel locally,
  checking what the wheel or sdist contains, editing MANIFEST.in, or testing the CLI from a built wheel.
  Publishing stays in `.github/workflows/publish-wheel.yml`.
---

# Build and check the CLI wheel

From the repository root. Every step runs in a container.
Do not install the wheel or run `aitos setup` on the host.

The commands use Apple `container`. With Docker, replace `container run` with `docker run`; the flags are the same.

## What the wheel holds

The wheel ships only the `aitos` package from `src/aitos` and its `dist-info`:

- every module under `src/aitos`, including `api`, `db`, `app.py`, and `migrations/`, which the `[server]` extra uses for `aitos serve` and `aitos db`
- the prompt templates in `src/aitos/prompts/*.yaml` (package data)
- `src/aitos/contracts/openapi.yaml`, the same document as `contracts/openapi.yaml`
- `dist-info/licenses/LICENSE`, plus `License-Expression: MIT` and `License-File: LICENSE` in `METADATA`
- the `aitos = aitos.cli.app:main` console script in `entry_points.txt`
- `README.project.md` as the long description

It must not hold `tests/`, `docs/`, `apps/`, `scripts/`, `docker/`, `.examples/`, `__pycache__`, or `.pyc` files.
The repository directories `contracts/` and `migrations/` stay out of the wheel. The packaged copies live under `aitos/`.
`aitos serve` reads the packaged contract when `OPENAPI_PATH`, `./openapi.yaml`, and the checkout copy are all absent.

## What the sdist holds

The sdist is the Python package's source, so anyone who rebuilds it can also run its unit tests.
`MANIFEST.in` lists what goes in: `src/` (including the migrations and the contract), `tests/`, `contracts/openapi.yaml`, `alembic.ini`, `uv.lock`,
`pyproject.toml`, `LICENSE`, `README.md`, and `README.project.md`. setuptools adds `PKG-INFO`, `setup.cfg`, and `MANIFEST.in`.
It prunes `apps/`, `docs/`, `docker/`, `scripts/`, `.agents/`, `.github/`, `.examples/`, the Compose files, and the root dotfiles.

The prune lines matter in `.github/workflows/publish-wheel.yml`, where git is available and setuptools-scm adds every tracked file.
Without them the release sdist is the whole repository, frontend included.
The uv image has no git, so a local build relies on the `include` and `graft` lines instead. Both paths give the same file list.

## Build

`SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0` sets the version, because the container cannot always read the git tags.
The command removes old `aitos-*` files in `dist/` first, so the checks never pick up a stale wheel.

```bash
container run --rm -v "$PWD:/src" -w /src \
  -e SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 \
  ghcr.io/astral-sh/uv:python3.12-bookworm-slim \
  sh -c 'rm -f dist/aitos-* && uv build --out-dir dist'
```

The output is `dist/aitos-0.0.0-py3-none-any.whl` and `dist/aitos-0.0.0.tar.gz`. `dist/` is git-ignored.
`uv build` builds the sdist first and the wheel from it, the same way `.github/workflows/publish-wheel.yml` does.

To build with the release version, pass the latest tag without the `v`:
`-e SETUPTOOLS_SCM_PRETEND_VERSION="$(git describe --tags --abbrev=0 | sed 's/^v//')"`.

If the uv image tag is missing and `aitos-backend:dev` is built, use `--entrypoint sh aitos-backend:dev -c '...'` with the same `sh -c` body.

## Check the contents

[`scripts/check_wheel.py`](scripts/check_wheel.py) compares the wheel with the source tree. It uses the standard library only.

```bash
container run --rm -v "$PWD:/src:ro" -w /src python:3.12-slim \
  python .agents/skills/app-build-cli-wheel/scripts/check_wheel.py dist/aitos-0.0.0-py3-none-any.whl
```

It checks:

- the wheel tag is `py3-none-any`, and the only top-level entries are `aitos/` and `aitos-<version>.dist-info/`
- no file comes from the excluded directories above, and there are no bytecode files
- every `.py` file under `src/aitos` and every `src/aitos/prompts/*.yaml` is in the wheel, and nothing else is under `aitos/`
- `METADATA`, `WHEEL`, `RECORD`, and `entry_points.txt` exist, and `RECORD` lists every file
- `dist-info/licenses/LICENSE` matches `LICENSE` byte for byte
- `METADATA` matches `pyproject.toml`: name, version, `Requires-Python`, `License-Expression`, `License-File`, `Provides-Extra`,
  every base `Requires-Dist`, every `[server]` `Requires-Dist` with its `extra == "server"` marker, and the readme text

It prints one line on success. On failure it lists every problem and exits 1.
It reports file problems first and checks the metadata only when the files are correct.

[`scripts/check_sdist.py`](scripts/check_sdist.py) checks the sdist the same way:

```bash
container run --rm -v "$PWD:/src:ro" -w /src python:3.12-slim \
  python .agents/skills/app-build-cli-wheel/scripts/check_sdist.py dist/aitos-0.0.0.tar.gz
```

It fails when a top-level entry is outside the list in "What the sdist holds", when bytecode is present,
or when a file under `src/aitos` or `tests`, or `contracts/openapi.yaml`, `alembic.ini`, `LICENSE`, `README.project.md`, or `PKG-INFO` is missing.

To confirm the bundled tests run, extract the sdist in the uv image and run the unit tests there:

```bash
container run --rm -v "$PWD/dist:/dist:ro" \
  -e AITOS_SKIP_TIKA_WAIT=1 -e UV_PROJECT_ENVIRONMENT=/tmp/venv -e SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 \
  ghcr.io/astral-sh/uv:python3.12-bookworm-slim \
  sh -c 'cd /tmp && tar xzf /dist/aitos-0.0.0.tar.gz && cd aitos-0.0.0 &&
    uv run --frozen --extra server --no-group docs pytest -m "not integration" -p no:cacheprovider -q'
```

## Smoke test

[`scripts/smoke_test.sh`](scripts/smoke_test.sh) installs the wheel in a clean image without Ollama, Tika, or the `[server]` extra.
Run it on each supported Python:

```bash
for image in python:3.12-slim python:3.13-slim python:3.14-slim python:3.15-slim; do
  container run --rm -v "$PWD/dist:/dist:ro" \
    -v "$PWD/.agents/skills/app-build-cli-wheel/scripts/smoke_test.sh:/smoke_test.sh:ro" \
    "$image" sh /smoke_test.sh || break
done
```

It checks:

- `/dist` holds exactly one wheel, it installs, and `pip check` finds no broken requirements
- `aitos --version` and `python -m aitos.cli --version` work
- `--help` works for `analyze`, `generate`, `setup`, `serve`, and `db` (`check`, `create`, and `upgrade`)
- the installed metadata says `License-Expression: MIT`, and the installed `LICENSE` file has the MIT text
- every packaged prompt loads as a YAML mapping through `importlib.resources`
- the CLI, service, gateway, and utility modules import without loading FastAPI, SQLAlchemy, Alembic, Starlette, or uvicorn
- `import fastapi` fails
- `aitos serve` exits 1 and points to `aitos[server]`
- `aitos setup --check` exits non-zero and mentions Ollama

It ends with `smoke test passed`. `build-package.yml` builds one wheel, and the `test` job in `.github/workflows/tests-wheel.yml`
installs that wheel and runs a shorter form of these checks on Python 3.12, 3.13, 3.14, and 3.15.
The `cli-subprocess` job in that workflow installs the same wheel with the `[server]` extra and runs
`pytest tests/cli_subprocess -m cli_subprocess` on Python 3.12 and 3.15 only. Those tests call the
installed `aitos` binary (`AITOS_CLI_SUBPROCESS=binary`) against mock Ollama, mock OpenAI, and Tika
from `docker-compose.test.yml`. `tests/live` is an opt-in real-Ollama playbook (`pytest --live`) and
is not part of this job.

Locally, the same suite uses the `cli` service (profile `tools`) when `aitos` is not on `PATH`.
Start the mock stack, then run pytest inside the backend container on that project's network so
`aitos` is on `PATH` and the service hostnames resolve. `AITOS_CLI_SUBPROCESS=compose` forces the
`cli` service from the host instead. Service cases skip when the mock stack is not answering.
`config`, `db`, unreachable `setup --check`, and `serve` still run against a temporary `AITOS_HOME`.

```bash
export COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml:docker-compose.test.yml
export COMPOSE_PROJECT_NAME="aitos-test${AITOS_WORKTREE:+-$AITOS_WORKTREE}"
mkdir -p .secrets
umask 077
printf '%s\n' "aitos-cli-placeholder" > .secrets/ci_openai_compat_api_key
scripts/container.sh up tika ollama mock-openai
scripts/container.sh run --rm --no-deps -e AITOS_SKIP_TIKA_WAIT=1 backend \
  uv run pytest tests/cli_subprocess -m cli_subprocess -q
```

`.secrets/` is gitignored. `docker-compose.test.yml` names that key file so Compose can parse the project. The suite's own provider key is a different file under the temporary home.

Coverage of those child processes stays off unless `AITOS_CLI_COVERAGE=1`. That writes a config
with `parallel = true` (the same switch as `coverage run --parallel-mode`) and sets
`COVERAGE_PROCESS_START`. Data files land in `artifacts/cli-coverage/`. Combine them afterwards.
This does not change the unit-test `fail_under`.

```bash
AITOS_CLI_COVERAGE=1 coverage run --parallel-mode -m pytest tests/cli_subprocess -m cli_subprocess
coverage combine --data-file=.coverage artifacts/cli-coverage
coverage report
```

The `coverage` package has to be installed in the same environment as the `aitos` process.

[`scripts/smoke_test_server.sh`](scripts/smoke_test_server.sh) installs the same wheel with the `[server]` extra on `python:3.12-slim`.
It checks that `aitos db check` reports a missing database without creating the file, that `aitos db create` creates the schema,
and that `aitos serve` answers `/health` with the database up and serves the packaged OpenAPI document.

```bash
container run --rm -v "$PWD/dist:/dist:ro" \
  -v "$PWD/.agents/skills/app-build-cli-wheel/scripts/smoke_test_server.sh:/smoke_test_server.sh:ro" \
  python:3.12-slim sh /smoke_test_server.sh
```

## When a check fails

- A module or prompt is missing: check `[tool.setuptools.packages.find]` and `[tool.setuptools.package-data]` in `pyproject.toml`.
  A new non-Python file under `src/aitos` needs a `package-data` pattern.
  The checker expects the `.py` files, `prompts/*.yaml`, `contracts/*.yaml`, and the migration files, so extend `source_files` in `check_wheel.py` when that changes.
- An excluded directory shows up in the wheel: something under `src/` imports or packages it. Move it out of `src/aitos`.
- The sdist has an unexpected top-level entry: add a `prune` or `exclude` line to `MANIFEST.in`.
  When the new entry belongs in the sdist, add it to `MANIFEST.in` and to `ALLOWED_TOP_LEVEL` in `check_sdist.py`.
- The sdist is missing a file: add an `include` or `graft` line to `MANIFEST.in`. A local build has no git, so it relies on those lines.
- `License-Expression` or `License-File` is wrong: check `license` and `license-files` in `pyproject.toml`.
- `Requires-Dist` differs: rebuild after editing `pyproject.toml`. A stale `src/aitos.egg-info` does not change the result, because the build regenerates it.
- The server stack loads from a CLI module: find the import, and run `tests/unit/test_import_boundaries.py` from `app-run-tests`.

Report the failing line and the suggested fix to the user.

## Guardrails

- Never install the wheel on the host unless the user asks.
- Never run `aitos setup` on the host.
- Do not push tags or publish a release. `.github/workflows/publish-wheel.yml` uploads the wheel and the sdist
  after a GitHub release is published. A package index publish belongs in that workflow.
