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
        assert report.provider == "ollama"
        assert report.name == "Report 1"
        await resumes.delete(resume)
        assert await reports.get(report.id) is None
        remaining = await session.get(Report, report.id)
        assert remaining is None
    await database.dispose()


@pytest.mark.asyncio
async def test_report_provider_defaults_to_ollama_until_replaced(migrated_database_url: str) -> None:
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
        assert report.provider == "ollama"
        assert report.name == "Report 1"
        second = await reports.create(
            model="gemma3:latest",
            json_report="{}",
            human_report="notes",
            resume_id=resume.id,
            job_description_id=job.id,
        )
        assert second.name == "Report 2"
        renamed = await reports.update_name(report, "Custom")
        assert renamed.name == "Custom"
        third = await reports.create(
            model="gemma3:latest",
            json_report="{}",
            human_report="notes",
            resume_id=resume.id,
            job_description_id=job.id,
        )
        assert third.name == "Report 3"
        updated = await reports.update_analysis(
            report,
            model="gemma4:26b",
            json_report='{"overall_score": 1}',
            human_report="revised",
            provider="openai-compatible",
        )
        assert updated.provider == "openai-compatible"
        assert updated.model == "gemma4:26b"
        assert updated.name == "Custom"
    await database.dispose()
