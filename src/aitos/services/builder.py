"""Collect example CV and job pairs and ask Ollama for a tailored CV."""

from dataclasses import dataclass
from pathlib import Path

from aitos.gateways.ollama import OllamaClient
from aitos.services.errors import InputFileError, OllamaError
from aitos.services.extractor import ExtractorService
from aitos.services.prompts import PromptTemplate

# The bash builder scans job1..job999 and stops at the first missing job.
_MAX_INDEX = 999
_JOB_EXTENSIONS = ("txt", "pdf", "docx")
_CV_EXTENSIONS = ("pdf", "docx", "txt")


@dataclass(frozen=True)
class ExamplePair:
    """One example CV and the job description it was written for."""

    index: int
    cv: Path
    job: Path


def collect_pairs(data_dir: Path) -> tuple[list[ExamplePair], list[str]]:
    """Find numbered ``cvN`` and ``jobN`` files under ``data_dir``.

    Job extensions are tried as txt, pdf, then docx. CV extensions are tried
    as pdf, docx, then txt. Scanning stops at the first missing ``jobN``.
    A job with no CV is skipped and recorded in the warning list. Indexes stay
    on the file number, so a skipped ``job1`` leaves the next pair at index 2.

    Raises ``InputFileError`` when ``data_dir`` is not a directory. The message
    contains ``Data directory not found``. An empty pair list is returned when
    nothing matched, warnings included; ``CvBuilder.build`` reports
    ``No cv+job pairs found`` for that case.
    """

    if not data_dir.is_dir():
        raise InputFileError(f"Data directory not found: {data_dir}")

    pairs: list[ExamplePair] = []
    warnings: list[str] = []
    for index in range(1, _MAX_INDEX + 1):
        job = _first_file(data_dir, f"job{index}", _JOB_EXTENSIONS)
        if job is None:
            break
        cv = _first_file(data_dir, f"cv{index}", _CV_EXTENSIONS)
        if cv is None:
            warnings.append(f"{job.name} found but no matching cv{index}.pdf/docx/txt — skipping")
            continue
        pairs.append(ExamplePair(index=index, cv=cv, job=job))
    return pairs, warnings


class CvBuilder:
    """Extract the example files, fill the builder prompt, and ask Ollama for a CV."""

    def __init__(self, extractor: ExtractorService, ollama: OllamaClient) -> None:
        self._extractor = extractor
        self._ollama = ollama

    async def build(
        self,
        pairs: list[ExamplePair],
        target_job: Path,
        story: Path | None,
        template: PromptTemplate,
        model: str,
    ) -> str:
        """Return the CV text produced by ``model``.

        Each pair, the target job, and a provided story are extracted, then
        ``template`` is rendered with ``EXAMPLES``, ``TARGET_JD``, and ``STORY``.
        ``story`` may be ``None``; that leaves ``STORY`` empty. Trailing newlines
        are removed from extracted text, matching the bash script's command
        substitution, before the text is placed in the prompt.

        ``EXAMPLES`` uses the bash block: ``=== EXAMPLE i ===``, ``-- CV i --``,
        and ``-- JOB i --``. ``i`` is ``ExamplePair.index``.

        Raises ``InputFileError`` when the story path is missing
        (``Story file not found``), the target job is missing
        (``Target job description file not found``), or ``pairs`` is empty
        (``No cv+job pairs found``). Raises ``OllamaError`` when generation
        fails or the model returns nothing.
        """

        if story is not None and not story.is_file():
            raise InputFileError(f"Story file not found: {story}")
        if not target_job.is_file():
            raise InputFileError(f"Target job description file not found: {target_job}")
        if not pairs:
            raise InputFileError("No cv+job pairs found")

        prompt = template.render(
            EXAMPLES=await self._examples(pairs),
            TARGET_JD=await self._extract(target_job),
            STORY="" if story is None else await self._extract(story),
        )
        return await self._generate(model, prompt)

    async def _examples(self, pairs: list[ExamplePair]) -> str:
        sections: list[tuple[int, str, str]] = []
        for pair in pairs:
            cv_text = await self._extract(pair.cv)
            job_text = await self._extract(pair.job)
            sections.append((pair.index, cv_text, job_text))
        return _render_examples(sections)

    async def _extract(self, path: Path) -> str:
        text = await self._extractor.extract(path, path.name)
        return text.rstrip("\n")

    async def _generate(self, model: str, prompt: str) -> str:
        try:
            text = await self._ollama.generate(model, prompt)
        except OllamaError:
            raise
        except Exception as exc:
            detail = str(exc).strip()
            raise OllamaError(detail or "Ollama generation failed") from exc
        if not text.strip():
            raise OllamaError("Ollama returned nothing")
        return text


def _first_file(directory: Path, stem: str, extensions: tuple[str, ...]) -> Path | None:
    for extension in extensions:
        candidate = directory / f"{stem}.{extension}"
        if candidate.is_file():
            return candidate
    return None


def _render_examples(sections: list[tuple[int, str, str]]) -> str:
    blocks: list[str] = []
    for index, cv_text, job_text in sections:
        blocks.append(
            f"\n=== EXAMPLE {index} ===\n\n"
            f"-- CV {index} --\n"
            f"{cv_text}\n\n"
            f"-- JOB {index} --\n"
            f"{job_text}\n\n"
        )
    return "".join(blocks)
