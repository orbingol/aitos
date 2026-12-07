"""Collect example CV and job pairs and ask a model for a tailored CV.

``aitos generate`` calls this module. Numbered ``cvN`` and ``jobN`` files are
extracted, the builder prompt is filled, and the selected provider returns the
new CV text. The Ollama client from the constructor is used unless ``build``
is given another client.
"""

from dataclasses import dataclass
from pathlib import Path

from aitos.gateways.llm import LLMProvider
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
    """One example CV and the job description it was written for.

    Args:
        index: Number taken from the ``cvN`` and ``jobN`` file names.
        cv: Example CV file.
        job: Job description paired with that CV.
    """

    index: int
    cv: Path
    job: Path


def collect_pairs(data_dir: Path) -> tuple[list[ExamplePair], list[str]]:
    """Find numbered ``cvN`` and ``jobN`` files under ``data_dir``.

    Job extensions are tried as txt, pdf, then docx. CV extensions are tried
    as pdf, docx, then txt. Scanning stops at the first missing ``jobN``.
    A job with no CV is skipped and recorded in the warning list. Indexes stay
    on the file number, so a skipped ``job1`` leaves the next pair at index 2.

    Args:
        data_dir: Directory that holds the numbered example files.

    Returns:
        The pairs and the warning lines. An empty pair list is returned when
        nothing matched, warnings included; ``CvBuilder.build`` reports
        ``No cv+job pairs found`` for that case.

    Raises:
        InputFileError: ``data_dir`` is not a directory. The message contains
            ``Data directory not found``.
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
    """Extract the example files, fill the builder prompt, and ask a model for a CV.

    Args:
        extractor: Reader for each example, the target job, and the story.
        ollama: Client that generates the CV text when ``build`` is given no
            other client.
    """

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
        *,
        client: LLMProvider | None = None,
    ) -> str:
        """Return the CV text produced by ``model``.

        Each pair, the target job, and a provided story are extracted, then
        ``template`` is rendered with ``EXAMPLES``, ``TARGET_JD``, and ``STORY``.
        ``story`` may be ``None``; that leaves ``STORY`` empty. Trailing newlines
        are removed from extracted text, matching the bash script's command
        substitution, before the text is placed in the prompt.

        ``EXAMPLES`` uses the bash block: ``=== EXAMPLE i ===``, ``-- CV i --``,
        and ``-- JOB i --``. ``i`` is ``ExamplePair.index``.

        Args:
            pairs: Numbered CV and job examples. An empty list is rejected.
            target_job: Job description the new CV should answer.
            story: Optional background narrative. ``None`` leaves ``STORY``
                empty.
            template: Builder prompt. It is rendered with ``EXAMPLES``,
                ``TARGET_JD``, and ``STORY``.
            model: Model id passed to generation.
            client: Provider that generates the CV. ``None`` uses the Ollama
                client passed to the constructor.

        Returns:
            The CV text from the model.

        Raises:
            InputFileError: The story path is missing
                (``Story file not found``), the target job is missing
                (``Target job description file not found``), ``pairs`` is
                empty (``No cv+job pairs found``), or an extracted file is
                missing or unreadable.
            UnsupportedFileError: One of the files is not txt, pdf, or docx, or
                Tika refused it.
            EmptyTextError: One of the files produced no text after stripping
                whitespace.
            ExtractionFailedError: Tika, pypdf, or mammoth failed on one of the
                files.
            OllamaError: Generation failed or the model returned nothing.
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
        return await self._generate(model, prompt, client=client)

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

    async def _generate(self, model: str, prompt: str, *, client: LLMProvider | None = None) -> str:
        generator = self._ollama if client is None else client
        try:
            text = await generator.generate(model, prompt)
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
        blocks.append(f"\n=== EXAMPLE {index} ===\n\n-- CV {index} --\n{cv_text}\n\n-- JOB {index} --\n{job_text}\n\n")
    return "".join(blocks)
