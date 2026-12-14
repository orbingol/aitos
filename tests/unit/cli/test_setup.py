"""Setup command with a temporary home and a fake Ollama gateway."""

import asyncio
import os
from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

from aitos.cli import setup
from aitos.cli.app import app
from aitos.cli.paths import config_dir, data_dir, user_env_file
from aitos.gateways.ollama import OllamaGateway
from aitos.gateways.tika import TikaClient

pytestmark = pytest.mark.unit

_RUNNER = CliRunner()
_SECRET = "sk-test-DoNotPrint-91c4"

# Sorted prompt YAML names (PromptTemplate.full_model), then catalog order.
# recommended-models.yaml is not a prompt. gemma4:e2b is shared by two prompts and the catalog.
_ALL_MODELS = [
    "gemma4:e2b",
    "gpt-oss:latest",
    "qwen3:latest",
    "gemma4:e4b",
    "gemma4:31b",
    "qwen3.5:35b",
    "qwen4:35b-a3b",
    "inkling-2-mini:26b-a5b",
    "gpt-oss:20b",
    "deepseek-r1:14b",
]
_DEFAULT_ENV = "OLLAMA_URL=http://localhost:11434\nTIKA_URL=http://localhost:9998\n"
_SETTINGS_ENV = (
    "TIKA_URL",
    "TIKA_TIMEOUT_MS",
    "TIKA_ENABLE",
    "OLLAMA_URL",
    "OLLAMA_MLX",
    "OLLAMA_NUM_CTX",
    "OPENAI_COMPAT_URL",
    "OPENAI_COMPAT_LABEL",
    "OPENAI_COMPAT_REMOTE",
    "OPENAI_COMPAT_API_KEY_FILE",
    "LLM_TIMEOUT_S",
    "AITOS_PROMPTS_DIR",
    "PROMPTS_DIR",
)


class FakeOllama:
    """In-memory Ollama gateway. It never touches the network."""

    def __init__(
        self,
        *,
        up: bool,
        installed: list[str] | None = None,
        models: list[dict[str, object]] | None = None,
        pull_error: Exception | None = None,
    ) -> None:
        self.up = up
        self.installed = list(installed or [])
        self._models = models
        self.pull_error = pull_error
        self.pulled: list[str] = []
        self.listed = False
        self.closed = False
        self.healthy_calls = 0
        self.seen_url: str | None = None

    async def healthy(self) -> bool:
        self.healthy_calls += 1
        return self.up

    async def list_models(self) -> list[dict[str, object]]:
        self.listed = True
        if not self.up:
            raise AssertionError("list_models called while Ollama is down")
        if self._models is not None:
            return self._models
        return [{"name": name} for name in self.installed]

    async def pull(self, name: str) -> str:
        if self.pull_error is not None:
            raise self.pull_error
        if not self.up:
            raise AssertionError("pull called while Ollama is down")
        self.pulled.append(name)
        return "success"

    async def aclose(self) -> None:
        self.closed = True


class FakeTika:
    """In-memory Tika client. It never touches the network."""

    def __init__(self, *, up: bool = True) -> None:
        self.up = up
        self.checked = False
        self.closed = False
        self.seen_url: str | None = None
        self.seen_timeout_ms: int | None = None

    async def healthy(self) -> bool:
        self.checked = True
        return self.up

    async def aclose(self) -> None:
        self.closed = True


