"""Analysis route."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from aitos.api.deps import get_container, get_session
from aitos.api.errors import BadRequestError
from aitos.api.responses import error_responses
from aitos.api.routers.base import BaseRouter
from aitos.api.schemas.generated import AnalyzeRequest, AnalyzeResponse
from aitos.container import ServiceContainer


class AnalyzeRouter(BaseRouter):
    """Score one resume against one job description."""

    prefix = "/api"
    tags = ["analysis"]

    def configure(self) -> None:
        self.add(
            "/analyze",
            self.analyze,
            methods=["POST"],
            response_model=AnalyzeResponse,
            responses=error_responses(400, 500),
            summary="Analyze a CV against a job description",
            operation_id="analyzeCV",
        )

    async def analyze(
        self,
        body: AnalyzeRequest,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> AnalyzeResponse:
        if not body.cv_id or not body.jd_id or not body.model:
            raise BadRequestError("cvId, jdId, model are required")
        report = await container.analysis(session).analyze(body.cv_id, body.jd_id, body.model)
        return AnalyzeResponse(report_id=report.id)
