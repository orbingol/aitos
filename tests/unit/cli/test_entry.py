"""Process entry points and the CLI client builders."""

import asyncio
import importlib
import os
import runpy
import subprocess
import sys
from importlib.metadata import version

import pytest

from aitos.cli.app import build_extractor, build_ollama, build_tika_client, main
from aitos.gateways.ollama import OllamaGateway
from aitos.gateways.tika import TikaClient
from aitos.services.extractor import ExtractorService
from tests._helpers.cli import invoke

pytestmark = pytest.mark.unit

_SECRET = "sk-test-DoNotPrint-91c4"


def test_main_prints_the_version_and_exits(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", _SECRET)
    monkeypatch.setattr(sys, "argv", ["aitos", "--version"])

    with pytest.raises(SystemExit) as raised:
        main()

    captured = capsys.readouterr()
    assert raised.value.code in (0, None)
    assert version("aitos") in captured.out
    assert _SECRET not in captured.out + captured.err


def test_importing_the_module_does_not_start_the_cli() -> None:
    module = importlib.import_module("aitos.cli.__main__")

    assert module.main is main


def test_module_entry_calls_main(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", _SECRET)
    monkeypatch.setattr(sys, "argv", ["aitos", "--version"])
    sys.modules.pop("aitos.cli.__main__", None)

    with pytest.raises(SystemExit) as raised:
        runpy.run_module("aitos.cli", run_name="__main__")

    captured = capsys.readouterr()
    assert raised.value.code in (0, None)
    assert version("aitos") in captured.out
    assert _SECRET not in captured.out + captured.err


def test_python_module_prints_help_without_a_provider_key() -> None:
    env = os.environ.copy()
    env["OPENAI_API_KEY"] = _SECRET
    env["OPENAI_COMPAT_API_KEY_FILE"] = "/tmp/openai_compat_api_key"

    completed = subprocess.run(
        [sys.executable, "-m", "aitos.cli", "--help"],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )

    assert completed.returncode == 0
    assert "analyze" in completed.stdout
    assert "generate" in completed.stdout
    assert "setup" in completed.stdout
    assert "config" in completed.stdout
    assert "db" in completed.stdout
    assert "serve" in completed.stdout
    assert _SECRET not in completed.stdout + completed.stderr


def test_config_and_db_help_exit_0() -> None:
    config = invoke("config", "--help")
    database = invoke("db", "--help")

    assert config.exit_code == 0
    assert "show" in config.stdout
    assert database.exit_code == 0
    assert "check" in database.stdout
    assert "create" in database.stdout
    assert "upgrade" in database.stdout
    assert _SECRET not in config.output + database.output


def test_client_builders_return_the_gateways() -> None:
    tika = build_tika_client("http://tika.example/", 1500)
    extractor = build_extractor("http://tika.example/", 2500, "local")
    gateway = build_ollama("http://ollama.example")

    assert isinstance(tika, TikaClient)
    assert isinstance(extractor, ExtractorService)
    assert extractor._tika is not tika
    assert isinstance(extractor._tika, TikaClient)
    assert isinstance(gateway, OllamaGateway)
    assert gateway.base_url == "http://ollama.example"
    asyncio.run(tika.aclose())
    asyncio.run(extractor._tika.aclose())
    asyncio.run(gateway.aclose())
