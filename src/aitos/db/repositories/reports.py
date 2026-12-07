"""Report persistence.

Analysis inserts a ``Report`` after the model returns. List, read, reanalyze,
and delete routes load those rows with the resume and job description each
report points at.
"""

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from aitos.db.models import Report
from aitos.db.repositories.base import BaseRepository


class ReportRepository(BaseRepository[Report]):
    """Load and store analysis reports.

    Args:
        session: Open session for this request.
    """

    model = Report

    def _with_relations(self, statement):
        return statement.options(selectinload(Report.resume), selectinload(Report.job_description))

    async def get(self, report_id: str) -> Report | None:
        """Return one report with its resume and job description loaded.

        Args:
            report_id: Primary key of the report.

        Returns:
            The report, or ``None`` when no row has that id.
        """
        statement = self._with_relations(select(Report).where(Report.id == report_id))
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def list_recent(self) -> list[Report]:
        """Return every report, newest first, with the resume and job description loaded.

        Returns:
            Reports ordered by ``created_at`` descending.
        """
        statement = self._with_relations(select(Report).order_by(Report.created_at.desc()))
        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def create(
        self,
        *,
        model: str,
        json_report: str,
        human_report: str,
        resume_id: str,
        job_description_id: str,
        provider: str = "ollama",
    ) -> Report:
        """Store one analysis and return it.

        Args:
            model: Model tag used for the run.
            json_report: JSON object from the model, encoded as text.
            human_report: Narrative that followed the JSON object.
            resume_id: Resume this report scores. The row must already exist.
            job_description_id: Job description this report scores against. The row must already exist.
            provider: Provider id that ran the model. Defaults to ``ollama``.

        Returns:
            The inserted row, with its id assigned.
        """
        report = Report(
            model=model,
            json_report=json_report,
            human_report=human_report,
            resume_id=resume_id,
            job_description_id=job_description_id,
            provider=provider,
        )
        return await self.add(report)

    async def update_analysis(
        self,
        report: Report,
        *,
        model: str,
        json_report: str,
        human_report: str,
        provider: str = "ollama",
    ) -> Report:
        """Replace the model, provider, JSON, and narrative of an existing report.

        Args:
            report: Row to rewrite. It must already belong to this session.
            model: Model tag used for the new run.
            json_report: JSON object from the model, encoded as text.
            human_report: Narrative that followed the JSON object.
            provider: Provider id that ran the model. Defaults to ``ollama``.

        Returns:
            The same row after the flush.
        """
        report.model = model
        report.provider = provider
        report.json_report = json_report
        report.human_report = human_report
        await self.session.flush()
        return report
