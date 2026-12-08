"""Fixtures shared by the unit tests."""

import os
import subprocess
import sys
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
import respx
from sqlalchemy import delete

from aitos.app import AitosApplication
from aitos.config import Settings
from aitos.db.database import Database
from aitos.db.models import JobDescription, Report, Resume
from tests._fixtures.pdf import build_resume_pdf
from tests.fakes import FakeOllamaGateway

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _xdist_worker() -> str:
    """Return the pytest-xdist worker id, or ``master`` when xdist is idle."""
    return os.environ.get("PYTEST_XDIST_WORKER", "master")


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register ``--live`` so real-Ollama tests stay out of the default run."""
    parser.addoption(
        "--live",
        action="store_true",
        default=False,
        help="Collect tests marked live. They call a real Ollama and are not in CI.",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Drop ``live`` tests unless the run passed ``--live``."""
    if config.getoption("--live"):
        return
    selected: list[pytest.Item] = []
    deselected: list[pytest.Item] = []
    for item in items:
        if item.get_closest_marker("live") is not None:
            deselected.append(item)
        else:
            selected.append(item)
    if deselected:
        config.hook.pytest_deselected(items=deselected)
        items[:] = selected


@pytest.fixture(scope="session")
def migrated_database_url(tmp_path_factory: pytest.TempPathFactory) -> str:
    database_path = tmp_path_factory.mktemp("db") / f"test-{_xdist_worker()}.db"
    url = f"sqlite+aiosqlite:///{database_path}"
    environment = os.environ.copy()
    environment["DATABASE_URL"] = url
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        check=True,
        cwd=BACKEND_ROOT,
        env=environment,
    )
    return url


@pytest.fixture(autouse=True)
async def clean_database(migrated_database_url: str) -> AsyncIterator[None]:
    yield
    database = Database(migrated_database_url)
    async with database.session_scope() as session:
        await session.execute(delete(Report))
        await session.execute(delete(JobDescription))
        await session.execute(delete(Resume))
    await database.dispose()


@pytest.fixture
def fake_ollama() -> FakeOllamaGateway:
    return FakeOllamaGateway()


@pytest.fixture
def tika_mock() -> respx.MockRouter:
    with respx.mock(assert_all_called=False) as mock:
        mock.get("http://tika.test/version").respond(200, text="Apache Tika")
        mock.put("http://tika.test/tika").respond(200, text="Extracted resume text")
        yield mock


@pytest.fixture
async def client(
    migrated_database_url: str,
    tmp_path: Path,
    fake_ollama: FakeOllamaGateway,
    tika_mock: respx.MockRouter,
) -> AsyncIterator[httpx.AsyncClient]:
    settings = Settings(
        database_url=migrated_database_url,
        uploads_dir=str(tmp_path / "uploads"),
        tika_enable=True,
        tika_url="http://tika.test",
        tika_timeout_ms=1000,
        ollama_url="http://ollama.test",
        openai_compat_url="",
        openai_compat_api_key_file="",
        llm_timeout_s=1,
        prompts_dir=str(BACKEND_ROOT / "src" / "aitos" / "prompts"),
        openapi_path=str(BACKEND_ROOT / "contracts" / "openapi.yaml"),
    )
    app = AitosApplication(settings, ollama=fake_ollama).build()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            yield http


@pytest.fixture
def resume_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "resume.pdf"
    path.write_bytes(build_resume_pdf())
    return path
