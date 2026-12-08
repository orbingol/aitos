"""``aitos setup --check`` with a reachable mock stack and with closed ports."""

from __future__ import annotations

import pytest

from tests.cli_subprocess.support import ServiceStatus, Workspace

pytestmark = pytest.mark.cli_subprocess


def _key_env(workspace: Workspace, *, ollama: str, tika: str, openai: str) -> dict[str, str]:
    return {
        "OLLAMA_URL": ollama,
        "TIKA_URL": tika,
        "OPENAI_COMPAT_URL": openai,
        "OPENAI_COMPAT_LABEL": "OpenAI-compatible",
        "OPENAI_COMPAT_REMOTE": "true",
        "OPENAI_COMPAT_API_KEY_FILE": workspace.seen(workspace.key_file),
        "LLM_TIMEOUT_S": "5",
        "TIKA_TIMEOUT_MS": "2000",
    }


def test_setup_check_unreachable_exits_1_and_writes_nothing(workspace: Workspace) -> None:
    env_file = workspace.home / "config" / "aitos.env"
    env = _key_env(workspace, ollama="http://127.0.0.1:1", tika="http://127.0.0.1:1", openai="http://127.0.0.1:1")

    result = workspace.run(("setup", "--check"), env=env, timeout=60)

    assert result.returncode == 1, result.output
    assert "Ollama is not reachable" in result.stdout
    assert "Tika is not reachable" in result.stdout
    assert "Provider openai-compatible" in result.stdout
    assert "not reachable" in result.stdout
    assert workspace.seen(workspace.key_file) in result.stdout
    assert env_file.exists() is False


def test_setup_check_healthy_services(workspace: Workspace, mock_services: ServiceStatus) -> None:
    env = _key_env(
        workspace,
        ollama=mock_services.ollama_url,
        tika=mock_services.tika_url,
        openai=mock_services.openai_url,
    )
    env_file = workspace.home / "config" / "aitos.env"
    workspace.write_user_env(env)
    before = env_file.read_text(encoding="utf-8")

    result = workspace.run(("setup", "--check"), env=env, timeout=90)

    assert result.returncode == 0, result.output
    assert f"Ollama is reachable at {mock_services.ollama_url}." in result.stdout
    assert f"Tika is reachable at {mock_services.tika_url}." in result.stdout
    assert "Provider ollama (Ollama): reachable." in result.stdout
    assert "Provider openai-compatible (OpenAI-compatible): reachable." in result.stdout
    assert env_file.read_text(encoding="utf-8") == before
