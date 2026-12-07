"""Wires repositories, services, and gateways for one process.

``AitosApplication.build`` creates one container and stores it on
``app.state``. A request handler takes that container, opens a database
session, and asks for repositories or an analysis service. The prompt builder,
parser, analyzer, model catalog, extractor, and health checks are created once
and shared. Shutdown closes Ollama, Tika, and the database.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from aitos.config import Settings
from aitos.db.database import Database
from aitos.db.repositories.job_descriptions import JobDescriptionRepository
from aitos.db.repositories.reports import ReportRepository
from aitos.db.repositories.resumes import ResumeRepository
from aitos.gateways.ollama import OllamaClient
from aitos.gateways.tika import TikaClient
from aitos.services.analysis import AnalysisService
from aitos.services.analyzer import Analyzer
from aitos.services.catalog import ModelCatalog
from aitos.services.extractor import ExtractorService
from aitos.services.health import HealthService
from aitos.services.parser import ResponseParser
from aitos.services.prompts import PromptBuilder


class ServiceContainer:
    """The objects a request handler needs, built once for the process.

    Args:
        settings: Process configuration.
        database: Database that stores resumes, job descriptions, and reports.
        ollama: Client for completions and model management.
        tika: Client for text extraction.

    Attributes:
        settings: Process configuration passed into the services.
        database: Shared database. Request handlers open sessions on it.
        ollama: Client for completions and model management.
        tika: Client for text extraction.
        prompts: YAML prompt templates loaded from ``settings``.
        parser: Splits a completion into a score object and a narrative.
        analyzer: Runs a prompt through Ollama and parses the completion.
        catalog: Recommended model names from ``recommended-models.yaml``.
        extractor: Turns an upload into plain text, through Tika or locally.
        health: Checks the database, Tika, and Ollama.
    """

    def __init__(
        self,
        settings: Settings,
        database: Database,
        ollama: OllamaClient,
        tika: TikaClient,
    ) -> None:
        self.settings = settings
        self.database = database
        self.ollama = ollama
        self.tika = tika
        self.prompts = PromptBuilder(settings.prompts_path)
        self.parser = ResponseParser()
        self.analyzer = Analyzer(ollama, self.parser)
        self.catalog = ModelCatalog(settings.prompts_path, mlx=settings.ollama_mlx)
        self.extractor = ExtractorService(tika, "tika" if settings.tika_enable else "local")
        self.health = HealthService(database, tika, ollama)

    def resumes(self, session: AsyncSession) -> ResumeRepository:
        """Return the resume repository bound to ``session``.

        Args:
            session: Open session for this request.

        Returns:
            The repository for that session.
        """
        return ResumeRepository(session)

    def jobs(self, session: AsyncSession) -> JobDescriptionRepository:
        """Return the job-description repository bound to ``session``.

        Args:
            session: Open session for this request.

        Returns:
            The repository for that session.
        """
        return JobDescriptionRepository(session)

    def reports(self, session: AsyncSession) -> ReportRepository:
        """Return the report repository bound to ``session``.

        Args:
            session: Open session for this request.

        Returns:
            The repository for that session.
        """
        return ReportRepository(session)

    def analysis(self, session: AsyncSession) -> AnalysisService:
        """Return an analysis service bound to ``session``.

        The service uses the shared prompt builder and analyzer, and
        repositories opened on ``session``.

        Args:
            session: Open session for this request.

        Returns:
            A service that runs one analysis and stores the report.
        """
        return AnalysisService(
            resumes=self.resumes(session),
            jobs=self.jobs(session),
            reports=self.reports(session),
            prompts=self.prompts,
            analyzer=self.analyzer,
        )

    async def shutdown(self) -> None:
        """Close Ollama, Tika, and the database."""
        await self.ollama.aclose()
        await self.tika.aclose()
        await self.database.dispose()
