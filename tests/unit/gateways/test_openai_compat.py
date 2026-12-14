"""OpenAI-compatible gateway tests using a mocked HTTP transport."""

import json
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

import httpx
import pytest
from pydantic import SecretStr

from aitos.gateways.llm import ProviderInfo
from aitos.gateways.openai_compat import OpenAICompatGateway

pytestmark = pytest.mark.unit

SECRET = "sk-test-9f3a2c7b"
_BASE = "http://llm.example/root/"


def _assert_secret_hidden(
    secret: str,
    caplog: pytest.LogCaptureFixture,
    exc: BaseException | None = None,
) -> None:
    """Fail when ``secret`` appears in logs or in an exception chain."""
    assert secret not in caplog.text
    for record in caplog.records:
        assert secret not in record.getMessage()
        assert secret not in str(record.args)
        if record.exc_info is not None and record.exc_info[1] is not None:
            assert secret not in str(record.exc_info[1])
    seen: set[int] = set()

    def walk(current: BaseException | None) -> None:
        if current is None or id(current) in seen:
            return
        seen.add(id(current))
        assert secret not in str(current)
        assert secret not in repr(current)
        request = getattr(current, "request", None)
        headers = getattr(request, "headers", None)
        if headers is not None:
            assert secret not in str(headers)
        walk(current.__cause__)
        walk(current.__context__)

    walk(exc)


def _recording_handler(
    requests: list[httpx.Request],
    status: int,
    payload: dict[str, object],
) -> Callable[[httpx.Request], httpx.Response]:
    """Return a transport handler that stores the request and a JSON body."""

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(status, json=payload)

    return handler


@asynccontextmanager
async def _gateway(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    api_key: SecretStr | None = None,
    remote: bool = True,
    label: str = "OpenAI-compatible",
) -> AsyncIterator[OpenAICompatGateway]:
    """Yield a gateway bound to ``handler`` and close the HTTP client."""
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    gateway = OpenAICompatGateway(
        _BASE,
        label=label,
        remote=remote,
        api_key=api_key,
        timeout=5,
        client=client,
    )
    try:
        yield gateway
    finally:
        await client.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("remote", "label"),
    [(True, "OpenAI-compatible"), (False, "Local llama.cpp")],
)
async def test_list_models_maps_ids_and_the_provider_remote_flag(
    caplog: pytest.LogCaptureFixture,
    remote: bool,
    label: str,
) -> None:
    caplog.set_level(logging.DEBUG)
    requests: list[httpx.Request] = []
    handler = _recording_handler(
        requests,
        200,
        {
            "data": [
                {"id": "gpt-test", "object": "model"},
                {"id": "gpt-other"},
                {"object": "model"},
                "not-a-model",
            ]
        },
    )
    async with _gateway(
        handler,
        api_key=SecretStr(SECRET),
        remote=remote,
        label=label,
    ) as gateway:
        listed = await gateway.list_models()
        assert gateway.info == ProviderInfo(
            id="openai-compatible",
            label=label,
            kind="openai-compatible",
            remote=remote,
            can_pull=False,
            can_delete=False,
            base_url=_BASE.rstrip("/"),
        )

    assert listed == [
        {"name": "gpt-test", "remote": remote},
        {"name": "gpt-other", "remote": remote},
    ]
    assert "size" not in listed[0]
    assert "modified_at" not in listed[0]
    request = requests[0]
    assert request.method == "GET"
    assert str(request.url) == "http://llm.example/root/v1/models"
    assert request.content == b""
    assert request.headers["authorization"] == f"Bearer {SECRET}"
    _assert_secret_hidden(SECRET, caplog)


