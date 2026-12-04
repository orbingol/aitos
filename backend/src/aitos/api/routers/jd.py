"""Job description routes."""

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
    """Create, list, read, update, and delete job descriptions."""

    prefix = "/api/jd"
    tags = ["jd"]

    def __init__(self) -> None:
        self._presenter = RecordPresenter()
        super().__init__()

    def configure(self) -> None:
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
        jobs = await container.jobs(session).list_recent()
        return [
            JDListItem(
                id=job.id,
                title=job.title,
                preview=job.content[:200],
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
        self._require_text(body)
        job = await container.jobs(session).create(body.title, body.text)
        return JDCreateResponse(id=job.id)

    async def get_jd(
        self,
        id: str,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> JD:
        job = await container.jobs(session).get(id)
        if job is None:
            raise NotFoundError("Job Description not found")
        return JD(
            id=job.id,
            title=job.title,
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
        self._require_text(body)
        updated = await container.jobs(session).update(id, body.title, body.text)
        if updated is None:
            raise NotFoundError("Job Description not found")
        return OkResponse(ok=True)

    async def delete_jd(
        self,
        id: str,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> OkResponse:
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
