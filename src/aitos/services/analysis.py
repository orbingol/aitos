"""Run a resume against a job description and store the report.

The analyze and reanalyze routes call ``AnalysisService`` with the ids from
the request. The service loads the stored text, fills the prompt, asks the
selected provider to run it, and inserts or updates the report row. The CLI
analyze command calls ``Analyzer`` itself and prints the completion.
"""

import json
import logging

from aitos.api.errors import NotFoundError
from aitos.db.models import Report
from aitos.db.repositories.job_descriptions import JobDescriptionRepository
from aitos.db.repositories.reports import ReportRepository
from aitos.db.repositories.resumes import ResumeRepository
from aitos.services.analyzer import Analyzer
from aitos.services.prompts import PromptBuilder
from aitos.services.providers import ProviderRegistry

logger = logging.getLogger(__name__)


class AnalysisService:
    """Build a prompt, ask the analyzer, and persist the parsed report.

    Args:
        resumes: Stored resumes, read by id.
        jobs: Stored job descriptions, read by id.
        reports: Stored reports. A new run is inserted, and reanalysis updates
            the existing row.
        prompts: Fills ``{{RESUME}}`` and ``{{JD}}`` for the chosen model.
        analyzer: Runs the model and splits the completion.
        providers: Registry used to select the client that runs the prompt.
    """

    def __init__(
        self,
        resumes: ResumeRepository,
        jobs: JobDescriptionRepository,
        reports: ReportRepository,
        prompts: PromptBuilder,
        analyzer: Analyzer,
        providers: ProviderRegistry,
    ) -> None:
        self._resumes = resumes
        self._jobs = jobs
        self._reports = reports
        self._prompts = prompts
        self._analyzer = analyzer
        self._providers = providers

    async def analyze(self, cv_id: str, jd_id: str, model: str, provider: str = "ollama") -> Report:
        """Score one stored resume against one stored job and save the report.

        Args:
            cv_id: Identifier of the stored resume.
            jd_id: Identifier of the stored job description.
            model: Model id. It selects the prompt file and is stored on the
                report.
            provider: Provider id that runs the model. Empty selects ollama.
                The id is stored on the report.

        Returns:
            The newly created report. ``json_report`` is the score object and
            ``human_report`` is the narrative.

        Raises:
            RuntimeError: The resume or the job description does not exist.
                The message is ``CV or Job Description not found``.
            UnknownProviderError: No configured provider has this id.
            PromptNotFoundError: The model's prompt file is missing.
            PromptModelMissingError: That file does not name a model.
            PromptError: That file has no ``prompt`` text.
            OllamaError: Generation failed or returned nothing.
            ValueError: The completion could not be split.
        """
        provider_id = provider or "ollama"
        logger.info(
            "analyze called with cv_id=%s jd_id=%s model=%s provider=%s",
            cv_id,
            jd_id,
            model,
            provider_id,
        )
        resume = await self._resumes.get(cv_id)
        job = await self._jobs.get(jd_id)
        if resume is None or job is None:
            raise RuntimeError("CV or Job Description not found")
        return await self._run(
            model=model,
            resume_text=resume.content,
            job_text=job.content,
            resume_id=cv_id,
            job_id=jd_id,
            existing=None,
            provider=provider_id,
        )

    async def reanalyze(self, report_id: str, model: str, provider: str = "ollama") -> Report:
        """Run the report's resume and job again and update the same row.

        Args:
            report_id: Identifier of the report to replace.
            model: Model id for the new run. It is stored on the report.
            provider: Provider id that runs the model. Empty selects ollama.
                The id is stored on the report.

        Returns:
            The updated report. ``json_report`` is the new score object and
            ``human_report`` is the new narrative.

        Raises:
            NotFoundError: No report has this id. The message is
                ``Report not found``.
            UnknownProviderError: No configured provider has this id.
            PromptNotFoundError: The model's prompt file is missing.
            PromptModelMissingError: That file does not name a model.
            PromptError: That file has no ``prompt`` text.
            OllamaError: Generation failed or returned nothing.
            ValueError: The completion could not be split.
        """
        provider_id = provider or "ollama"
        report = await self._reports.get(report_id)
        if report is None:
            raise NotFoundError("Report not found")
        return await self._run(
            model=model,
            resume_text=report.resume.content,
            job_text=report.job_description.content,
            resume_id=report.resume_id,
            job_id=report.job_description_id,
            existing=report,
            provider=provider_id,
        )

    async def _run(
        self,
        *,
        model: str,
        resume_text: str,
        job_text: str,
        resume_id: str,
        job_id: str,
        existing: Report | None,
        provider: str,
    ) -> Report:
        prompt = self._prompts.build(model, resume_text, job_text)
        gateway = self._providers.get(provider)
        result = await self._analyzer.run(model, prompt, client=gateway)
        encoded = json.dumps(result.payload)
        if existing is None:
            return await self._reports.create(
                model=model,
                json_report=encoded,
                human_report=result.human,
                resume_id=resume_id,
                job_description_id=job_id,
                provider=provider,
            )
        return await self._reports.update_analysis(
            existing,
            model=model,
            json_report=encoded,
            human_report=result.human,
            provider=provider,
        )
