#!/bin/sh
# Install the aitos wheel from /dist and run the CLI without Ollama, Tika, or the server extra.
# Run it inside a clean Python image. It must never run on the host.
set -eu

fail() {
  echo "smoke test: $*" >&2
  exit 1
}

set -- /dist/aitos-*.whl
[ "$#" -eq 1 ] && [ -f "$1" ] || fail "expected exactly one wheel in /dist, found: $*"
wheel="$1"

python --version
pip install --quiet --disable-pip-version-check --root-user-action=ignore "$wheel"
pip check

aitos --version
python -m aitos.cli --version
for command in analyze generate setup serve; do
  aitos "$command" --help >/dev/null || fail "aitos $command --help failed"
done
aitos config --help >/dev/null || fail "aitos config --help failed"
aitos config show --help >/dev/null || fail "aitos config show --help failed"
aitos db --help >/dev/null || fail "aitos db --help failed"
for command in check create upgrade; do
  aitos db "$command" --help >/dev/null || fail "aitos db $command --help failed"
done

python - <<'PY'
import importlib
import importlib.metadata as metadata
import importlib.resources as resources
import sys

import yaml

meta = metadata.metadata("aitos")
assert meta["License-Expression"] == "MIT", meta["License-Expression"]
licenses = [path for path in metadata.files("aitos") if path.name == "LICENSE"]
assert licenses, "LICENSE is not installed"
assert "Permission is hereby granted" in licenses[0].read_text(), "LICENSE text is wrong"

prompts = [entry for entry in (resources.files("aitos") / "prompts").iterdir() if entry.name.endswith(".yaml")]
assert prompts, "no packaged prompts"
for prompt in prompts:
    assert isinstance(yaml.safe_load(prompt.read_text(encoding="utf-8")), dict), prompt.name

cli_modules = [
    "aitos.cli.app",
    "aitos.cli.paths",
    "aitos.cli.settings",
    "aitos.cli.setup",
    "aitos.config",
    "aitos.gateways.ollama",
    "aitos.gateways.tika",
    "aitos.services.analyzer",
    "aitos.services.builder",
    "aitos.services.catalog",
    "aitos.services.errors",
    "aitos.services.extractor",
    "aitos.services.parser",
    "aitos.services.prompts",
    "aitos.utilities.json_extract",
    "aitos.utilities.text",
    "aitos.utilities.yaml_io",
]
for name in cli_modules:
    importlib.import_module(name)
loaded = [name for name in ("fastapi", "sqlalchemy", "alembic", "starlette", "uvicorn") if name in sys.modules]
assert not loaded, f"the CLI modules loaded the server stack: {loaded}"
print(f"license, {len(prompts)} prompts, and {len(cli_modules)} CLI modules OK")
PY

if python -c "import fastapi" >/dev/null 2>&1; then
  fail "fastapi imported from the base install"
fi

serve_status=0
serve_output="$(aitos serve 2>&1)" || serve_status=$?
[ "$serve_status" -eq 1 ] || fail "aitos serve exited $serve_status without the server extra, expected 1"
case "$serve_output" in
  *"aitos[server]"*) ;;
  *) fail "aitos serve did not point to aitos[server]: $serve_output" ;;
esac

setup_status=0
setup_output="$(aitos setup --check 2>&1)" || setup_status=$?
[ "$setup_status" -ne 0 ] || fail "aitos setup --check exited 0 with no Ollama"
case "$setup_output" in
  *Ollama*) ;;
  *) fail "aitos setup --check did not mention Ollama: $setup_output" ;;
esac

echo "smoke test passed"
