"""Start ``aitos serve``, poll ``/health``, and stop it with SIGTERM."""

from __future__ import annotations

import pytest

from tests.cli_subprocess.support import Workspace, run_serve

pytestmark = pytest.mark.cli_subprocess


def test_serve_answers_health_then_stops_on_sigterm(workspace: Workspace) -> None:
    env = {
        "OLLAMA_URL": "http://127.0.0.1:1",
        "TIKA_URL": "http://127.0.0.1:1",
        "OPENAI_COMPAT_URL": "http://127.0.0.1:1",
        "OPENAI_COMPAT_API_KEY_FILE": workspace.seen(workspace.key_file),
        "LLM_TIMEOUT_S": "2",
        "TIKA_TIMEOUT_MS": "500",
    }

    result = run_serve(workspace, env=env, timeout=45)

    assert result.returncode in {0, -15, 143}, result.output
    assert '"database": true' in result.stdout or '"database":true' in result.stdout
    assert "signaled SIGTERM" in result.stdout
