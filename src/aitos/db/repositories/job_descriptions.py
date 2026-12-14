"""Job description persistence.

The job description routes and the analysis service use
``JobDescriptionRepository`` to store a title, optional blurb, and the
description text, then to load that text when a report is created.
"""

from sqlalchemy import select

from aitos.db.models import JobDescription
from aitos.db.repositories.base import BaseRepository


class JobDescriptionRepository(BaseRepository[JobDescription]):
    """Load and store job descriptions.

    Args:
        session: Open session for this request.
    """

    model = JobDescription

    async def get(self, job_id: str) -> JobDescription | None:
        """Return one job description, or ``None`` when the id is unknown.

        Args:
            job_id: Primary key of the job description.

        Returns:
            The stored job description, or ``None`` when no row has that id.
        """
        return await self.session.get(JobDescription, job_id)

    async def list_recent(self) -> list[JobDescription]:
        """Return every job description, newest first.

        Returns:
            Job descriptions ordered by ``created_at`` descending.
        """
        statement = select(JobDescription).order_by(JobDescription.created_at.desc())
        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def create(self, title: str, content: str, description: str = "") -> JobDescription:
        """Store a job description and return it.

        Args:
            title: Short label. May be empty.
            content: Plain text of the description.
            description: Optional blurb shown in the list. Defaults to empty.

        Returns:
            The inserted row, with its id assigned.
        """
        return await self.add(
            JobDescription(title=title, content=content, description=description)
        )

    async def update(
        self,
        job_id: str,
        title: str,
        content: str,
        description: str = "",
    ) -> JobDescription | None:
        """Replace the title, blurb, and text of one job description.

        Args:
            job_id: Primary key of the job description.
            title: New short label.
            content: New plain text.
            description: New optional blurb. Defaults to empty.

        Returns:
            The updated row, or ``None`` when no row has that id.
        """
        job = await self.get(job_id)
        if job is None:
            return None
        job.title = title
        job.description = description
        job.content = content
        await self.session.flush()
        return job
