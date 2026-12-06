"""Wires repositories, services, and gateways for one process."""

from sqlalchemy.ext.asyncio import AsyncSession

from aitos.config import Settings
from aitos.db.database import Database
from aitos.db.repositories.job_descriptions import JobDescriptionRepository
from aitos.db.repositories.reports import ReportRepository
from aitos.db.repositories.resumes import ResumeRepository
from aitos.gateways.ollama import OllamaClient
from aitos.gateways.tika import TikaClient
from aitos.services.analysis import AnalysisService
from aitos.services.catalog import ModelCatalog
from aitos.services.extractor import ExtractorService
from aitos.services.health import HealthService
from aitos.services.parser import ResponseParser
from aitos.services.prompts import PromptBuilder


class ServiceContainer:
    """The objects a request handler needs, built once for the process."""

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
        self.catalog = ModelCatalog(settings.prompts_path, mlx=settings.ollama_mlx)
        self.extractor = ExtractorService(tika, settings.tika_enable)
        self.health = HealthService(database, tika, ollama)

    def resumes(self, session: AsyncSession) -> ResumeRepository:
        return ResumeRepository(session)

    def jobs(self, session: AsyncSession) -> JobDescriptionRepository:
        return JobDescriptionRepository(session)

    def reports(self, session: AsyncSession) -> ReportRepository:
        return ReportRepository(session)

    def analysis(self, session: AsyncSession) -> AnalysisService:
        return AnalysisService(
            resumes=self.resumes(session),
            jobs=self.jobs(session),
            reports=self.reports(session),
            prompts=self.prompts,
            parser=self.parser,
            ollama=self.ollama,
        )

    async def shutdown(self) -> None:
        await self.ollama.aclose()
        await self.tika.aclose()
        await self.database.dispose()
