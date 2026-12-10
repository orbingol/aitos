"""Opt-in playbook for a real Ollama. Not collected unless pytest is given ``--live``.

Run it from the worktree after Ollama is up. The dev stack publishes Ollama
on the port in ``.env.worktree`` (``AITOS_OLLAMA_PORT``). Override that with
``AITOS_LIVE_OLLAMA_URL``. Pick a model with ``AITOS_LIVE_MODEL``; otherwise
the first installed model whose name does not contain ``cloud`` is used.
Nothing here is referenced from CI. A closed Ollama skips the cases.

    pytest --live tests/live -m live
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

import pytest

from tests._fixtures.texts import JOB_TEXT, RESUME_TEXT, write_text_pair
from tests.cli_subprocess.support import ROOT, CliUnavailable, Workspace, dev_project_name, resolve_mode

pytestmark = pytest.mark.live


def _worktree_port() -> str:
    path = ROOT / ".env.worktree"
    if not path.is_file():
        return "11434"
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("AITOS_OLLAMA_PORT="):
            return line.split("=", 1)[1].strip() or "11434"
    return "11434"


def _tags(url: str) -> list[str]:
    with urllib.request.urlopen(f"{url.rstrip('/')}/api/tags", timeout=5) as response:
        payload = json.load(response)
    names: list[str] = []
    for model in payload.get("models", []):
        name = model.get("name") if isinstance(model, dict) else None
        if isinstance(name, str) and name and "cloud" not in name:
            names.append(name)
    return names


def _reachable(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url.rstrip('/')}/api/tags", timeout=3) as response:
            return response.status == 200
    except (OSError, TimeoutError, urllib.error.URLError):
        return False


def _endpoints() -> tuple[str, str]:
    """Return the URL to probe and the URL the ``aitos`` process should call.

    Compose runs ``aitos`` on the dev project network, so the process uses
    ``http://ollama:11434``. The probe uses the published worktree port.
    ``AITOS_LIVE_OLLAMA_URL`` replaces the process URL. Binary mode uses one
    URL for both, because the test and ``aitos`` share a network namespace.
    """
    override = os.environ.get("AITOS_LIVE_OLLAMA_URL", "").strip().rstrip("/")
    if resolve_mode() == "compose":
        return f"http://127.0.0.1:{_worktree_port()}", override or "http://ollama:11434"
    url = override or f"http://127.0.0.1:{_worktree_port()}"
    return url, url


@pytest.fixture
def live_model(workspace: Workspace) -> tuple[Workspace, str, str]:
    """Skip unless a real, non-cloud Ollama model is installed."""
    _ = workspace
    try:
        resolve_mode()
    except CliUnavailable as exc:
        pytest.skip(str(exc))
    probe, command = _endpoints()
    if not _reachable(probe):
        pytest.skip(f"real Ollama did not answer {probe}/api/tags (dev project {dev_project_name()}). Start Ollama, or set AITOS_LIVE_OLLAMA_URL. This playbook is not part of CI.")
    requested = os.environ.get("AITOS_LIVE_MODEL", "").strip()
    if requested:
        return workspace, command, requested
    try:
        names = _tags(probe)
    except Exception as exc:
        pytest.skip(f"could not list Ollama models at {probe}: {exc}")
    if not names:
        pytest.skip(f"Ollama at {probe} has no local model. Set AITOS_LIVE_MODEL after pulling one.")
    return workspace, command, names[0]


def test_live_analyze(live_model: tuple[Workspace, str, str]) -> None:
    workspace, url, model = live_model
    resume, job = write_text_pair(workspace.root / "inputs")
    output = workspace.root / "out" / "live-report.txt"
    env = {"OLLAMA_URL": url, "TIKA_URL": "http://127.0.0.1:1", "OPENAI_COMPAT_URL": ""}

    result = workspace.run(
        ("analyze", str(resume), str(job), "--provider", "ollama", "--model", model, "--extractor", "local", "--output", str(output)),
        env=env,
        timeout=300,
        profile="dev",
    )

    assert result.returncode == 0, result.output
    assert "Output saved to:" in result.stdout
    assert output.stat().st_size > 0


def test_live_generate(live_model: tuple[Workspace, str, str]) -> None:
    workspace, url, model = live_model
    pairs = workspace.root / "inputs" / "pairs"
    pairs.mkdir(parents=True)
    (pairs / "cv1.txt").write_text(RESUME_TEXT, encoding="utf-8")
    (pairs / "job1.txt").write_text(JOB_TEXT, encoding="utf-8")
    target = workspace.root / "inputs" / "target-job.txt"
    target.write_text(JOB_TEXT, encoding="utf-8")
    output = workspace.root / "out" / "live-cv.txt"
    env = {"OLLAMA_URL": url, "TIKA_URL": "http://127.0.0.1:1", "OPENAI_COMPAT_URL": ""}

    result = workspace.run(
        ("generate", str(pairs), str(target), "--provider", "ollama", "--model", model, "--extractor", "local", "--output", str(output)),
        env=env,
        timeout=300,
        profile="dev",
    )

    assert result.returncode == 0, result.output
    assert "Loaded 1 CV+job pair(s)" in result.stdout
    assert output.stat().st_size > 0
