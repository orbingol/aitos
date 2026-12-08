"""``analyze`` and ``generate`` through mock Ollama, mock OpenAI, and Tika."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests._fixtures.pdf import write_resume_pdf
from tests._fixtures.texts import JOB_TEXT, RESUME_TEXT, write_text_pair
from tests.cli_subprocess.support import ServiceStatus, Workspace

pytestmark = pytest.mark.cli_subprocess


def _provider_env(workspace: Workspace, services: ServiceStatus) -> dict[str, str]:
    return {
        "OLLAMA_URL": services.ollama_url,
        "TIKA_URL": services.tika_url,
        "OPENAI_COMPAT_URL": services.openai_url,
        "OPENAI_COMPAT_LABEL": "OpenAI-compatible",
        "OPENAI_COMPAT_REMOTE": "true",
        "OPENAI_COMPAT_API_KEY_FILE": workspace.seen(workspace.key_file),
        "LLM_TIMEOUT_S": "30",
        "TIKA_TIMEOUT_MS": "10000",
    }


def _pair(directory: Path, kind: str) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    if kind == "text":
        return write_text_pair(directory)
    resume = write_resume_pdf(directory, name="resume.pdf", text="Ada Lovelace builds compilers")
    job = write_resume_pdf(directory, name="job.pdf", text="Software engineer role")
    return resume, job


@pytest.mark.parametrize("kind", ["pdf", "text"])
@pytest.mark.parametrize("report", ["json", "text"])
@pytest.mark.parametrize("provider", ["ollama", "openai-compatible"])
def test_analyze_formats(workspace: Workspace, mock_services: ServiceStatus, kind: str, report: str, provider: str) -> None:
    resume, job = _pair(workspace.root / "inputs" / f"analyze-{kind}", kind)
    output = workspace.root / "out" / f"report-{kind}-{report}-{provider}.txt"
    args = ["analyze", str(resume), str(job), "--provider", provider, "--output", str(output)]
    if provider == "openai-compatible":
        args.extend(["--model", "mock-compat"])
    if report == "text":
        args.append("--text-only")

    result = workspace.run(args, env=_provider_env(workspace, mock_services), timeout=120)

    assert result.returncode == 0, result.output
    assert "Output saved to:" in result.stdout
    body = output.read_text(encoding="utf-8")
    assert "Parsing clarity" in body
    if report == "json":
        assert "parsing_clarity_score" in body
        assert "parsing_clarity_score" in result.stdout
    else:
        assert "parsing_clarity_score" not in body
        assert "parsing_clarity_score" not in result.stdout
    if kind == "pdf":
        assert "Resume extractor: tika" in result.stdout
        assert "Job description extractor: tika" in result.stdout
    else:
        assert "Resume extractor: text" in result.stdout
        assert "Job description extractor: text" in result.stdout


@pytest.mark.parametrize("kind", ["pdf", "text"])
@pytest.mark.parametrize("provider", ["ollama", "openai-compatible"])
def test_generate_formats(workspace: Workspace, mock_services: ServiceStatus, kind: str, provider: str) -> None:
    pairs = workspace.root / "inputs" / f"generate-{kind}"
    pairs.mkdir(parents=True)
    if kind == "pdf":
        write_resume_pdf(pairs, name="cv1.pdf", text="Example CV for Ada Lovelace")
        write_resume_pdf(pairs, name="job1.pdf", text="Example job")
        target = write_resume_pdf(workspace.root / "inputs", name=f"target-{kind}.pdf", text="Target role")
    else:
        (pairs / "cv1.txt").write_text(RESUME_TEXT, encoding="utf-8")
        (pairs / "job1.txt").write_text(JOB_TEXT, encoding="utf-8")
        write_text_pair(workspace.root / "inputs" / f"target-{kind}")
        target = workspace.root / "inputs" / f"target-{kind}" / "job.txt"
    output = workspace.root / "out" / f"cv-{kind}-{provider}.txt"
    args = ["generate", str(pairs), str(target), "--provider", provider, "--output", str(output)]
    if provider == "openai-compatible":
        args.extend(["--model", "mock-compat"])

    result = workspace.run(args, env=_provider_env(workspace, mock_services), timeout=120)

    assert result.returncode == 0, result.output
    assert "Loaded 1 CV+job pair(s)" in result.stdout
    assert "Output saved to:" in result.stdout
    body = output.read_text(encoding="utf-8")
    assert "overall_score" in body
    assert body.endswith("\n")
