"""Report routes.

``/api/report`` lists and reads stored analyses, renames one, deletes one, or
runs the same resume and job again with another model or provider.
"""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from aitos.api.deps import get_container, get_session
from aitos.api.errors import BadRequestError, NotFoundError
from aitos.api.presenters import RecordPresenter
from aitos.api.responses import error_responses
from aitos.api.routers.base import BaseRouter
from aitos.api.schemas.generated import (
    OkResponse,
    ReanalyzeRequest,
    ReanalyzeResponse,
    Report,
    ReportJobDescription,
    ReportListItem,
    ReportResume,
    ReportUpdateRequest,
)
from aitos.container import ServiceContainer
from aitos.db.models import Report as ReportRow
from aitos.services.errors import UnknownProviderError


class ReportRouter(BaseRouter):
    """List, read, rename, reanalyze, and delete reports.

    A report ties one resume to one job description. Reading it returns the
    stored score, the narrative, and the resume and job used to produce them.
    """

    prefix = "/api/report"
    tags = ["report"]

    def __init__(self) -> None:
        self._presenter = RecordPresenter()
        super().__init__()

    def configure(self) -> None:
        """Register the report routes."""
        self.add(
            "",
            self.list_reports,
            methods=["GET"],
            response_model=list[ReportListItem],
            responses=error_responses(500),
            summary="List reports",
            operation_id="listReports",
        )
        self.add(
            "/{id}",
            self.get_report,
            methods=["GET"],
            response_model=Report,
            responses=error_responses(404, 500),
            summary="Retrieve a report",
            operation_id="getReport",
        )
        self.add(
            "/{id}",
            self.update_report,
            methods=["PUT"],
            response_model=OkResponse,
            responses=error_responses(400, 404, 500),
            summary="Update a report name",
            operation_id="updateReport",
        )
        self.add(
            "/{id}",
            self.delete_report,
            methods=["DELETE"],
            response_model=OkResponse,
            responses=error_responses(404, 500),
            summary="Delete a report",
            operation_id="deleteReport",
        )
        self.add(
            "/{id}/reanalyze",
            self.reanalyze,
            methods=["POST"],
            response_model=ReanalyzeResponse,
            responses=error_responses(400, 404, 500),
            summary="Reanalyze a report with another model",
            operation_id="reanalyzeReport",
        )

    async def list_reports(
        self,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> list[ReportListItem]:
        """List the most recent reports.

        Args:
            session: Database session for the report repository.
            container: Services that open the repository.

        Returns:
            Recent reports with the name, resume filename, job title, and overall
            score.
        """
        reports = await container.reports(session).list_recent()
        return [self._list_item(report) for report in reports]

    async def get_report(
        self,
        id: str,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> Report:
        """Return one stored report and the resume and job it used.

        Args:
            id: Report to read.
            session: Database session for the report repository.
            container: Services that open the repository.

        Returns:
            The name, score, narrative, model, and the related resume and job
            description.

        Raises:
            NotFoundError: No report exists for ``id``.
        """
        report = await self._require(session, container, id)
        return Report(
            id=report.id,
            name=report.name,
            model=report.model,
            provider=report.provider,
            json_report=self._presenter.json_object(report.json_report),
            human_report=report.human_report,
            created_at=self._presenter.as_utc(report.created_at),
            updated_at=self._presenter.as_utc(report.updated_at),
            resume_id=report.resume_id,
            job_description_id=report.job_description_id,
            resume=ReportResume(
                id=report.resume.id,
                filename=report.resume.filename,
                content=report.resume.content,
                created_at=self._presenter.as_utc(report.resume.created_at),
            ),
            job_description=ReportJobDescription(
                id=report.job_description.id,
                title=report.job_description.title,
                content=report.job_description.content,
                created_at=self._presenter.as_utc(report.job_description.created_at),
            ),
        )

    async def update_report(
        self,
        id: str,
        body: ReportUpdateRequest,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> OkResponse:
        """Replace the name of one report.

        Args:
            id: Report to update.
            body: Replacement name.
            session: Database session for the report repository.
            container: Services that open the repository.

        Returns:
            Confirmation that the report was updated.

        Raises:
            BadRequestError: The name is missing or blank.
            NotFoundError: No report exists for ``id``.
        """
        name = body.name.strip()
        if name == "":
            raise BadRequestError("name is required")
        report = await self._require(session, container, id)
        await container.reports(session).update_name(report, name)
        return OkResponse(ok=True)

    async def delete_report(
        self,
        id: str,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> OkResponse:
        """Delete one stored report.

        Args:
            id: Report to delete.
            session: Database session for the report repository.
            container: Services that open the repository.

        Returns:
            Confirmation that the report was deleted.

        Raises:
            NotFoundError: No report exists for ``id``.
        """
        report = await self._require(session, container, id)
        await container.reports(session).delete(report)
        return OkResponse(ok=True)

    async def reanalyze(
        self,
        id: str,
        body: ReanalyzeRequest,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> ReanalyzeResponse:
        """Score the report's resume and job again with another model.

        Args:
            id: Report to replace.
            body: Model and provider to run for the new score. An empty
                provider selects ollama.
            session: Database session for the report and the new analysis.
            container: Services that run the analysis.

        Returns:
            The same report id and a status of ``updated``.

        Raises:
            BadRequestError: The model is missing.
            NotFoundError: No report exists for ``id``, or no configured
                provider has the requested id. The message is
                ``Report not found`` or ``Provider not found``.
        """
        if not body.model:
            raise BadRequestError("Model is required")
        try:
            report = await container.analysis(session).reanalyze(
                id,
                body.model,
                provider=body.provider or "ollama",
            )
        except UnknownProviderError as exc:
            raise NotFoundError("Provider not found") from exc
        return ReanalyzeResponse(id=report.id, status="updated")

    async def _require(
        self,
        session: AsyncSession,
        container: ServiceContainer,
        report_id: str,
    ) -> ReportRow:
        report = await container.reports(session).get(report_id)
        if report is None:
            raise NotFoundError("Report not found")
        return report

    def _list_item(self, report: ReportRow) -> ReportListItem:
        title = report.job_description.title if report.job_description else ""
        if not title:
            title = f"JD {report.job_description_id[:8]}..."
        filename = report.resume.filename if report.resume else ""
        return ReportListItem(
            id=report.id,
            name=report.name,
            model=report.model,
            provider=report.provider,
            created_at=self._presenter.as_utc(report.created_at),
            resume_id=report.resume_id,
            job_description_id=report.job_description_id,
            cv_filename=filename,
            jd_title=title,
            score=self._presenter.overall_score(report.json_report),
        )