@pytest.mark.asyncio
async def test_generate_posts_one_user_message(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    requests: list[httpx.Request] = []
    handler = _recording_handler(
        requests,
        200,
        {"choices": [{"message": {"role": "assistant", "content": "The resume matches."}}]},
    )
    async with _gateway(handler, api_key=SecretStr(SECRET)) as gateway:
        text = await gateway.generate("gpt-test", "score this resume")

    assert text == "The resume matches."
    request = requests[0]
    assert request.method == "POST"
    assert str(request.url) == "http://llm.example/root/v1/chat/completions"
    assert json.loads(request.content) == {
        "model": "gpt-test",
        "messages": [{"role": "user", "content": "score this resume"}],
        "stream": False,
    }
    assert SECRET.encode() not in request.content
    assert request.headers["authorization"] == f"Bearer {SECRET}"
    _assert_secret_hidden(SECRET, caplog)


@pytest.mark.asyncio
async def test_generate_joins_text_parts(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    requests: list[httpx.Request] = []
    handler = _recording_handler(
        requests,
        200,
        {
            "choices": [
                {
                    "message": {
                        "content": [
                            {"type": "text", "text": "Hello"},
                            {"type": "image_url", "image_url": {"url": "http://img.example/a"}},
                            " ",
                            {"type": "text", "text": "world"},
                        ]
                    }
                }
            ],
            "echo": SECRET,
        },
    )
    async with _gateway(handler, api_key=SecretStr(SECRET)) as gateway:
        text = await gateway.generate("gpt-test", "say hello")

    assert text == "Hello world"
    _assert_secret_hidden(SECRET, caplog)


@pytest.mark.asyncio
async def test_unauthorized_response_omits_the_api_key(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            401,
            headers={"X-Api-Key-Echo": SECRET},
            json={"error": {"message": SECRET}},
        )

    async with _gateway(handler, api_key=SecretStr(SECRET)) as gateway:
        with pytest.raises(RuntimeError, match="unauthorized") as caught:
            await gateway.generate("gpt-test", "score this resume")

    assert requests[0].headers["authorization"] == f"Bearer {SECRET}"
    _assert_secret_hidden(SECRET, caplog, caught.value)


@pytest.mark.asyncio
async def test_timeout_omits_the_api_key(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        raise httpx.ReadTimeout("The read operation timed out")

    async with _gateway(handler, api_key=SecretStr(SECRET)) as gateway:
        with pytest.raises(RuntimeError, match="timed out") as caught:
            await gateway.generate("gpt-test", "score this resume")

    assert requests[0].headers["authorization"] == f"Bearer {SECRET}"
    _assert_secret_hidden(SECRET, caplog, caught.value)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [{}, {"choices": []}, {"choices": None}, {"choices": "nope"}],
)
async def test_empty_choices_omits_the_api_key(
    caplog: pytest.LogCaptureFixture,
    payload: dict[str, object],
) -> None:
    caplog.set_level(logging.DEBUG)
    requests: list[httpx.Request] = []
    handler = _recording_handler(requests, 200, {**payload, "echo": SECRET})
    async with _gateway(handler, api_key=SecretStr(SECRET)) as gateway:
        with pytest.raises(RuntimeError, match="No choices") as caught:
            await gateway.generate("gpt-test", "score this resume")

    assert requests[0].headers["authorization"] == f"Bearer {SECRET}"
    _assert_secret_hidden(SECRET, caplog, caught.value)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("message", "match"),
    [
        ({"role": "assistant"}, "No content"),
        ({"content": None}, "No content"),
        ({"content": ""}, "No response"),
        ({"content": " \n\t"}, "No response"),
        ({"content": [{"type": "text", "text": "  "}]}, "No response"),
        ({"content": []}, "No response"),
    ],
)
async def test_missing_or_blank_content_omits_the_api_key(
    caplog: pytest.LogCaptureFixture,
    message: dict[str, object],
    match: str,
) -> None:
    caplog.set_level(logging.DEBUG)
    requests: list[httpx.Request] = []
    handler = _recording_handler(
        requests,
        200,
        {"choices": [{"message": message}], "echo": SECRET},
    )
    async with _gateway(handler, api_key=SecretStr(SECRET)) as gateway:
        with pytest.raises(RuntimeError, match=match) as caught:
            await gateway.generate("gpt-test", "score this resume")

    _assert_secret_hidden(SECRET, caplog, caught.value)


@pytest.mark.asyncio
@pytest.mark.parametrize("api_key", [None, SecretStr(""), SecretStr("  \n")])
async def test_blank_api_key_omits_the_authorization_header(api_key: SecretStr | None) -> None:
    requests: list[httpx.Request] = []
    handler = _recording_handler(requests, 200, {"data": [{"id": "gpt-test"}]})
    async with _gateway(handler, api_key=api_key) as gateway:
        listed = await gateway.list_models()

    assert listed == [{"name": "gpt-test", "remote": True}]
    assert "authorization" not in requests[0].headers


@pytest.mark.asyncio
async def test_healthy_follows_list_models(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    ok_requests: list[httpx.Request] = []
    ok_handler = _recording_handler(ok_requests, 200, {"data": [{"id": "gpt-test"}]})
    async with _gateway(ok_handler, api_key=SecretStr(SECRET)) as gateway:
        assert await gateway.healthy() is True

    denied_requests: list[httpx.Request] = []
    denied_handler = _recording_handler(
        denied_requests,
        401,
        {"error": {"message": SECRET}},
    )
    async with _gateway(denied_handler, api_key=SecretStr(SECRET)) as gateway:
        assert await gateway.healthy() is False

    assert ok_requests[0].headers["authorization"] == f"Bearer {SECRET}"
    assert denied_requests[0].headers["authorization"] == f"Bearer {SECRET}"
    _assert_secret_hidden(SECRET, caplog)


@pytest.mark.asyncio
async def test_aclose_closes_only_a_client_this_gateway_created() -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"data": []}))
    client = httpx.AsyncClient(transport=transport)
    borrowed = OpenAICompatGateway("http://llm.example", client=client)
    await borrowed.aclose()
    assert client.is_closed is False
    await client.aclose()

    owned = OpenAICompatGateway("http://llm.example", timeout=1)
    assert owned._client.is_closed is False
    await owned.aclose()
    assert owned._client.is_closed is True
