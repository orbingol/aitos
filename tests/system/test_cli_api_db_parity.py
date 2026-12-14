"""CLI serve + API analyze + DB: a report stored by the API is readable over HTTP.

The CLI analyze command prints a report and does not insert DB rows. Parity
here is: ``aitos db create`` and ``aitos serve`` against a shared home, an
analysis through the HTTP API (which persists CV, JD, and report), then list
and detail reads on ``/api/report``. A separate ``aitos analyze`` run against
the same fixtures and mocks must agree on the overall score.
"""

from __future__ import annotations

import pytest

from tests._fixtures.pdf import write_resume_pdf
from tests._fixtures.texts import JOB_TEXT, write_text_pair
from tests._helpers.http import ANALYZE, CV, JD, REPORT
from tests.cli_subprocess.support import ServiceStatus, Workspace
from tests.system.support import finish_serve, http_json, provider_env, start_serve

pytestmark = pytest.mark.system


def test_api_report_persists_under_shared_home(
    binary_mode: Workspace,
    mock_services: ServiceStatus,
) -> None:
    """Serve from a temp home, analyze via HTTP, and read the report back."""
    workspace = binary_mode
    env = provider_env(
        workspace,
        {
            "ollama_url": mock_services.ollama_url,
            "tika_url": mock_services.tika_url,
            "openai_url": mock_services.openai_url,
        },
    )
    inputs = workspace.root / "inputs" / "parity"
    resume = write_resume_pdf(inputs, name="resume.pdf", text="Ada Lovelace builds compilers")
    _ = resume
    api = start_serve(workspace, env=env, timeout_s=45)
    try:
        status, uploaded, text = http_json(
            api.base_url,
            "POST",
            CV,
            files={"file": ("resume.pdf", resume.read_bytes(), "application/pdf")},
        )
        assert status == 200, text
        assert isinstance(uploaded, dict)
        cv_id = uploaded["id"]

        status, created, text = http_json(
            api.base_url,
            "POST",
            JD,
            body={"title": "Software Engineer", "text": JOB_TEXT},
        )
        assert status == 200, text
        assert isinstance(created, dict)
        jd_id = created["id"]

        status, analyzed, text = http_json(
            api.base_url,
            "POST",
            ANALYZE,
            body={"cvId": cv_id, "jdId": jd_id, "model": "gemma3"},
        )
        assert status == 200, text
        assert isinstance(analyzed, dict)
        report_id = analyzed["reportId"]

        status, listed, text = http_json(api.base_url, "GET", REPORT)
        assert status == 200, text
        assert isinstance(listed, list)
        assert any(item.get("id") == report_id for item in listed)
        match = next(item for item in listed if item.get("id") == report_id)
        assert match.get("cvFilename") == "resume.pdf"
        assert match.get("jdTitle") == "Software Engineer"
        assert match.get("score") == 85
        assert match.get("provider") == "ollama"
        assert match.get("name") == "Report 1"

        status, detail, text = http_json(api.base_url, "GET", f"{REPORT}/{report_id}")
        assert status == 200, text
        assert isinstance(detail, dict)
        assert detail["id"] == report_id
        assert detail["name"] == "Report 1"
        assert detail["jsonReport"]["overall_score"] == 85
        assert "Parsing clarity" in detail["humanReport"]
        assert detail["resume"]["filename"] == "resume.pdf"
        assert detail["jobDescription"]["title"] == "Software Engineer"

        status, cv_detail, text = http_json(api.base_url, "GET", f"{CV}/{cv_id}")
        assert status == 200, text
        assert isinstance(cv_detail, dict)
        assert cv_detail["id"] == cv_id

        status, jd_detail, text = http_json(api.base_url, "GET", f"{JD}/{jd_id}")
        assert status == 200, text
        assert isinstance(jd_detail, dict)
        assert jd_detail["id"] == jd_id

        db_path = workspace.home / "data" / "aitos.db"
        assert db_path.is_file(), "shared AITOS_HOME database was not created"
    finally:
        finish_serve(api)


def test_cli_analyze_score_matches_api_report(
    binary_mode: Workspace,
    mock_services: ServiceStatus,
) -> None:
    """CLI analyze and API analyze agree on the mock overall score."""
    workspace = binary_mode
    env = provider_env(
        workspace,
        {
            "ollama_url": mock_services.ollama_url,
            "tika_url": mock_services.tika_url,
            "openai_url": mock_services.openai_url,
        },
    )
    inputs = workspace.root / "inputs" / "score-pair"
    resume, job = write_text_pair(inputs)
    cli_out = workspace.root / "out" / "cli-report.txt"

    cli = workspace.run(
        ["analyze", str(resume), str(job), "--provider", "ollama", "--output", str(cli_out)],
        env=env,
        timeout=120,
    )
    assert cli.returncode == 0, cli.output
    cli_body = cli_out.read_text(encoding="utf-8")
    assert "parsing_clarity_score" in cli_body
    assert "overall_score" in cli_body

    api = start_serve(workspace, env=env, timeout_s=45)
    try:
        status, uploaded, text = http_json(
            api.base_url,
            "POST",
            CV,
            files={"file": ("resume.txt", resume.read_bytes(), "text/plain")},
        )
        assert status == 200, text
        assert isinstance(uploaded, dict)

        status, created, text = http_json(
            api.base_url,
            "POST",
            JD,
            body={"title": "Software Engineer", "text": job.read_text(encoding="utf-8")},
        )
        assert status == 200, text
        assert isinstance(created, dict)

        status, analyzed, text = http_json(
            api.base_url,
            "POST",
            ANALYZE,
            body={
                "cvId": uploaded["id"],
                "jdId": created["id"],
                "model": "gemma3",
            },
        )
        assert status == 200, text
        assert isinstance(analyzed, dict)

        status, detail, text = http_json(api.base_url, "GET", f"{REPORT}/{analyzed['reportId']}")
        assert status == 200, text
        assert isinstance(detail, dict)
        assert detail["jsonReport"]["overall_score"] == 85
        assert '"overall_score": 85' in cli_body or '"overall_score":85' in cli_body.replace(" ", "")
    finally:
        finish_serve(api)
