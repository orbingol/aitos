"""Exception handlers that render ``{"error": "..."}``."""

import json
import logging

import httpx
import pytest
import respx
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from starlette.requests import Request

from aitos.api.errors import AppError, ErrorHandlers, _validation_message
from tests._fixtures.pdf import build_resume_pdf
from tests._helpers.http import CV, JD

pytestmark = pytest.mark.unit


def _message(errors: list[dict]) -> str:
    return _validation_message(RequestValidationError(errors))


def test_validation_message_names_the_field_when_it_has_one() -> None:
    assert _message([]) == "Request validation failed"
    assert _message([{"loc": ("body",), "msg": "Invalid request", "type": "missing"}]) == "Invalid request"
    assert _message([{"loc": ("body", "text"), "msg": "Field required", "type": "missing"}]) == "text: Field required"
    assert _message([{"loc": ("query", "limit"), "msg": "bad", "type": "int_parsing"}]) == "limit: bad"
    assert _message([{"msg": "Invalid request", "type": "missing"}]) == "Invalid request"


@pytest.mark.asyncio
async def test_invalid_json_uses_the_validation_handler(client: httpx.AsyncClient) -> None:
    response = await client.post(JD, content=b"[]", headers={"content-type": "application/json"})
    assert response.status_code == 400
    assert "error" in response.json()


@pytest.mark.asyncio
async def test_missing_route_uses_the_http_handler(client: httpx.AsyncClient) -> None:
    response = await client.get("/no-such-route")
    assert response.status_code == 404
    assert response.json()["error"] == "Not Found"


@pytest.mark.asyncio
async def test_handlers_cover_application_http_and_unhandled_errors(client: httpx.AsyncClient) -> None:
    app: FastAPI = client._transport.app  # type: ignore[attr-defined]

    async def custom() -> None:
        raise AppError("teapot", status_code=418)

    async def structured() -> None:
        raise HTTPException(status_code=400, detail={"reason": "no"})

    async def exploded() -> None:
        raise RuntimeError("exploded")

    app.add_api_route("/_test/custom", custom, methods=["GET"])
    app.add_api_route("/_test/structured", structured, methods=["GET"])
    app.add_api_route("/_test/exploded", exploded, methods=["GET"])

    custom_response = await client.get("/_test/custom")
    structured_response = await client.get("/_test/structured")
    assert custom_response.status_code == 418
    assert custom_response.json() == {"error": "teapot"}
    assert structured_response.status_code == 400
    assert structured_response.json() == {"error": "Request failed"}

    with pytest.raises(RuntimeError, match="exploded"):
        await client.get("/_test/exploded")


@pytest.mark.asyncio
async def test_unhandled_handler_returns_the_exception_text() -> None:
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/x",
        "raw_path": b"/x",
        "query_string": b"",
        "headers": [],
        "client": ("test", 123),
        "server": ("test", 80),
    }
    response = await ErrorHandlers().unhandled_error(Request(scope), RuntimeError("exploded"))
    assert response.status_code == 500
    assert json.loads(response.body) == {"error": "exploded"}


@pytest.mark.asyncio
async def test_rejected_uploads_use_the_client_extraction_handler(
    client: httpx.AsyncClient,
    tika_mock: respx.MockRouter,
    caplog: pytest.LogCaptureFixture,
) -> None:
    empty = await client.post(CV, files={"file": ("notes.txt", b"  \n", "text/plain")})
    binary = await client.post(CV, files={"file": ("notes.txt", b"\xff", "text/plain")})
    assert empty.status_code == 400
    assert empty.json()["error"] == "Extraction produced no text"
    assert binary.status_code == 400
    assert "UTF-8" in binary.json()["error"]

    tika_mock.put("http://tika.test/tika").respond(400)
    refused = await client.post(CV, files={"file": ("resume.pdf", build_resume_pdf(), "application/pdf")})
    assert refused.status_code == 400
    assert "Tika server error" in refused.json()["error"]

    tika_mock.put("http://tika.test/tika").respond(500)
    with caplog.at_level(logging.ERROR):
        failed = await client.post(CV, files={"file": ("resume.pdf", build_resume_pdf(), "application/pdf")})
    assert failed.status_code == 502
    assert "Extraction failed" in caplog.text
