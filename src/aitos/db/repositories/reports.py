"""Report persistence."""

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from aitos.db.models import Report
from aitos.db.repositories.base import BaseRepository


class ReportRepository(BaseRepository[Report]):
    """Load and store analysis reports."""

    model = Report

    def _with_relations(self, statement):
        return statement.options(selectinload(Report.resume), selectinload(Report.job_description))

    async def get(self, report_id: str) -> Report | None:
        statement = self._with_relations(select(Report).where(Report.id == report_id))
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def list_recent(self) -> list[Report]:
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
    ) -> Report:
        report = Report(
            model=model,
            json_report=json_report,
            human_report=human_report,
            resume_id=resume_id,
            job_description_id=job_description_id,
        )
        return await self.add(report)

    async def update_analysis(
        self,
        report: Report,
        *,
        model: str,
        json_report: str,
        human_report: str,
    ) -> Report:
        report.model = model
        report.json_report = json_report
        report.human_report = human_report
        await self.session.flush()
        return report
