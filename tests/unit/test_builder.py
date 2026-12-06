"""CV builder pair collection and prompt rendering."""

from pathlib import Path

import pytest
import respx

from aitos.gateways.tika import TikaClient
from aitos.services.builder import CvBuilder, ExamplePair, collect_pairs
from aitos.services.errors import InputFileError, OllamaError
from aitos.services.extractor import ExtractorService
from aitos.services.prompts import PromptTemplate
from tests.fakes import FakeOllamaGateway

pytestmark = pytest.mark.unit

_TEMPLATE = "{{EXAMPLES}}|{{STORY}}|{{TARGET_JD}}"


def _extractor() -> ExtractorService:
    return ExtractorService(TikaClient("http://tika.test", 1000), "local")


def _template(text: str = _TEMPLATE) -> PromptTemplate:
    return PromptTemplate(path=Path("cv-builder.yaml"), model="gemma4", text=text)


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


class _ScriptedOllama:
    """Test double that returns one string or raises one error."""

    def __init__(self, result: str | Exception) -> None:
        self._result = result

    async def generate(self, model: str, prompt: str) -> str:
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def test_collection_stops_at_the_first_missing_job(tmp_path: Path) -> None:
    _write(tmp_path / "cv1.txt", "c1")
    _write(tmp_path / "job1.txt", "j1")
    _write(tmp_path / "cv2.txt", "c2")
    _write(tmp_path / "cv3.txt", "c3")
    _write(tmp_path / "job3.pdf", "j3")

    pairs, warnings = collect_pairs(tmp_path)

    assert warnings == []
    assert pairs == [ExamplePair(index=1, cv=tmp_path / "cv1.txt", job=tmp_path / "job1.txt")]


def test_job_without_a_cv_is_skipped_with_a_warning(tmp_path: Path) -> None:
    _write(tmp_path / "job1.pdf", "j1")
    _write(tmp_path / "cv2.docx", "c2")
    _write(tmp_path / "job2.txt", "j2")

    pairs, warnings = collect_pairs(tmp_path)

    assert pairs == [ExamplePair(index=2, cv=tmp_path / "cv2.docx", job=tmp_path / "job2.txt")]
    assert warnings == ["job1.pdf found but no matching cv1.pdf/docx/txt — skipping"]


def test_extension_priority(tmp_path: Path) -> None:
    for extension in ("txt", "pdf", "docx"):
        _write(tmp_path / f"job1.{extension}", extension)
        _write(tmp_path / f"cv1.{extension}", extension)
    _write(tmp_path / "job2.docx", "only docx")
    _write(tmp_path / "cv2.txt", "only txt")

    pairs, warnings = collect_pairs(tmp_path)

    assert warnings == []
    assert pairs == [
        ExamplePair(index=1, cv=tmp_path / "cv1.pdf", job=tmp_path / "job1.txt"),
        ExamplePair(index=2, cv=tmp_path / "cv2.txt", job=tmp_path / "job2.docx"),
    ]


@pytest.mark.parametrize("kind", ["missing", "file"])
def test_data_directory_must_exist(tmp_path: Path, kind: str) -> None:
    path = tmp_path / "data"
    if kind == "file":
        _write(path, "not a directory")

    with pytest.raises(InputFileError, match="Data directory not found") as caught:
        collect_pairs(path)

    assert str(caught.value) == f"Data directory not found: {path}"


@pytest.mark.asyncio
async def test_examples_use_the_bash_format(tmp_path: Path) -> None:
    first_cv = _write(tmp_path / "cv-a.txt", "First CV\n")
    first_job = _write(tmp_path / "job-a.txt", "First job\n\n")
    second_cv = _write(tmp_path / "cv-b.txt", "Second CV")
    second_job = _write(tmp_path / "job-b.txt", "Line A\n\nLine B\n")
    target = _write(tmp_path / "target.txt", "Target\n")
    pairs = [
        ExamplePair(index=2, cv=first_cv, job=first_job),
        ExamplePair(index=4, cv=second_cv, job=second_job),
    ]
    expected = (
        "\n=== EXAMPLE 2 ===\n\n"
        "-- CV 2 --\n"
        "First CV\n\n"
        "-- JOB 2 --\n"
        "First job\n\n"
        "\n=== EXAMPLE 4 ===\n\n"
        "-- CV 4 --\n"
        "Second CV\n\n"
        "-- JOB 4 --\n"
        "Line A\n\n"
        "Line B\n\n"
    )
    gateway = FakeOllamaGateway()

    with respx.mock():
        await CvBuilder(_extractor(), gateway).build(pairs, target, None, _template("{{EXAMPLES}}"), "gemma4:31b")

    assert gateway.generated == [("gemma4:31b", expected)]


