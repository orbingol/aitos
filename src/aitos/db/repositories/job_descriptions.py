"""Job description persistence."""

from sqlalchemy import select

from aitos.db.models import JobDescription
from aitos.db.repositories.base import BaseRepository


class JobDescriptionRepository(BaseRepository[JobDescription]):
    """Load and store job descriptions."""

    model = JobDescription

    async def get(self, job_id: str) -> JobDescription | None:
        return await self.session.get(JobDescription, job_id)

    async def list_recent(self) -> list[JobDescription]:
        statement = select(JobDescription).order_by(JobDescription.created_at.desc())
        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def create(self, title: str, content: str) -> JobDescription:
        return await self.add(JobDescription(title=title, content=content))

    async def update(self, job_id: str, title: str, content: str) -> JobDescription | None:
        job = await self.get(job_id)
        if job is None:
            return None
        job.title = title
        job.content = content
        await self.session.flush()
        return job
