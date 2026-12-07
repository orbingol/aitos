"""HTTP routes against the in-process app and the fake Ollama gateway."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest
import respx

from aitos.app import AitosApplication
from aitos.config import Settings
from aitos.gateways.openai_compat import OpenAICompatGateway
from tests.fakes import FakeOllamaGateway
from tests.pdf_fixture import build_resume_pdf

_ROOT = Path(__file__).resolve().parents[2]
_SECRET = "sk-live-test-6f3a9c"
_OPENAI_URL = "http://127.0.0.1:9/v1"

pytestmark = pytest.mark.unit


@pytest.mark.asyncio
async def test_health_reports_every_dependency(client: httpx.AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "database": True,
        "tika": True,
        "ollama": True,
        "providers": {"ollama": True},
    }


@pytest.mark.asyncio
async def test_cv_upload_list_update_and_delete(client: httpx.AsyncClient, tmp_path: Path) -> None:
    empty = await client.get("/api/cv")
    assert empty.status_code == 200
    assert empty.json() == []

    missing = await client.post("/api/cv")
    assert missing.status_code == 400
    assert "error" in missing.json()

    uploaded = await client.post(
        "/api/cv",
        files={"file": ("resume.pdf", build_resume_pdf(), "application/pdf")},
    )
    assert uploaded.status_code == 200
    body = uploaded.json()
    assert body["filename"] == "resume.pdf"
    assert body["preview"] == "Extracted resume text"
    cv_id = body["id"]

    detail = await client.get(f"/api/cv/{cv_id}")
    assert detail.status_code == 200
    assert detail.json()["text"] == "Extracted resume text"
    assert detail.json()["content"] == "Extracted resume text"

    updated = await client.put(f"/api/cv/{cv_id}", json={"content": "Edited resume"})
    assert updated.status_code == 200
    assert updated.json() == {"ok": True}
    assert (await client.get(f"/api/cv/{cv_id}")).json()["text"] == "Edited resume"

    listed = await client.get("/api/cv/")
    assert listed.status_code == 200
    assert listed.json()[0]["preview"] == "Edited resume"

    deleted = await client.delete(f"/api/cv/{cv_id}")
    assert deleted.status_code == 200
    assert (await client.get(f"/api/cv/{cv_id}")).status_code == 404
    assert list((tmp_path / "uploads").iterdir()) == []


@pytest.mark.asyncio
async def test_failed_extraction_keeps_the_uploaded_file(
    client: httpx.AsyncClient,
    tika_mock: respx.MockRouter,
    tmp_path: Path,
) -> None:
    tika_mock.put("http://tika.test/tika").respond(500)

    uploaded = await client.post(
        "/api/cv",
        files={"file": ("resume.pdf", build_resume_pdf(), "application/pdf")},
    )

    assert uploaded.status_code == 502
    assert list((tmp_path / "uploads").iterdir())


@pytest.mark.asyncio
async def test_job_description_requires_title_and_text(client: httpx.AsyncClient) -> None:
    rejected = await client.post("/api/jd", json={"title": "", "text": "Python"})
    assert rejected.status_code == 400

    created = await client.post("/api/jd", json={"title": "Engineer", "text": "Python and FastAPI"})
    assert created.status_code == 200
    job_id = created.json()["id"]

    detail = await client.get(f"/api/jd/{job_id}")
    assert detail.json()["title"] == "Engineer"
    assert detail.json()["text"] == "Python and FastAPI"

    listed = await client.get("/api/jd")
    assert listed.json()[0]["preview"].startswith("Python")

    updated = await client.put(f"/api/jd/{job_id}", json={"title": "Lead", "text": "Go"})
    assert updated.json() == {"ok": True}
    assert (await client.delete(f"/api/jd/{job_id}")).status_code == 200
    assert (await client.get(f"/api/jd/{job_id}")).status_code == 404


@pytest.mark.asyncio
async def test_analyze_stores_a_report(
    client: httpx.AsyncClient,
    fake_ollama: FakeOllamaGateway,
) -> None:
    cv_id = (
        await client.post(
            "/api/cv",
            files={"file": ("resume.pdf", build_resume_pdf(), "application/pdf")},
        )
    ).json()["id"]
    job_id = (await client.post("/api/jd", json={"title": "Engineer", "text": "Python"})).json()["id"]

    created = await client.post(
        "/api/analyze",
        json={"cvId": cv_id, "jdId": job_id, "model": "gpt-oss:20b"},
    )
    assert created.status_code == 200
    report_id = created.json()["reportId"]
    assert fake_ollama.generated[0][0] == "gpt-oss:20b"
    assert "commercial Applicant Tracking System" in fake_ollama.generated[0][1]

    listed = await client.get("/api/report")
    assert listed.json()[0]["id"] == report_id
    assert listed.json()[0]["provider"] == "ollama"
    assert listed.json()[0]["score"] == 85
    assert listed.json()[0]["cvFilename"] == "resume.pdf"
    assert listed.json()[0]["jdTitle"] == "Engineer"

    detail = await client.get(f"/api/report/{report_id}")
    assert detail.status_code == 200
    payload = detail.json()
    assert payload["provider"] == "ollama"
    assert payload["jsonReport"]["overall_score"] == 85
    assert "Parsing clarity" in payload["humanReport"]
    assert payload["resume"]["content"] == "Extracted resume text"
    assert payload["jobDescription"]["title"] == "Engineer"

    again = await client.post(f"/api/report/{report_id}/reanalyze", json={"model": "gemma4:26b"})
    assert again.status_code == 200
    assert again.json() == {"id": report_id, "status": "updated"}
    reread = (await client.get(f"/api/report/{report_id}")).json()
    assert reread["model"] == "gemma4:26b"
    assert reread["provider"] == "ollama"

    assert (await client.delete(f"/api/report/{report_id}")).status_code == 200
    assert (await client.get(f"/api/report/{report_id}")).status_code == 404


@pytest.mark.asyncio
async def test_ollama_routes(client: httpx.AsyncClient, fake_ollama: FakeOllamaGateway) -> None:
    tags = await client.get("/api/ollama/tags")
    assert tags.status_code == 200
    assert tags.json()["models"][0]["name"] == "gemma3:latest"
    assert tags.json()["models"][0]["details"]["family"] == "gemma"

    recommended = await client.get("/api/ollama/recommended-models")
    assert any(item["name"] == "gemma4:e4b" for item in recommended.json()["models"])
    assert all("mlx" not in item["name"] for item in recommended.json()["models"])

    missing = await client.post("/api/ollama/pull", json={"name": ""})
    assert missing.status_code == 400

    pulled = await client.post("/api/ollama/pull", json={"name": "gemma3:latest"})
    assert pulled.status_code == 200
    assert pulled.json()["success"] is True
    assert pulled.json()["status"] == "success"
    assert fake_ollama.pulled == ["gemma3:latest"]

    deleted = await client.request("DELETE", "/api/ollama/delete", json={"name": "gemma3:latest"})
    assert deleted.status_code == 200
    assert deleted.json()["success"] is True
    assert fake_ollama.deleted == ["gemma3:latest"]


@pytest.mark.asyncio
async def test_swagger_ui_uses_the_checked_in_spec(client: httpx.AsyncClient) -> None:
    page = await client.get("/api/docs")
    assert page.status_code == 200
    assert "swagger-ui" in page.text
    assert "swagger-ui-dist@5.32.2" in page.text
    assert "/api/openapi.json" in page.text
    spec = await client.get("/api/openapi.json")
    assert spec.status_code == 200
    assert spec.json()["openapi"] == "3.2.0"
    assert spec.json()["info"]["summary"]


@pytest.mark.asyncio
async def test_root_redirects_to_api_docs(client: httpx.AsyncClient) -> None:
    response = await client.get("/")
    assert response.status_code == 307
    assert response.headers["location"] == "/api/docs"


@pytest.mark.asyncio
async def test_provider_list_names_ollama_without_its_url(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/providers")
    assert response.status_code == 200
    assert response.json() == {
        "providers": [
            {
                "id": "ollama",
                "label": "Ollama",
                "kind": "ollama",
                "remote": False,
                "canPull": True,
                "canDelete": True,
                "healthy": True,
            }
        ]
    }
    assert "http://" not in response.text
    assert "ollama.test" not in response.text


@pytest.mark.asyncio
async def test_ollama_provider_lists_its_models(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/providers/ollama/models")
    assert response.status_code == 200
    model = response.json()["models"][0]
    assert model["name"] == "gemma3:latest"
    assert model["remote"] is False
    assert model["size"] == 123
    assert "http://" not in response.text


@pytest.mark.asyncio
async def test_unknown_provider_models_are_not_found(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/providers/missing/models")
    assert response.status_code == 404
    assert response.json()["error"] == "Provider not found"


@pytest.mark.asyncio
async def test_unknown_provider_on_analyze_and_reanalyze_is_not_found(client: httpx.AsyncClient) -> None:
    cv_id = (
        await client.post(
            "/api/cv",
            files={"file": ("resume.pdf", build_resume_pdf(), "application/pdf")},
        )
    ).json()["id"]
    job_id = (await client.post("/api/jd", json={"title": "Engineer", "text": "Python"})).json()["id"]
    created = await client.post(
        "/api/analyze",
        json={"cvId": cv_id, "jdId": job_id, "model": "gemma3:latest", "provider": "missing"},
    )
    assert created.status_code == 404
    assert created.json()["error"] == "Provider not found"

    stored = await client.post(
        "/api/analyze",
        json={"cvId": cv_id, "jdId": job_id, "model": "gemma3:latest"},
    )
    assert stored.status_code == 200
    again = await client.post(
        f"/api/report/{stored.json()['reportId']}/reanalyze",
        json={"model": "gemma3:latest", "provider": "missing"},
    )
    assert again.status_code == 404
    assert again.json()["error"] == "Provider not found"


@pytest.mark.asyncio
async def test_provider_pull_and_delete_use_the_registry(client: httpx.AsyncClient, fake_ollama: FakeOllamaGateway) -> None:
    pulled = await client.post("/api/providers/ollama/pull", json={"name": "gemma3:latest"})
    assert pulled.status_code == 200
    assert pulled.json()["success"] is True
    assert pulled.json()["status"] == "success"
    assert fake_ollama.pulled == ["gemma3:latest"]

    deleted = await client.request("DELETE", "/api/providers/ollama/delete", json={"name": "gemma3:latest"})
    assert deleted.status_code == 200
    assert deleted.json()["success"] is True
    assert fake_ollama.deleted == ["gemma3:latest"]

    missing = await client.post("/api/providers/missing/pull", json={"name": "gemma3:latest"})
    assert missing.status_code == 404
    assert missing.json()["error"] == "Provider not found"
    blank = await client.post("/api/providers/ollama/pull", json={"name": ""})
    assert blank.status_code == 400


@pytest.mark.asyncio
async def test_blank_provider_is_stored_as_ollama(client: httpx.AsyncClient) -> None:
    cv_id = (
        await client.post(
            "/api/cv",
            files={"file": ("resume.pdf", build_resume_pdf(), "application/pdf")},
        )
    ).json()["id"]
    job_id = (await client.post("/api/jd", json={"title": "Engineer", "text": "Python"})).json()["id"]
    created = await client.post(
        "/api/analyze",
        json={"cvId": cv_id, "jdId": job_id, "model": "gpt-oss:20b", "provider": ""},
    )
    assert created.status_code == 200
    report_id = created.json()["reportId"]
    assert (await client.get(f"/api/report/{report_id}")).json()["provider"] == "ollama"

    again = await client.post(
        f"/api/report/{report_id}/reanalyze",
        json={"model": "gemma4:26b", "provider": ""},
    )
    assert again.status_code == 200
    assert (await client.get(f"/api/report/{report_id}")).json()["provider"] == "ollama"


class _UnhealthyOpenAI(OpenAICompatGateway):
    """OpenAI-compatible gateway whose health probe does not call the network."""

    async def healthy(self) -> bool:
        return False


def _provider_settings(
    database_url: str,
    tmp_path: Path,
    *,
    openai_compat_url: str,
    openai_compat_api_key_file: str,
) -> Settings:
    return Settings(
        database_url=database_url,
        uploads_dir=str(tmp_path / "uploads"),
        tika_enable=True,
        tika_url="http://tika.test",
        tika_timeout_ms=1000,
        ollama_url="http://ollama.test",
        openai_compat_url=openai_compat_url,
        openai_compat_api_key_file=openai_compat_api_key_file,
        llm_timeout_s=0.2,
        prompts_dir=str(_ROOT / "src" / "aitos" / "prompts"),
        openapi_path=str(_ROOT / "contracts" / "openapi.yaml"),
    )


@asynccontextmanager
async def _http_client(
    settings: Settings,
    fake_ollama: FakeOllamaGateway,
) -> AsyncIterator[httpx.AsyncClient]:
    app = AitosApplication(settings, ollama=fake_ollama).build()
    assert app.state.container.ollama is fake_ollama
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            yield http


@pytest.mark.asyncio
async def test_provider_json_hides_secrets_and_optional_failure_keeps_health(
    migrated_database_url: str,
    tmp_path: Path,
    fake_ollama: FakeOllamaGateway,
    tika_mock: respx.MockRouter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    key_path = tmp_path / "openai.key"
    key_path.write_text(_SECRET + "\n")
    monkeypatch.setattr("aitos.services.providers.OpenAICompatGateway", _UnhealthyOpenAI)
    settings = _provider_settings(
        migrated_database_url,
        tmp_path,
        openai_compat_url=_OPENAI_URL,
        openai_compat_api_key_file=str(key_path),
    )
    async with _http_client(settings, fake_ollama) as http:
        listed = await http.get("/api/providers")
        health = await http.get("/health")
        refused = await http.post("/api/providers/openai-compatible/pull", json={"name": "llama3"})
        removed = await http.request(
            "DELETE",
            "/api/providers/openai-compatible/delete",
            json={"name": "llama3"},
        )

    assert listed.status_code == 200
    assert _SECRET not in listed.text
    assert _OPENAI_URL not in listed.text
    assert "127.0.0.1" not in listed.text
    assert "ollama.test" not in listed.text
    providers = listed.json()["providers"]
    assert [item["id"] for item in providers] == ["ollama", "openai-compatible"]
    compat = providers[1]
    assert compat["label"] == "OpenAI-compatible"
    assert compat["kind"] == "openai-compatible"
    assert compat["remote"] is True
    assert compat["canPull"] is False
    assert compat["canDelete"] is False
    assert compat["healthy"] is False

    assert health.status_code == 200
    body = health.json()
    assert body["database"] is True
    assert body["tika"] is True
    assert body["ollama"] is True
    assert body["providers"]["ollama"] is True
    assert body["providers"]["openai-compatible"] is False
    assert _SECRET not in health.text
    assert _OPENAI_URL not in health.text
    assert tika_mock is not None

    assert refused.status_code == 409
    assert refused.json()["error"] == "Provider openai-compatible cannot pull models"
    assert _SECRET not in refused.text
    assert _OPENAI_URL not in refused.text

    assert removed.status_code == 409
    assert removed.json()["error"] == "Provider openai-compatible cannot delete models"
    assert _SECRET not in removed.text
    assert _OPENAI_URL not in removed.text
