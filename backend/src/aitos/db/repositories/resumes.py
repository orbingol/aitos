"""Resume persistence."""

from sqlalchemy import select

from aitos.db.models import Resume
from aitos.db.repositories.base import BaseRepository


class ResumeRepository(BaseRepository[Resume]):
    """Load and store resumes."""

    model = Resume

    async def get(self, resume_id: str) -> Resume | None:
        return await self.session.get(Resume, resume_id)

    async def list_recent(self) -> list[Resume]:
        statement = select(Resume).order_by(Resume.created_at.desc())
        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def create(self, filename: str, content: str) -> Resume:
        return await self.add(Resume(filename=filename, content=content))

    async def update_content(self, resume_id: str, content: str) -> Resume | None:
        resume = await self.get(resume_id)
        if resume is None:
            return None
        resume.content = content
        await self.session.flush()
        return resume
