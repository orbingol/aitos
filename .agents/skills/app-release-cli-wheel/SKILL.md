---
name: app-release-cli-wheel
description: >-
  Builds and smoke-tests the aitos wheel in containers and explains the GitHub Release flow.
  Use when building, testing, or releasing the CLI wheel.
---

# Release the CLI wheel

From the repository root.
Do not push tags, publish a GitHub release, or install the wheel on the host unless the user asks.
Do not run `aitos setup` on the host. The smoke test runs that command inside a container.

## Build

`SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0` is the version containers use when they cannot see git tags.

```bash
container run --rm -v "$PWD:/src" -w /src \
  -e SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 \
  ghcr.io/astral-sh/uv:python3.12-bookworm-slim \
  uv build --out-dir /src/dist
```

If that tag is missing, and the dev image `aitos-backend:dev` is already built, run the same build with `--entrypoint uv`:

```bash
container run --rm -v "$PWD:/src" -w /src \
  -e SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 \
  --entrypoint uv \
  aitos-backend:dev \
  build --out-dir /src/dist
```

The `wheel` job in `.github/workflows/tests-app.yml` runs `uv build` with the same pretend version, on `ubuntu-26.04`, after the setup-uv action.

## Smoke test

Run this in `python:3.12-slim` and in `python:3.15-slim`.
It installs the wheel inside the container.
It checks `aitos --version`, `aitos analyze --help`, and the bundled prompts file.
`import fastapi` must fail.
`aitos setup --check` must exit non-zero and mention Ollama.

```bash
container run --rm -v "$PWD/dist:/src/dist:ro" python:3.12-slim sh -s <<'EOF'
set -eu
pip install /src/dist/aitos-*.whl
aitos --version
aitos analyze --help
python -c "import importlib.resources as r; assert (r.files('aitos')/'prompts'/'cv-analyzer-default.yaml').is_file()"
if python -c "import fastapi" >/dev/null 2>&1; then
  echo "fastapi imported from the base install" >&2
  exit 1
fi
setup_status=0
setup_output="$(aitos setup --check 2>&1)" || setup_status=$?
if [ "$setup_status" -eq 0 ]; then
  echo "aitos setup --check exited 0" >&2
  exit 1
fi
case "$setup_output" in
  *Ollama*) ;;
  *)
    echo "aitos setup --check output did not mention Ollama" >&2
    exit 1
    ;;
esac
EOF
```

Repeat the same script with `python:3.15-slim` in place of `python:3.12-slim`.
The `wheel` job does these checks with `docker run` on those two images.

## Version

setuptools-scm reads the git tag. A tag `v1.2.3` becomes version `1.2.3`.
With no tag, the fallback in `pyproject.toml` is `1.0.0`.
Containers that cannot see `.git` set `SETUPTOOLS_SCM_PRETEND_VERSION`.
The wheel job and the local build use `0.0.0`.
`workflow_dispatch` on `.github/workflows/release.yml` sets that variable from the `version` input.

## Release

The user publishes a GitHub release. Do not publish one unless the user asks.
`.github/workflows/release.yml` runs on that published release, on `ubuntu-26.04`.
It checks out with `fetch-depth: 0`, installs uv with the setup-uv action, and runs `uv build`.
It writes `SHA256SUMS` in `dist` and uploads the files in `dist` (the wheel, the sdist, and `SHA256SUMS`).
`workflow_dispatch` takes a `version` input, builds the same artifacts, and does not upload.

## End-user install

End users install a release asset with `uv tool install <url>` or `pipx install <url>`.
The wheel URL shape is in the Install section of `README.md`.
The agent does not install the wheel on the host unless the user asks.

## Guardrails

- Never push tags unless the user asks.
- Never publish a GitHub release unless the user asks.
- Never install the wheel on the host unless the user asks.
- Never run `aitos setup` on the host.
