"""Resume persistence.

The resume routes and the analysis service use ``ResumeRepository`` to store
an upload's file name and extracted text, then to load that text when a
report is created.
"""

from sqlalchemy import select

from aitos.db.models import Resume
from aitos.db.repositories.base import BaseRepository


class ResumeRepository(BaseRepository[Resume]):
    """Load and store resumes.

    Args:
        session: Open session for this request.
    """

    model = Resume

    async def get(self, resume_id: str) -> Resume | None:
        """Return one resume, or ``None`` when the id is unknown.

        Args:
            resume_id: Primary key of the resume.

        Returns:
            The stored resume, or ``None`` when no row has that id.
        """
        return await self.session.get(Resume, resume_id)

    async def list_recent(self) -> list[Resume]:
        """Return every resume, newest first.

        Returns:
            Resumes ordered by ``created_at`` descending.
        """
        statement = select(Resume).order_by(Resume.created_at.desc())
        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def create(self, filename: str, content: str) -> Resume:
        """Store a resume and return it.

        Args:
            filename: Original file name.
            content: Extracted plain text.

        Returns:
            The inserted row, with its id assigned.
        """
        return await self.add(Resume(filename=filename, content=content))

    async def update_content(self, resume_id: str, content: str) -> Resume | None:
        """Replace the extracted text of one resume.

        Args:
            resume_id: Primary key of the resume.
            content: New plain text.

        Returns:
            The updated row, or ``None`` when no row has that id.
        """
        resume = await self.get(resume_id)
        if resume is None:
            return None
        resume.content = content
        await self.session.flush()
        return resume