@pytest.mark.asyncio
async def test_story_is_optional(tmp_path: Path) -> None:
    cv_path = _write(tmp_path / "cv1.txt", "Ada Lovelace\n")
    job_path = _write(tmp_path / "job1.txt", "Mathematician\n")
    target = _write(tmp_path / "target.txt", "Staff engineer\n")
    pairs = [ExamplePair(index=1, cv=cv_path, job=job_path)]
    gateway = FakeOllamaGateway()
    examples = "\n=== EXAMPLE 1 ===\n\n-- CV 1 --\nAda Lovelace\n\n-- JOB 1 --\nMathematician\n\n"

    with respx.mock():
        result = await CvBuilder(_extractor(), gateway).build(pairs, target, None, _template(), "writer:test")

    assert gateway.generated == [("writer:test", f"{examples}||Staff engineer")]
    assert "parsing_clarity_score" in result
    assert "Built the engine" not in gateway.generated[0][1]


@pytest.mark.asyncio
async def test_rendered_prompt_reaches_the_fake_ollama(tmp_path: Path) -> None:
    cv_path = _write(tmp_path / "cv1.txt", "Ada Lovelace\n")
    job_path = _write(tmp_path / "job1.txt", "Mathematician\n")
    target = _write(tmp_path / "target.txt", "Staff engineer\n")
    story = _write(tmp_path / "story.txt", "Built the engine.\n")
    pairs = [ExamplePair(index=1, cv=cv_path, job=job_path)]
    template = _template()
    examples = "\n=== EXAMPLE 1 ===\n\n-- CV 1 --\nAda Lovelace\n\n-- JOB 1 --\nMathematician\n\n"
    expected = template.render(EXAMPLES=examples, TARGET_JD="Staff engineer", STORY="Built the engine.")
    gateway = FakeOllamaGateway()

    with respx.mock():
        result = await CvBuilder(_extractor(), gateway).build(pairs, target, story, template, "writer:test")

    assert template.full_model == "gemma4:latest"
    assert gateway.generated == [("writer:test", expected)]
    assert "{{" not in gateway.generated[0][1]
    assert "parsing_clarity_score" in result


@pytest.mark.asyncio
async def test_missing_target_job(tmp_path: Path) -> None:
    pair = ExamplePair(
        index=1,
        cv=_write(tmp_path / "cv1.txt", "cv\n"),
        job=_write(tmp_path / "job1.txt", "job\n"),
    )
    missing = tmp_path / "missing-target.txt"
    gateway = FakeOllamaGateway()

    with pytest.raises(InputFileError, match="Target job description file not found") as caught:
        await CvBuilder(_extractor(), gateway).build([pair], missing, None, _template(), "gemma4:31b")

    assert str(caught.value) == f"Target job description file not found: {missing}"
    assert gateway.generated == []


@pytest.mark.asyncio
async def test_missing_story_file(tmp_path: Path) -> None:
    pair = ExamplePair(
        index=1,
        cv=_write(tmp_path / "cv1.txt", "cv\n"),
        job=_write(tmp_path / "job1.txt", "job\n"),
    )
    target = _write(tmp_path / "target.txt", "Target\n")
    missing = tmp_path / "missing-story.txt"
    gateway = FakeOllamaGateway()

    with pytest.raises(InputFileError, match="Story file not found") as caught:
        await CvBuilder(_extractor(), gateway).build([pair], target, missing, _template(), "gemma4:31b")

    assert str(caught.value) == f"Story file not found: {missing}"
    assert gateway.generated == []


@pytest.mark.asyncio
async def test_no_cv_job_pairs(tmp_path: Path) -> None:
    data = tmp_path / "empty"
    data.mkdir()
    target = _write(tmp_path / "target.txt", "Target\n")
    pairs, warnings = collect_pairs(data)
    gateway = FakeOllamaGateway()

    assert pairs == []
    assert warnings == []
    with pytest.raises(InputFileError, match=r"No cv\+job pairs found") as caught:
        await CvBuilder(_extractor(), gateway).build(pairs, target, None, _template(), "gemma4:31b")

    assert str(caught.value) == "No cv+job pairs found"
    assert gateway.generated == []


@pytest.mark.asyncio
async def test_ollama_failure_and_empty_response_raise(tmp_path: Path) -> None:
    pair = ExamplePair(
        index=1,
        cv=_write(tmp_path / "cv1.txt", "cv\n"),
        job=_write(tmp_path / "job1.txt", "job\n"),
    )
    target = _write(tmp_path / "target.txt", "Target\n")
    template = _template("{{EXAMPLES}}")

    with (
        respx.mock(),
        pytest.raises(OllamaError, match="Failed to run Ollama model: down"),
    ):
        await CvBuilder(_extractor(), _ScriptedOllama(RuntimeError("Failed to run Ollama model: down"))).build(
            [pair],
            target,
            None,
            template,
            "gemma4:31b",
        )

    with respx.mock(), pytest.raises(OllamaError, match="Ollama returned nothing"):
        await CvBuilder(_extractor(), _ScriptedOllama(" \n")).build([pair], target, None, template, "gemma4:31b")

    with respx.mock(), pytest.raises(OllamaError, match="already reported"):
        await CvBuilder(_extractor(), _ScriptedOllama(OllamaError("already reported"))).build(
            [pair],
            target,
            None,
            template,
            "gemma4:31b",
        )
