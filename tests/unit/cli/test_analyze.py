"""Analyzer command cases ported from the bash CLI runner."""

import re
import shutil
import zipfile
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path

import pytest
import respx
from pypdf import PdfWriter
from typer.testing import CliRunner

from aitos.cli.app import _write_output, app
from aitos.gateways.tika import TikaClient
from aitos.services.errors import AitosError
from tests._fixtures.pdf import build_resume_pdf
from tests._fixtures.texts import write_text_pair

pytestmark = pytest.mark.unit

_RUNNER = CliRunner()
_MODEL_RESPONSE = """\
{"status": "success"}

- Parsing clarity: High - The resume is well-structured.
- Keyword & skills match: Strong match for Python and Docker.
- Formatting risks: None detected.
- Improvement suggestions: Add more metrics.
- Suggested company questions: What is the team size?
Generated CV output body.
"""
_UNSUPPORTED = "Unsupported file type: unsupported. Enable Tika or upload PDF/DOCX."
_SETTINGS_ENV = (
    "BACKEND_PORT",
    "DATABASE_URL",
    "UPLOADS_DIR",
    "TIKA_ENABLE",
    "TIKA_URL",
    "TIKA_TIMEOUT_MS",
    "OLLAMA_URL",
    "OLLAMA_MLX",
    "OPENAI_COMPAT_URL",
    "OPENAI_COMPAT_LABEL",
    "OPENAI_COMPAT_REMOTE",
    "OPENAI_COMPAT_API_KEY_FILE",
    "LLM_TIMEOUT_S",
    "AITOS_PROMPTS_DIR",
    "PROMPTS_DIR",
    "OPENAPI_PATH",
    "SWAGGER_UI_VERSION",
)


class ScriptedOllama:
    """Stand-in whose generate returns one string or raises one error."""

    def __init__(self, result: str | Exception) -> None:
        self._result = result
        self.generated: list[tuple[str, str]] = []

    async def generate(self, model: str, prompt: str) -> str:
        self.generated.append((model, prompt))
        if isinstance(self._result, Exception):
            raise self._result
        return self._result

    async def aclose(self) -> None:
        return None


class OfflineTika:
    """Tika stand-in that is down, so auto mode uses the local reader."""

    def __init__(self, base_url: str, timeout_ms: int) -> None:
        self.base_url = base_url
        self.timeout_ms = timeout_ms
        self.extracts = 0

    async def healthy(self) -> bool:
        return False

    async def extract_text(self, data: bytes) -> str:
        self.extracts += 1
        raise AssertionError("Tika should not be called")

    async def aclose(self) -> None:
        return None


class _HealthyTika(OfflineTika):
    """Tika stand-in that is up and records extraction calls."""

    async def healthy(self) -> bool:
        return True

    async def extract_text(self, data: bytes) -> str:
        self.extracts += 1
        return "from tika"


@dataclass
class CliHarness:
    """Isolated workspace plus the fakes the command was given."""

    work: Path
    resume: Path
    job: Path
    ollama: ScriptedOllama
    ollama_urls: list[str]
    tika_clients: list[OfflineTika]


def _analyzer_yaml(model: str) -> str:
    return f'last_update: "2026-01-25T12:00:00Z"\nmodel: {model}\ntag: latest\nprompt: |\n  TEST PROMPT\n  Resume: {{{{RESUME}}}}\n  JD: {{{{JD}}}}\n'


def _write_docx(path: Path, text: str) -> None:
    document = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body>
