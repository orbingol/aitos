"""Job description routes.

``/api/jd`` stores a title, optional blurb, and body text. The other methods
list, read, replace, or delete that text so a resume can be scored against it.
"""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from aitos.api.deps import get_container, get_session
from aitos.api.errors import BadRequestError, NotFoundError
from aitos.api.presenters import RecordPresenter
from aitos.api.responses import error_responses
from aitos.api.routers.base import BaseRouter
from aitos.api.schemas.generated import JD, JDCreateResponse, JDListItem, JDWriteRequest, OkResponse
from aitos.container import ServiceContainer


class JDRouter(BaseRouter):
    """Create, list, read, update, and delete job descriptions.

    The text is stored as written. Analysis later scores a resume against it.
    """

    prefix = "/api/jd"
    tags = ["jd"]

    def __init__(self) -> None:
        self._presenter = RecordPresenter()
        super().__init__()

    def configure(self) -> None:
        """Register the job description routes."""
        self.add(
            "",
            self.list_jds,
            methods=["GET"],
            response_model=list[JDListItem],
            responses=error_responses(500),
            summary="List job descriptions",
            operation_id="listJDs",
        )
        self.add(
            "",
            self.create_jd,
            methods=["POST"],
            response_model=JDCreateResponse,
            responses=error_responses(400, 500),
            summary="Create a job description",
            operation_id="createJD",
        )
        self.add(
            "/{id}",
            self.get_jd,
            methods=["GET"],
            response_model=JD,
            responses=error_responses(404, 500),
            summary="Retrieve a job description",
            operation_id="getJD",
        )
        self.add(
            "/{id}",
            self.update_jd,
            methods=["PUT"],
            response_model=OkResponse,
            responses=error_responses(400, 404, 500),
            summary="Update a job description",
            operation_id="updateJD",
        )
        self.add(
            "/{id}",
            self.delete_jd,
            methods=["DELETE"],
            response_model=OkResponse,
            responses=error_responses(404, 500),
            summary="Delete a job description",
            operation_id="deleteJD",
        )

    async def list_jds(
        self,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> list[JDListItem]:
        """List the most recent job descriptions.

        Args:
            session: Database session for the job repository.
            container: Services that open the repository.

        Returns:
            Recent job descriptions with title, optional description, and
            creation time.
        """
        jobs = await container.jobs(session).list_recent()
        return [
            JDListItem(
                id=job.id,
                title=job.title,
                description=job.description,
                created_at=self._presenter.as_utc(job.created_at),
            )
            for job in jobs
        ]

    async def create_jd(
        self,
        body: JDWriteRequest,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> JDCreateResponse:
        """Store a job description.

        Args:
            body: Title, optional blurb, and text to store.
            session: Database session for the new job row.
            container: Services that open the repository.

        Returns:
            The id of the stored job description.

        Raises:
            BadRequestError: The text or the title is missing.
        """
        self._require_text(body)
        job = await container.jobs(session).create(
            body.title,
            body.text,
            description=(body.description or "").strip(),
        )
        return JDCreateResponse(id=job.id)

    async def get_jd(
        self,
        id: str,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> JD:
        """Return one stored job description.

        Args:
            id: Job description to read.
            session: Database session for the job repository.
            container: Services that open the repository.

        Returns:
            The title, optional blurb, text, and creation time.

        Raises:
            NotFoundError: No job description exists for ``id``.
        """
        job = await container.jobs(session).get(id)
        if job is None:
            raise NotFoundError("Job Description not found")
        return JD(
            id=job.id,
            title=job.title,
            description=job.description,
            text=job.content,
            created_at=self._presenter.as_utc(job.created_at),
        )

    async def update_jd(
        self,
        id: str,
        body: JDWriteRequest,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> OkResponse:
        """Replace the title, blurb, and text of one job description.

        Args:
            id: Job description to update.
            body: Replacement title, optional blurb, and text.
            session: Database session for the job repository.
            container: Services that open the repository.

        Returns:
            Confirmation that the job description was updated.

        Raises:
            BadRequestError: The text or the title is missing.
            NotFoundError: No job description exists for ``id``.
        """
        self._require_text(body)
        updated = await container.jobs(session).update(
            id,
            body.title,
            body.text,
            description=(body.description or "").strip(),
        )
        if updated is None:
            raise NotFoundError("Job Description not found")
        return OkResponse(ok=True)

    async def delete_jd(
        self,
        id: str,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> OkResponse:
        """Delete one stored job description.

        Args:
            id: Job description to delete.
            session: Database session for the job repository.
            container: Services that open the repository.

        Returns:
            Confirmation that the job description was deleted.

        Raises:
            NotFoundError: No job description exists for ``id``.
        """
        job = await container.jobs(session).get(id)
        if job is None:
            raise NotFoundError("Job Description not found")
        await container.jobs(session).delete(job)
        return OkResponse(ok=True)

    @staticmethod
    def _require_text(body: JDWriteRequest) -> None:
        if not body.text:
            raise BadRequestError("text is required")
        if not body.title:
            raise BadRequestError("title is required")
