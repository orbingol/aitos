"""Analysis route.

``POST /api/analyze`` loads one stored resume and one job description, scores
them with the requested model and provider, and returns the id of the new
report.
"""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from aitos.api.deps import get_container, get_session
from aitos.api.errors import BadRequestError, NotFoundError
from aitos.api.responses import error_responses
from aitos.api.routers.base import BaseRouter
from aitos.api.schemas.generated import AnalyzeRequest, AnalyzeResponse
from aitos.container import ServiceContainer
from aitos.services.errors import UnknownProviderError


class AnalyzeRouter(BaseRouter):
    """Score one resume against one job description.

    ``POST /api/analyze`` stores a report and returns its id. The score is read
    later from the report routes.
    """

    prefix = "/api"
    tags = ["analysis"]

    def configure(self) -> None:
        """Register the analysis route."""
        self.add(
            "/analyze",
            self.analyze,
            methods=["POST"],
            response_model=AnalyzeResponse,
            responses=error_responses(400, 404, 500),
            summary="Analyze a CV against a job description",
            operation_id="analyzeCV",
        )

    async def analyze(
        self,
        body: AnalyzeRequest,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> AnalyzeResponse:
        """Score the given resume against the given job description.

        Args:
            body: Resume id, job id, model, and provider. An empty provider
                selects ollama.
            session: Database session for the stored resume, job, and new report.
            container: Services that run the analysis.

        Returns:
            The id of the stored report.

        Raises:
            BadRequestError: The resume id, job id, or model is missing.
            NotFoundError: No configured provider has this id. The message is
                ``Provider not found``.
        """
        if not body.cv_id or not body.jd_id or not body.model:
            raise BadRequestError("cvId, jdId, model are required")
        try:
            report = await container.analysis(session).analyze(
                body.cv_id,
                body.jd_id,
                body.model,
                provider=body.provider or "ollama",
            )
        except UnknownProviderError as exc:
            raise NotFoundError("Provider not found") from exc
        return AnalyzeResponse(report_id=report.id)