</w:document>"""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    relationships = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", relationships)
        archive.writestr("word/document.xml", document)


def _write_blank_pdf(path: Path) -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    with path.open("wb") as handle:
        writer.write(handle)


def _run(*args: str):
    return _RUNNER.invoke(app, list(args))


def _plain(text: str) -> str:
    """Drop ANSI color so help assertions see the flag names."""

    return re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)


@pytest.fixture
def cli_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> CliHarness:
    work = tmp_path / "work"
    work.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("AITOS_HOME", str(tmp_path / "aitos-home"))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    for name in _SETTINGS_ENV:
        monkeypatch.delenv(name, raising=False)
    ollama = ScriptedOllama(_MODEL_RESPONSE)
    ollama_urls: list[str] = []
    tika_clients: list[OfflineTika] = []

    def ollama_factory(base_url: str) -> ScriptedOllama:
        ollama_urls.append(base_url)
        return ollama

    def tika_factory(base_url: str, timeout_ms: int) -> OfflineTika:
        client = OfflineTika(base_url, timeout_ms)
        tika_clients.append(client)
        return client

    monkeypatch.setattr("aitos.cli.app.build_ollama", ollama_factory)
    monkeypatch.setattr("aitos.cli.app.build_tika_client", tika_factory)
    resume, job = write_text_pair(tmp_path / "inputs")
    return CliHarness(work, resume, job, ollama, ollama_urls, tika_clients)


def test_01_analyzer_default_prompt(cli_env: CliHarness) -> None:
    result = _run("analyze", str(cli_env.resume), str(cli_env.job))

    assert result.exit_code == 0
    assert "status" in result.stdout
    assert "Parsing clarity" in result.stdout
    assert "Resume extractor: text" in result.stdout
    assert "Job description extractor: text" in result.stdout
    assert cli_env.ollama.generated[0][0] == "gemma4:31b"
    assert "John Doe" in cli_env.ollama.generated[0][1]
    assert "Docker" in cli_env.ollama.generated[0][1]
    assert cli_env.ollama_urls == ["http://localhost:11434"]
    assert cli_env.tika_clients[0].base_url == "http://localhost:9998"
    assert cli_env.tika_clients[0].extracts == 0


def test_02_analyzer_text_only_custom_prompt(cli_env: CliHarness, monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = cli_env.work / "prompts"
    prompts.mkdir()
    (prompts / "test-model.yaml").write_text(_analyzer_yaml("test-model"), encoding="utf-8")
    monkeypatch.setenv("AITOS_PROMPTS_DIR", str(prompts))

    result = _run("analyze", "--text-only", "--prompt", "test-model.yaml", str(cli_env.resume), str(cli_env.job))

    assert result.exit_code == 0
    assert "Parsing clarity" in result.output
    assert "status" not in result.output
    assert cli_env.ollama.generated[0][0] == "test-model:latest"


def test_03_analyzer_absolute_prompt_path(cli_env: CliHarness) -> None:
    prompt = cli_env.work / "test-model.yaml"
    prompt.write_text(_analyzer_yaml("test-model"), encoding="utf-8")

    result = _run("analyze", "--prompt", str(prompt), str(cli_env.resume), str(cli_env.job))

    assert result.exit_code == 0
    assert "status" in result.stdout
    assert cli_env.ollama.generated[0][0] == "test-model:latest"


def test_03a_analyzer_packaged_prompt_directory(cli_env: CliHarness, monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = cli_env.work / "packaged-prompts"
    prompts.mkdir()
    (prompts / "packaged-analyzer.yaml").write_text(_analyzer_yaml("test-model"), encoding="utf-8")
    monkeypatch.setenv("AITOS_PROMPTS_DIR", str(prompts))

    result = _run("analyze", "--prompt", "packaged-analyzer.yaml", str(cli_env.resume), str(cli_env.job))

    assert result.exit_code == 0
    assert "status" in result.stdout
    assert cli_env.ollama.generated[0][0] == "test-model:latest"


def test_03b_analyzer_job_description_pdf(cli_env: CliHarness) -> None:
    job = cli_env.work / "job.pdf"
    job.write_bytes(build_resume_pdf())

    result = _run("analyze", str(cli_env.resume), str(job))

    assert result.exit_code == 0
    assert "status" in result.stdout
    assert "Job description extractor: local" in result.stdout
    assert cli_env.tika_clients[0].extracts == 0


def test_03c_analyzer_job_description_docx(cli_env: CliHarness) -> None:
    job = cli_env.work / "job.docx"
    _write_docx(job, "Docx job")

    result = _run("analyze", str(cli_env.resume), str(job))

    assert result.exit_code == 0
    assert "status" in result.stdout
    assert "Job description extractor: local" in result.stdout
    assert "Docx job" in cli_env.ollama.generated[0][1]


def test_03d_analyzer_job_description_pdf_with_poppler(
    cli_env: CliHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    job = cli_env.work / "job.pdf"
    job.write_bytes(build_resume_pdf())
    clients: list[_HealthyTika] = []

    def factory(base_url: str, timeout_ms: int) -> _HealthyTika:
        client = _HealthyTika(base_url, timeout_ms)
        clients.append(client)
        return client

    monkeypatch.setattr("aitos.cli.app.build_tika_client", factory)

    poppler = _run("analyze", "--poppler", str(cli_env.resume), str(job))
    both = _run("analyze", "--extractor", "tika", "--poppler", str(cli_env.resume), str(job))

    assert poppler.exit_code == 0
    assert "status" in poppler.stdout
    assert "Job description extractor: local" in poppler.stdout
    assert both.exit_code == 0
    assert "Job description extractor: local" in both.stdout
    assert [client.extracts for client in clients] == [0, 0]


def test_04_analyzer_ollama_failure(cli_env: CliHarness, monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = cli_env.work / "prompts"
    prompts.mkdir()
    (prompts / "fail-model.yaml").write_text(_analyzer_yaml("fail-model"), encoding="utf-8")
    monkeypatch.setenv("AITOS_PROMPTS_DIR", str(prompts))
    monkeypatch.setattr(
        "aitos.cli.app.build_ollama",
        lambda base_url: ScriptedOllama(RuntimeError("simulated failure")),
    )

    result = _run("analyze", "--prompt", "fail-model.yaml", str(cli_env.resume), str(cli_env.job))

    assert result.exit_code == 1
    assert result.stderr.strip() == "simulated failure"


def test_05_analyzer_missing_prompt_value() -> None:
    result = _run("analyze", "--prompt")

    assert result.exit_code == 2
    assert result.stderr


def test_06_analyzer_unknown_option(cli_env: CliHarness) -> None:
    result = _run("analyze", "--bogus", str(cli_env.resume), str(cli_env.job))

    assert result.exit_code == 2
    assert result.stderr


def test_07_analyzer_missing_args() -> None:
    result = _run("analyze")

    assert result.exit_code == 2
    assert "Usage" in result.stderr


def test_07a_analyzer_help() -> None:
    result = _run("analyze", "--help")

    help_text = _plain(result.stdout)
    assert result.exit_code == 0
    assert "Usage" in help_text
    assert "--text-only" in help_text
    assert "--output" in help_text
    assert "{resume}" in help_text
    assert "{job}" in help_text


def test_07b_analyzer_version() -> None:
    result = _run("--version")

    assert result.exit_code == 0
    assert version("aitos") in result.stdout


def test_08_analyzer_missing_resume(cli_env: CliHarness) -> None:
    missing = cli_env.work / "missing-resume.txt"

    result = _run("analyze", str(missing), str(cli_env.job))

    assert result.exit_code == 1
    assert "Resume file not found" in result.stderr


def test_09_analyzer_missing_job_description(cli_env: CliHarness) -> None:
    missing = cli_env.work / "missing-job.txt"

    result = _run("analyze", str(cli_env.resume), str(missing))

    assert result.exit_code == 1
    assert "Job description file not found" in result.stderr


def test_10_analyzer_unsupported_format(cli_env: CliHarness) -> None:
    resume = cli_env.work / "resume.unsupported"
    shutil.copy(cli_env.resume, resume)

    result = _run("analyze", str(resume), str(cli_env.job))

    assert result.exit_code == 1
    assert result.stderr.strip() == f"Unsupported file format: {_UNSUPPORTED}"


def test_10b_analyzer_unsupported_job_description_format(cli_env: CliHarness) -> None:
    job = cli_env.work / "target.unsupported"
    shutil.copy(cli_env.job, job)

    result = _run("analyze", str(cli_env.resume), str(job))

    assert result.exit_code == 1
    assert result.stderr.strip() == f"Unsupported job description file format: {_UNSUPPORTED}"


def test_11_analyzer_empty_text_input(cli_env: CliHarness) -> None:
    empty = cli_env.work / "empty.txt"
    empty.write_text("", encoding="utf-8")

    result = _run("analyze", str(empty), str(cli_env.job))

    assert result.exit_code == 1
    assert result.stderr.strip() == "Extraction failed: Resulting file is empty"


def test_11b_analyzer_empty_extracted_job_description(cli_env: CliHarness) -> None:
    job = cli_env.work / "job_empty.pdf"
    _write_blank_pdf(job)

    result = _run("analyze", str(cli_env.resume), str(job))

    assert result.exit_code == 1
    assert result.stderr.strip() == "Job description extraction failed: Resulting file is empty"


def test_11d_analyzer_failed_resume_pdf_extraction(cli_env: CliHarness) -> None:
    resume = cli_env.work / "resume_extract_fail.pdf"
    resume.write_bytes(b"not a pdf")

    result = _run("analyze", str(resume), str(cli_env.job))

    assert result.exit_code == 1
    assert result.stderr.strip() == "Extraction failed: PDF extraction failed"


def test_11c_analyzer_failed_job_description_pdf_extraction(cli_env: CliHarness) -> None:
    job = cli_env.work / "job_extract_fail.pdf"
    job.write_bytes(b"not a pdf")

    result = _run("analyze", str(cli_env.resume), str(job))

    assert result.exit_code == 1
    assert result.stderr.strip() == "Job description extraction failed: PDF extraction failed"


def test_12_analyzer_prompt_file_not_found(cli_env: CliHarness) -> None:
    result = _run("analyze", "--prompt", "does-not-exist.yaml", str(cli_env.resume), str(cli_env.job))

    assert result.exit_code == 1
    assert "Prompt file not found" in result.stderr


def test_13_analyzer_prompt_missing_model(cli_env: CliHarness, monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = cli_env.work / "prompts"
    prompts.mkdir()
    (prompts / "invalid-analyzer-model.yaml").write_text("prompt: |\n  Missing model field.\n", encoding="utf-8")
    monkeypatch.setenv("AITOS_PROMPTS_DIR", str(prompts))

    result = _run("analyze", "--prompt", "invalid-analyzer-model.yaml", str(cli_env.resume), str(cli_env.job))

    assert result.exit_code == 1
    assert "Prompt file must define a model" in result.stderr


def test_14_analyzer_writes_the_report_in_the_working_directory(cli_env: CliHarness) -> None:
    inputs = cli_env.resume.parent
    before = {path.name for path in inputs.iterdir()}

    result = _run("analyze", str(cli_env.resume), str(cli_env.job))

    reports = list(cli_env.work.glob("ats_report_*.txt"))
    assert result.exit_code == 0
    assert {path.name for path in inputs.iterdir()} == before
    assert list(inputs.glob(f"{cli_env.resume.name}_*.txt")) == []
    assert len(reports) == 1
    assert "status" in reports[0].read_text(encoding="utf-8")
    assert f"Output saved to: {reports[0]}" in result.stdout


def test_14c_analyzer_reports_a_write_failure(cli_env: CliHarness) -> None:
    destination = cli_env.work / "missing-dir" / "score.txt"

    result = _run("analyze", "--output", str(destination), str(cli_env.resume), str(cli_env.job))

    assert result.exit_code == 1
    assert f"Could not write {destination}" in result.stderr
    assert destination.exists() is False


def test_write_output_adds_a_missing_newline(tmp_path: Path) -> None:
    destination = tmp_path / "report.txt"

    _write_output(destination, "plain")
    assert destination.read_text(encoding="utf-8") == "plain\n"

    _write_output(destination, "plain\n")
    assert destination.read_text(encoding="utf-8") == "plain\n"

    with pytest.raises(AitosError, match="Could not write"):
        _write_output(tmp_path / "missing" / "report.txt", "plain")


def test_analyze_tolerates_clients_without_aclose(cli_env: CliHarness, monkeypatch: pytest.MonkeyPatch) -> None:
    class BareGateway:
        def __init__(self) -> None:
            self.generated: list[tuple[str, str]] = []

        async def generate(self, model: str, prompt: str) -> str:
            self.generated.append((model, prompt))
            return _MODEL_RESPONSE

    class BareTika:
        def __init__(self, base_url: str, timeout_ms: int) -> None:
            self.base_url = base_url
            self.timeout_ms = timeout_ms

        async def healthy(self) -> bool:
            return False

        async def extract_text(self, _data: bytes) -> str:
            raise AssertionError("Tika should not be called")

    gateway = BareGateway()
    monkeypatch.setattr("aitos.cli.app.build_ollama", lambda _base_url: gateway)
    monkeypatch.setattr("aitos.cli.app.build_tika_client", BareTika)

    result = _run("analyze", str(cli_env.resume), str(cli_env.job))

    assert result.exit_code == 0
    assert gateway.generated
    assert "status" in result.stdout


def test_14b_analyzer_output_flag_replaces_the_default_path(cli_env: CliHarness) -> None:
    destination = cli_env.work / "score.txt"

    result = _run("analyze", "--output", str(destination), "--text-only", str(cli_env.resume), str(cli_env.job))

    assert result.exit_code == 0
    assert destination.is_file()
    assert "Parsing clarity" in destination.read_text(encoding="utf-8")
    assert "status" not in destination.read_text(encoding="utf-8")
    assert list(cli_env.work.glob("ats_report_*.txt")) == []
    assert f"Output saved to: {destination}" in result.stdout


def test_15_analyzer_pdf_extraction(cli_env: CliHarness, monkeypatch: pytest.MonkeyPatch) -> None:
    resume = cli_env.work / "resume.pdf"
    resume.write_bytes(build_resume_pdf())
    prompts = cli_env.work / "prompts"
    prompts.mkdir()
    (prompts / "test-model.yaml").write_text(_analyzer_yaml("test-model"), encoding="utf-8")
    monkeypatch.setenv("AITOS_PROMPTS_DIR", str(prompts))

    result = _run("analyze", "--text-only", "--prompt", "test-model.yaml", str(resume), str(cli_env.job))

    assert result.exit_code == 0
    assert "Parsing clarity" in result.output
    assert "status" not in result.output
    assert "Resume extractor: local" in result.stdout
    assert "Resume" in cli_env.ollama.generated[0][1]


def test_model_override_replaces_the_prompt_model(cli_env: CliHarness) -> None:
    bare = _run("analyze", "--model", "custom", str(cli_env.resume), str(cli_env.job))
    tagged = _run("analyze", "--model", "custom:tag", str(cli_env.resume), str(cli_env.job))

    assert bare.exit_code == 0
    assert tagged.exit_code == 0
    assert [call[0] for call in cli_env.ollama.generated] == ["custom:latest", "custom:tag"]


def test_service_urls_use_the_environment_until_flags_override(
    cli_env: CliHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TIKA_URL", "http://env.example/tika")
    monkeypatch.setenv("OLLAMA_URL", "http://env.example/ollama")
    from_env = _run("analyze", str(cli_env.resume), str(cli_env.job))
    flagged = _run(
        "analyze",
        "--tika-url",
        "http://flag.example/tika",
        "--ollama-url",
        "http://flag.example/ollama",
        str(cli_env.resume),
        str(cli_env.job),
    )

    assert from_env.exit_code == 0
    assert flagged.exit_code == 0
    assert cli_env.ollama_urls == ["http://env.example/ollama", "http://flag.example/ollama"]
    assert [client.base_url for client in cli_env.tika_clients] == [
        "http://env.example/tika",
        "http://flag.example/tika",
    ]


def test_tika_extractor_posts_the_file(cli_env: CliHarness, monkeypatch: pytest.MonkeyPatch) -> None:
    resume = cli_env.work / "resume.pdf"
    resume.write_bytes(build_resume_pdf())
    monkeypatch.setattr(
        "aitos.cli.app.build_tika_client",
        lambda base_url, timeout_ms: TikaClient(base_url, timeout_ms),
    )
    monkeypatch.setenv("TIKA_TIMEOUT_MS", "1000")

    with respx.mock() as mock:
        put = mock.put("http://tika.test/tika").respond(200, text="Tika resume text")
        result = _run(
            "analyze",
            "--extractor",
            "tika",
            "--tika-url",
            "http://tika.test",
            str(resume),
            str(cli_env.job),
        )

    assert result.exit_code == 0
    assert put.called
    assert "Resume extractor: tika" in result.stdout
    assert "Tika resume text" in cli_env.ollama.generated[0][1]
