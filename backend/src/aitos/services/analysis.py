"""Run a resume against a job description and store the report."""

import json
import logging

from aitos.api.errors import NotFoundError
from aitos.db.models import Report
from aitos.db.repositories.job_descriptions import JobDescriptionRepository
from aitos.db.repositories.reports import ReportRepository
from aitos.db.repositories.resumes import ResumeRepository
from aitos.gateways.ollama import OllamaClient
from aitos.services.parser import ResponseParser
from aitos.services.prompts import PromptBuilder

logger = logging.getLogger(__name__)


class AnalysisService:
    """Build a prompt, call Ollama, and persist the parsed report."""

    def __init__(
        self,
        resumes: ResumeRepository,
        jobs: JobDescriptionRepository,
        reports: ReportRepository,
        prompts: PromptBuilder,
        parser: ResponseParser,
        ollama: OllamaClient,
    ) -> None:
        self._resumes = resumes
        self._jobs = jobs
        self._reports = reports
        self._prompts = prompts
        self._parser = parser
        self._ollama = ollama

    async def analyze(self, cv_id: str, jd_id: str, model: str) -> Report:
        logger.info("analyze called with cv_id=%s jd_id=%s model=%s", cv_id, jd_id, model)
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
        )

    async def reanalyze(self, report_id: str, model: str) -> Report:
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
    ) -> Report:
        prompt = self._prompts.build(model, resume_text, job_text)
        raw = await self._ollama.generate(model, prompt)
        payload, human = self._parser.split(raw)
        encoded = json.dumps(payload)
        if existing is None:
            return await self._reports.create(
                model=model,
                json_report=encoded,
                human_report=human,
                resume_id=resume_id,
                job_description_id=job_id,
            )
        return await self._reports.update_analysis(
            existing,
            model=model,
            json_report=encoded,
            human_report=human,
        )
