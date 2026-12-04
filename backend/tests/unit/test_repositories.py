"""Repository behavior against the migrated SQLite database."""

import pytest

from aitos.db.database import Database
from aitos.db.models import Report

pytestmark = pytest.mark.unit


@pytest.mark.asyncio
async def test_deleting_a_resume_removes_its_reports(migrated_database_url: str) -> None:
    database = Database(migrated_database_url)
    async with database.session_scope() as session:
        from aitos.db.repositories.job_descriptions import JobDescriptionRepository
        from aitos.db.repositories.reports import ReportRepository
        from aitos.db.repositories.resumes import ResumeRepository

        resumes = ResumeRepository(session)
        jobs = JobDescriptionRepository(session)
        reports = ReportRepository(session)
        resume = await resumes.create("resume.pdf", "text")
        job = await jobs.create("Engineer", "Python")
        report = await reports.create(
            model="gemma3:latest",
            json_report="{}",
            human_report="notes",
            resume_id=resume.id,
            job_description_id=job.id,
        )
        await resumes.delete(resume)
        assert await reports.get(report.id) is None
        remaining = await session.get(Report, report.id)
        assert remaining is None
    await database.dispose()