def test_check_with_ollama_up_exits_0_without_writing_or_pulling(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _isolate(tmp_path, monkeypatch)
    ollama, tika = _patch_clients(monkeypatch, ollama_up=True)
    _forbid_confirm(monkeypatch)

    assert setup.setup_command(check=True) is None

    text = _output(capsys)
    assert f"Config directory: {config_dir()}" in text
    assert f"Data directory: {data_dir()}" in text
    assert "Ollama is reachable" in text
    assert "gemma4:e2b is not installed." in text
    assert "several gigabytes" in text
    assert ollama.healthy_calls == 1
    assert ollama.listed
    assert ollama.closed
    assert ollama.pulled == []
    assert tika.checked
    assert tika.closed
    assert not user_env_file().exists()
    assert not config_dir().exists()
    assert not data_dir().exists()


def test_check_with_ollama_down_exits_1(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _isolate(tmp_path, monkeypatch)
    ollama, tika = _patch_clients(monkeypatch, ollama_up=False)
    _forbid_confirm(monkeypatch)

    with pytest.raises(typer.Exit) as raised:
        setup.setup_command(check=True)

    assert raised.value.exit_code == 1
    text = _output(capsys)
    assert "Ollama" in text
    assert f"Config directory: {config_dir()}" in text
    assert f"Data directory: {data_dir()}" in text
    assert "Ollama.app" in text
    assert "brew install ollama" in text
    assert "https://ollama.com/download/linux" in text
    assert "docker run -d -p 11434:11434 -v ollama:/root/.ollama ollama/ollama" in text
    assert ollama.healthy_calls == 1
    assert not ollama.listed
    assert ollama.closed
    assert ollama.pulled == []
    assert tika.checked
    assert not user_env_file().exists()
    assert not config_dir().exists()


def test_declining_confirmations_writes_nothing_and_pulls_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _isolate(tmp_path, monkeypatch)
    ollama, _tika = _patch_clients(monkeypatch, ollama_up=True)
    calls: list[str] = []

    def confirm(message: str, **_kwargs: object) -> bool:
        calls.append(message)
        return False

    monkeypatch.setattr(setup.typer, "confirm", confirm)

    assert setup.setup_command() is None

    pull_prompts = [message for message in calls if message.startswith("Pull ")]
    assert any(message.startswith("Write ") for message in calls)
    assert [message.split("?", 1)[0].removeprefix("Pull ") for message in pull_prompts] == _ALL_MODELS
    assert all("gigabytes" in message for message in pull_prompts)
    assert ollama.pulled == []
    assert not user_env_file().exists()
    assert not config_dir().exists()


def test_yes_writes_env_file_and_pulls_missing_models(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _isolate(tmp_path, monkeypatch)
    ollama, tika = _patch_clients(monkeypatch, ollama_up=True, installed=["gemma4:e2b"])
    _forbid_confirm(monkeypatch)

    setup.setup_command(yes=True)

    text = _output(capsys)
    assert user_env_file().read_text(encoding="utf-8") == _DEFAULT_ENV
    assert ollama.pulled == [name for name in _ALL_MODELS if name != "gemma4:e2b"]
    assert "gemma4:e2b is installed." in text
    assert "gpt-oss:latest is not installed." in text
    assert "several gigabytes" in text
    assert ollama.seen_url == "http://localhost:11434"
    assert tika.seen_url == "http://localhost:9998"
    assert tika.seen_timeout_ms == 10_000
    assert not data_dir().exists()


def test_model_limits_which_models_are_pulled(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _isolate(tmp_path, monkeypatch)
    ollama, _tika = _patch_clients(monkeypatch, ollama_up=True, installed=["gemma4:e2b"])
    _forbid_confirm(monkeypatch)

    setup.setup_command(
        yes=True,
        models=["deepseek-r1:14b", "gemma4:e2b", "qwen3:latest", "not-a-model"],
    )

    assert ollama.pulled == ["deepseek-r1:14b", "qwen3:latest"]
    text = _output(capsys)
    assert "not-a-model is not listed in the prompts or the model catalog." in text
    assert "gpt-oss:latest" not in ollama.pulled


def test_existing_env_file_is_not_overwritten_unless_confirmed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _isolate(tmp_path, monkeypatch)
    env_file = user_env_file()
    env_file.parent.mkdir(parents=True)
    original = "# keep\nOLLAMA_URL=http://original.example/ollama\nTIKA_URL=http://original.example/tika\n"
    rewritten = "OLLAMA_URL=http://original.example/ollama\nTIKA_URL=http://original.example/tika\n"
    env_file.write_text(original, encoding="utf-8")
    ollama, _tika = _patch_clients(monkeypatch, ollama_up=True)
    accepted = {"value": False}

    def confirm(_message: str, **_kwargs: object) -> bool:
        return accepted["value"]

    monkeypatch.setattr(setup.typer, "confirm", confirm)
    setup.setup_command()
    assert env_file.read_text(encoding="utf-8") == original
    assert ollama.pulled == []

    accepted["value"] = True
    setup.setup_command()
    assert env_file.read_text(encoding="utf-8") == rewritten
    assert ollama.pulled == _ALL_MODELS

    env_file.write_text(original, encoding="utf-8")
    pulled = list(ollama.pulled)
    _forbid_confirm(monkeypatch)
    setup.setup_command(check=True, yes=True)
    assert env_file.read_text(encoding="utf-8") == original
    assert ollama.pulled == pulled
    assert not data_dir().exists()


def test_ollama_down_with_yes_writes_env_and_does_not_pull(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _isolate(tmp_path, monkeypatch)
    ollama, tika = _patch_clients(monkeypatch, ollama_up=False)
    _forbid_confirm(monkeypatch)

    assert setup.setup_command(yes=True) is None

    text = _output(capsys)
    assert user_env_file().read_text(encoding="utf-8") == _DEFAULT_ENV
    assert ollama.pulled == []
    assert not ollama.listed
    assert "brew install ollama" in text
    assert "https://ollama.com/download/linux" in text
    assert "docker run -d -p 11434:11434 -v ollama:/root/.ollama ollama/ollama" in text
    assert "Tika is reachable" in text
    assert "apache/tika" not in text
    assert tika.checked


def test_tika_down_prints_optional_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _isolate(tmp_path, monkeypatch)
    ollama, tika = _patch_clients(monkeypatch, ollama_up=True, tika_up=False)
    _forbid_confirm(monkeypatch)

    assert setup.setup_command(check=True) is None

    text = _output(capsys)
    assert "Tika is optional. --extractor auto falls back to the local reader." in text
    assert "docker run -d -p 9998:9998 apache/tika:latest-full" in text
    assert tika.checked
    assert tika.closed
    assert ollama.pulled == []
    assert not user_env_file().exists()


class _ProviderInfo:
    def __init__(self, provider_id: str, label: str) -> None:
        self.id = provider_id
        self.label = label
        self.kind = provider_id
        self.remote = provider_id != "ollama"
        self.can_pull = provider_id == "ollama"
        self.can_delete = provider_id == "ollama"


class _ReachableProvider:
    def __init__(self, provider_id: str, label: str, *, up: bool) -> None:
        self.info = _ProviderInfo(provider_id, label)
        self.up = up
        self.healthy_calls = 0
        self.closed = False

    async def healthy(self) -> bool:
        self.healthy_calls += 1
        return self.up

    async def generate(self, model: str, prompt: str) -> str:
        return ""

    async def list_models(self) -> list[dict[str, str]]:
        return []

    async def aclose(self) -> None:
        self.closed = True


class _FakeRegistry:
    def __init__(self, providers: list[_ReachableProvider]) -> None:
        self._providers = providers
        self.seen_client: object | None = None

    def get(self, provider_id: str) -> _ReachableProvider:
        for provider in self._providers:
            if provider.info.id == provider_id:
                return provider
        raise AssertionError(provider_id)

    def all(self) -> list[_ReachableProvider]:
        return list(self._providers)

    @property
    def default(self) -> _ReachableProvider:
        return self._providers[0]


def test_setup_output_never_prints_the_api_key(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _isolate(tmp_path, monkeypatch)
    ollama, tika = _patch_clients(monkeypatch, ollama_up=True)
    _forbid_confirm(monkeypatch)
    secret = "sk-test-DoNotPrint-91c4"
    key_file = tmp_path / "secrets" / "openai_compat_api_key"
    key_file.parent.mkdir()
    key_file.write_text(f"  {secret}\n", encoding="utf-8")
    monkeypatch.setenv("OPENAI_COMPAT_URL", "http://compat.example/v1")
    monkeypatch.setenv("OPENAI_COMPAT_LABEL", "Lab LLM")
    monkeypatch.setenv("OPENAI_COMPAT_API_KEY_FILE", str(key_file))
    monkeypatch.setenv("OPENAI_API_KEY", secret)
    listed = _ReachableProvider("ollama", "Ollama", up=True)
    compat = _ReachableProvider("openai-compatible", "Lab LLM", up=False)
    registry = _FakeRegistry([listed, compat])

    def registry_factory(settings: object, client: object) -> _FakeRegistry:
        registry.seen_client = client
        return registry

    monkeypatch.setattr(setup, "build_registry", registry_factory)

    setup.setup_command(yes=True)

    text = _output(capsys)
    assert secret not in text
    assert "Traceback" not in text
    assert key_file.read_text(encoding="utf-8").strip() == secret
    assert user_env_file().read_text(encoding="utf-8") == _DEFAULT_ENV
    assert secret not in user_env_file().read_text(encoding="utf-8")
    assert "Ollama is reachable" in text
    assert "Provider ollama (Ollama): reachable." in text
    assert "Provider openai-compatible (Lab LLM): not reachable. URL: http://compat.example/v1." in text
    assert f"OpenAI-compatible API key file: {key_file}" in text
    assert ollama.healthy_calls == 1
    assert listed.healthy_calls == 0
    assert compat.healthy_calls == 1
    assert compat.closed
    assert ollama.closed
    assert tika.checked
    assert registry.seen_client is ollama
    assert not (config_dir() / "secrets" / "openai_compat_api_key").exists()


def test_setup_suggests_a_key_path_without_creating_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _isolate(tmp_path, monkeypatch)
    _patch_clients(monkeypatch, ollama_up=True)
    _forbid_confirm(monkeypatch)
    monkeypatch.setenv("OPENAI_COMPAT_URL", "http://compat.example/v1")
    monkeypatch.delenv("OPENAI_COMPAT_API_KEY_FILE", raising=False)
    compat = _ReachableProvider("openai-compatible", "OpenAI-compatible", up=False)
    registry = _FakeRegistry([_ReachableProvider("ollama", "Ollama", up=True), compat])
    monkeypatch.setattr(setup, "build_registry", lambda _settings, _client: registry)

    setup.setup_command(check=True)

    text = _output(capsys)
    hint = "A suggested path is $XDG_CONFIG_HOME/aitos/secrets/openai_compat_api_key, or under AITOS_HOME."
    assert hint in text
    assert compat.healthy_calls == 1
    assert not (config_dir() / "secrets").exists()
    assert not user_env_file().exists()


def _isolate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    home.mkdir()
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("AITOS_HOME", str(tmp_path / "aitos-home"))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    names = {name.upper() for name in _SETTINGS_ENV}
    for key in list(os.environ):
        if key.upper() in names:
            monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(work)


def _patch_clients(
    monkeypatch: pytest.MonkeyPatch,
    *,
    ollama_up: bool,
    installed: list[str] | None = None,
    tika_up: bool = True,
    models: list[dict[str, object]] | None = None,
    pull_error: Exception | None = None,
) -> tuple[FakeOllama, FakeTika]:
    ollama = FakeOllama(up=ollama_up, installed=installed, models=models, pull_error=pull_error)
    tika = FakeTika(up=tika_up)

    def gateway_factory(base_url: str) -> FakeOllama:
        ollama.seen_url = base_url
        return ollama

    def client_factory(base_url: str, timeout_ms: int) -> FakeTika:
        tika.seen_url = base_url
        tika.seen_timeout_ms = timeout_ms
        return tika

    monkeypatch.setattr(setup, "build_ollama_gateway", gateway_factory)
    monkeypatch.setattr(setup, "build_tika_client", client_factory)
    return ollama, tika


def _forbid_confirm(monkeypatch: pytest.MonkeyPatch) -> None:
    def confirm(*_args: object, **_kwargs: object) -> bool:
        raise AssertionError("typer.confirm should not be called")

    monkeypatch.setattr(setup.typer, "confirm", confirm)


def _output(capsys: pytest.CaptureFixture[str]) -> str:
    captured = capsys.readouterr()
    return captured.out + captured.err


def test_setup_check_exit_code_follows_ollama(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _isolate(tmp_path, monkeypatch)
    _patch_clients(monkeypatch, ollama_up=False)
    _forbid_confirm(monkeypatch)

    down = _RUNNER.invoke(app, ["setup", "--check"])

    assert down.exit_code == 1
    assert "Ollama is not reachable" in down.stdout
    assert _SECRET not in down.stdout + down.stderr

    _patch_clients(monkeypatch, ollama_up=True)
    up = _RUNNER.invoke(app, ["setup", "--check"])

    assert up.exit_code == 0
    assert "Ollama is reachable" in up.stdout


def test_setup_without_check_exits_0_when_ollama_is_down(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _isolate(tmp_path, monkeypatch)
    ollama, _tika = _patch_clients(monkeypatch, ollama_up=False)
    _forbid_confirm(monkeypatch)

    result = _RUNNER.invoke(app, ["setup", "--yes"])

    assert result.exit_code == 0
    assert ollama.pulled == []
    assert user_env_file().is_file()
    assert "Ollama is not reachable" in result.stdout


def test_provider_health_errors_omit_the_api_key(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    _isolate(tmp_path, monkeypatch)
    _patch_clients(monkeypatch, ollama_up=True)
    _forbid_confirm(monkeypatch)
    key_file = tmp_path / "secrets" / "openai_compat_api_key"
    key_file.parent.mkdir()
    key_file.write_text(f"{_SECRET}\n", encoding="utf-8")
    monkeypatch.setenv("OPENAI_COMPAT_URL", "http://compat.example/v1")
    monkeypatch.setenv("OPENAI_COMPAT_API_KEY_FILE", str(key_file))
    monkeypatch.setenv("OPENAI_API_KEY", _SECRET)

    class Silent:
        def __init__(self, provider_id: str, label: str, *, up: bool, explode: bool) -> None:
            self.info = _ProviderInfo(provider_id, label)
            self.up = up
            self.explode = explode
            self.healthy_calls = 0

        async def healthy(self) -> bool:
            self.healthy_calls += 1
            if self.explode:
                raise RuntimeError(f"rejected {_SECRET}")
            return self.up

        async def generate(self, _model: str, _prompt: str) -> str:
            return ""

    compat = Silent("openai-compatible", "Lab LLM", up=False, explode=True)
    extra = Silent("extra", "Extra", up=True, explode=False)
    registry = _FakeRegistry([_ReachableProvider("ollama", "Ollama", up=True), compat, extra])
    monkeypatch.setattr(setup, "build_registry", lambda _settings, _client: registry)

    result = _RUNNER.invoke(app, ["setup", "--check"])

    text = result.stdout + result.stderr + caplog.text
    assert result.exit_code == 0
    assert _SECRET not in text
    assert "Traceback" not in text
    assert "Provider openai-compatible (Lab LLM): not reachable. URL: http://compat.example/v1." in result.stdout
    assert "Provider extra (Extra): reachable." in result.stdout
    assert "URL:" not in result.stdout.split("Provider extra", 1)[1]
    assert f"OpenAI-compatible API key file: {key_file}" in result.stdout
    assert compat.healthy_calls == 1
    assert extra.healthy_calls == 1
    assert key_file.read_text(encoding="utf-8").strip() == _SECRET
    captured = _output(capsys)
    assert _SECRET not in captured


def test_key_file_path_is_printed_when_the_provider_is_unset(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _isolate(tmp_path, monkeypatch)
    _patch_clients(monkeypatch, ollama_up=True)
    _forbid_confirm(monkeypatch)
    key_file = tmp_path / "secrets" / "openai_compat_api_key"
    key_file.parent.mkdir()
    key_file.write_text(f"  {_SECRET}\n", encoding="utf-8")
    monkeypatch.setenv("OPENAI_COMPAT_API_KEY_FILE", str(key_file))
    monkeypatch.delenv("OPENAI_COMPAT_URL", raising=False)

    result = _RUNNER.invoke(app, ["setup", "--check"])

    text = result.stdout + result.stderr + caplog.text
    assert result.exit_code == 0
    assert _SECRET not in text
    assert f"OpenAI-compatible API key file: {key_file}" in result.stdout
    assert "API key file is unset" not in result.stdout
    assert key_file.read_text(encoding="utf-8").strip() == _SECRET


def test_model_filters_skip_blanks_duplicates_and_bad_prompts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _isolate(tmp_path, monkeypatch)
    prompts = tmp_path / "prompts"
    prompts.mkdir()
    (prompts / "bad.yaml").write_text("model: skipped\n", encoding="utf-8")
    (prompts / "dup.yaml").write_text("model: shared\ntag: latest\nprompt: hi\n", encoding="utf-8")
    (prompts / "ok.yaml").write_text("model: shared\ntag: latest\nprompt: hi\n", encoding="utf-8")
    (prompts / "recommended-models.yaml").write_text(
        "models:\n  - name: shared\n    alt:\n      - apple: apple-shared\n  - name: catalog-only\n    alt:\n      - apple: apple-catalog\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("AITOS_PROMPTS_DIR", str(prompts))
    monkeypatch.setenv("OLLAMA_MLX", "true")
    ollama, _tika = _patch_clients(
        monkeypatch,
        ollama_up=True,
        models=[{"name": ""}, {"name": None}, {"size": 1}, {"name": "shared:latest"}],
    )
    _forbid_confirm(monkeypatch)

    setup.setup_command(
        check=True,
        models=[" shared:latest ", "shared:latest", "", "   ", "apple-catalog", "nope", "nope"],
    )

    text = _output(capsys)
    assert ollama.pulled == []
    assert text.count("nope is not listed in the prompts or the model catalog.") == 1
    assert "shared:latest is installed." in text
    assert "apple-catalog is not installed." in text
    assert "apple-shared" not in text
    assert "skipped" not in text


def test_collect_models_skips_a_blank_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = tmp_path / "prompts"
    prompts.mkdir()
    (prompts / "a.yaml").write_text("model: kept\ntag: latest\nprompt: hi\n", encoding="utf-8")

    class Blank:
        full_model = ""

    monkeypatch.setattr(setup, "load_prompt", lambda _path: Blank())

    assert setup._collect_models(prompts, mlx=False) == []
    assert setup._collect_models(tmp_path / "missing", mlx=False) == []


def test_setup_pull_failure_exits_1(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _isolate(tmp_path, monkeypatch)
    _patch_clients(monkeypatch, ollama_up=True, pull_error=RuntimeError("pull failed"))
    _forbid_confirm(monkeypatch)

    result = _RUNNER.invoke(app, ["setup", "--yes", "--model", "gemma4:31b"])

    assert result.exit_code == 1
    assert result.exception is not None
    assert "pull failed" in str(result.exception)
    assert _SECRET not in result.stdout + result.stderr


def test_setup_tika_failure_exits_1(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _isolate(tmp_path, monkeypatch)
    _ollama, tika = _patch_clients(monkeypatch, ollama_up=True)
    _forbid_confirm(monkeypatch)

    async def explode() -> bool:
        tika.checked = True
        raise RuntimeError("tika exploded")

    tika.healthy = explode

    result = _RUNNER.invoke(app, ["setup", "--check"])

    assert result.exit_code == 1
    assert result.exception is not None
    assert "tika exploded" in str(result.exception)
    assert tika.checked
    assert _SECRET not in result.stdout + result.stderr


def test_setup_exits_1_when_the_env_file_cannot_be_written(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _isolate(tmp_path, monkeypatch)
    _patch_clients(monkeypatch, ollama_up=True)
    _forbid_confirm(monkeypatch)
    config = config_dir()
    config.parent.mkdir(parents=True)
    config.write_text("not-a-directory", encoding="utf-8")

    result = _RUNNER.invoke(app, ["setup", "--yes"])

    assert result.exit_code == 1
    assert result.exception is not None
    assert not user_env_file().exists()
    assert _SECRET not in result.stdout + result.stderr


async def test_setup_check_runs_when_a_loop_is_already_running(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _isolate(tmp_path, monkeypatch)
    ollama, tika = _patch_clients(monkeypatch, ollama_up=True)
    _forbid_confirm(monkeypatch)

    assert setup.setup_command(check=True) is None

    assert ollama.healthy_calls == 1
    assert ollama.closed
    assert tika.checked
    assert tika.closed


async def test_setup_check_propagates_errors_from_the_worker_thread(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _isolate(tmp_path, monkeypatch)
    ollama, _tika = _patch_clients(monkeypatch, ollama_up=True)
    _forbid_confirm(monkeypatch)

    async def explode() -> bool:
        raise RuntimeError("ollama exploded")

    ollama.healthy = explode

    with pytest.raises(RuntimeError, match="ollama exploded"):
        setup.setup_command(check=True)


def test_run_in_thread_reports_a_thread_that_did_not_finish(monkeypatch: pytest.MonkeyPatch) -> None:
    class Idle:
        def start(self) -> None:
            return None

        def join(self) -> None:
            return None

    monkeypatch.setattr(setup.threading, "Thread", lambda target: Idle())
    coro = asyncio.sleep(0)
    try:
        with pytest.raises(RuntimeError, match="setup task did not finish"):
            setup._run_in_thread(coro)
    finally:
        coro.close()


def test_setup_client_builders_return_the_gateways() -> None:
    gateway = setup.build_ollama_gateway("http://ollama.example")
    client = setup.build_tika_client("http://tika.example/", 1500)

    assert isinstance(gateway, OllamaGateway)
    assert gateway.base_url == "http://ollama.example"
    assert isinstance(client, TikaClient)
    asyncio.run(gateway.aclose())
    asyncio.run(client.aclose())
