"""Service and gateway imports stay off the API and database stacks."""

import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SRC = _REPO_ROOT / "src"

# Plan 4 adds aitos.cli.app.
SERVICE_MODULES = (
    "aitos.services.analyzer",
    "aitos.services.builder",
    "aitos.services.extractor",
    "aitos.services.prompts",
    "aitos.services.errors",
    "aitos.services.providers",
    "aitos.gateways",
    "aitos.gateways.ollama",
    "aitos.gateways.tika",
    "aitos.cli.app",
)

_SERVER_STACK = ("fastapi", "sqlalchemy", "alembic", "starlette")


def _probe() -> str:
    """Import SERVICE_MODULES in a clean interpreter and report server libraries."""
    return f"""
import importlib
import sys

modules = {SERVICE_MODULES!r}
forbidden = {_SERVER_STACK!r}
src = {str(_SRC)!r}

try:
    importlib.import_module("aitos")
except ModuleNotFoundError as exc:
    if exc.name != "aitos":
        raise
    sys.path.insert(0, src)

introduced = {{}}
for name in modules:
    importlib.import_module(name)
    for library in forbidden:
        if library in sys.modules and library not in introduced:
            introduced[library] = name

if introduced:
    details = ", ".join(f"{{library}} via {{importer}}" for library, importer in introduced.items())
    raise SystemExit("forbidden modules loaded: " + details)
"""


def test_service_modules_do_not_import_the_server_stack() -> None:
    completed = subprocess.run(
        [sys.executable, "-c", _probe()],
        check=False,
        capture_output=True,
        cwd=_REPO_ROOT,
        text=True,
    )
    message = completed.stderr or completed.stdout or f"probe exited {completed.returncode}"
    assert completed.returncode == 0, message
