# isort: skip_file
# ruff: noqa: E402
"""Fixtures for contract tests against the in-process ASGI app."""

import os
import tempfile

import httpx
import pytest

if not os.environ.get("HYPOTHESIS_STORAGE_DIRECTORY"):
    os.environ["HYPOTHESIS_STORAGE_DIRECTORY"] = tempfile.mkdtemp(prefix="aitos-hypothesis-")

from aitos.app import AitosApplication
from aitos.config import Settings
from aitos.gateways.tika import TikaClient
from schemathesis.python import asgi
from tests.conftest import BACKEND_ROOT
from tests.contract.profile import PROFILE, SEED
from tests.fakes import FakeOllamaGateway


def _tika_response(request: httpx.Request) -> httpx.Response:
    """Answer Tika health and extraction without a live server."""
    if request.url.path.endswith("/version"):
        return httpx.Response(200, text="Apache Tika")
    return httpx.Response(200, text="Extracted resume text")


def pytest_report_header(config: pytest.Config) -> str:
    """Show the Schemathesis profile and seed in the pytest header."""
    return f"schemathesis profile: {PROFILE} seed: {SEED}"


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    """Print the seed when a contract example fails."""
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed:
        report.sections.append(("schemathesis seed", str(SEED)))


class _StickyTika(TikaClient):
    """Tika client that stays open when the application lifespan stops."""

    async def aclose(self) -> None:
        return None


@pytest.fixture(scope="module")
def contract_app(migrated_database_url: str, tmp_path_factory: pytest.TempPathFactory):
    """Build one API for every example in the module.

    Hypothesis rejects a function-scoped fixture on a fuzzed test. The Tika
    client answers in-process, the same way the respx mock does for unit tests.
    """
    uploads = tmp_path_factory.mktemp("contract-uploads")
    settings = Settings(
        database_url=migrated_database_url,
        uploads_dir=str(uploads),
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
    tika = _StickyTika(
        "http://tika.test",
        1000,
        client=httpx.AsyncClient(transport=httpx.MockTransport(_tika_response), timeout=1),
    )
    yield AitosApplication(settings, ollama=FakeOllamaGateway(), tika=tika).build()


@pytest.fixture(scope="module")
def asgi_client(contract_app):
    """ASGI session shared by every generated example."""
    with asgi.get_client(contract_app, raise_app_exceptions=False) as client:
        yield client
