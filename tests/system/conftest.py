"""Fixtures for the system tier (CLI, API, and database)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from tests.cli_subprocess.support import ROOT, CliUnavailable, ServiceStatus, Workspace, resolve_mode, service_status

_PLACEHOLDER = "compose-file-placeholder\n"


@pytest.fixture(scope="session", autouse=True)
def compose_placeholder_secret():
    """Create the test-stack secret file when Compose mode may start services.

    ``docker-compose.test.yml`` names ``.secrets/ci_openai_compat_api_key``.
    Compose refuses to parse that file when the path is missing.
    """
    try:
        mode = resolve_mode()
    except CliUnavailable:
        yield
        return
    if mode != "compose":
        yield
        return
    path = ROOT / ".secrets" / "ci_openai_compat_api_key"
    created = False
    if not path.exists():
        path.parent.mkdir(mode=0o700, exist_ok=True)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(_PLACEHOLDER)
        created = True
    yield
    if created:
        path.unlink(missing_ok=True)


@pytest.fixture(scope="session")
def services(compose_placeholder_secret: None) -> ServiceStatus:
    """Probe the mock stack once. An absent stack skips the service cases."""
    _ = compose_placeholder_secret
    try:
        return service_status()
    except CliUnavailable as exc:
        return ServiceStatus(False, str(exc), "", "", "")


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Workspace:
    """Isolated ``AITOS_HOME`` and ``AITOS_CLI_DATA`` for one test."""
    monkeypatch.chdir(tmp_path)
    try:
        return Workspace.create(tmp_path)
    except CliUnavailable as exc:
        pytest.skip(str(exc))


@pytest.fixture
def mock_services(services: ServiceStatus) -> ServiceStatus:
    """Skip when mock Ollama, mock OpenAI, or Tika is not answering."""
    if not services.ready:
        pytest.skip(services.reason)
    return services


@pytest.fixture
def binary_mode(workspace: Workspace) -> Workspace:
    """Skip when ``aitos`` is not on PATH (system serve needs binary mode)."""
    if workspace.mode != "binary":
        pytest.skip("system tests that start aitos serve require binary mode (aitos on PATH)")
    return workspace


@pytest.fixture
def smoke_base_url() -> str:
    """Base URL for the production smoke stack, or skip when unset."""
    url = os.environ.get("AITOS_SMOKE_BASE_URL", "").strip().rstrip("/")
    if not url:
        pytest.skip(
            "AITOS_SMOKE_BASE_URL is unset; scripts/run-tests.sh sets it for the system suite"
        )
    return url
