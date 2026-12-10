"""Invoke the aitos CLI in-process or as a subprocess."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

from typer.testing import CliRunner, Result

from aitos.cli.app import app

_RUNNER = CliRunner()


def invoke(*args: str, env: Mapping[str, str] | None = None) -> Result:
    """Run the Typer app in-process and return the CliRunner result."""
    return _RUNNER.invoke(app, list(args), env=None if env is None else dict(env))


def run_subprocess(
    args: Sequence[str],
    *,
    home: Path,
    data: Path,
    env: Mapping[str, str] | None = None,
    check: bool = False,
    cwd: Path | None = None,
    timeout: float | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run the ``aitos`` executable with an isolated home and data directory.

    ``home`` is ``AITOS_HOME``. ``data`` is ``AITOS_CLI_DATA``. Provider keys
    in ``env`` are passed through and must not be logged by the caller.
    ``cwd`` defaults to the caller's working directory. ``timeout`` is
    forwarded to ``subprocess.run``.
    """
    merged = os.environ.copy()
    merged["AITOS_HOME"] = str(home)
    merged["AITOS_CLI_DATA"] = str(data)
    if env is not None:
        merged.update(env)
    return subprocess.run(
        ["aitos", *args],
        check=check,
        capture_output=True,
        text=True,
        cwd=None if cwd is None else str(cwd),
        env=merged,
        timeout=timeout,
    )
