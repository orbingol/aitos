"""Setup command with a temporary home and a fake Ollama gateway."""

import os
from pathlib import Path

import pytest
import typer

from aitos.cli import setup
from aitos.cli.paths import config_dir, data_dir, user_env_file

pytestmark = pytest.mark.unit

# Sorted prompt YAML names (PromptTemplate.full_model), then catalog order.
# recommended-models.yaml is not a prompt. gemma4:31b is shared by two prompts and the catalog.
_ALL_MODELS = [
    "gemma4:31b",
    "gpt-oss:latest",
    "qwen3:latest",
    "gemma4:e4b",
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

    def __init__(self, *, up: bool, installed: list[str] | None = None) -> None:
        self.up = up
        self.installed = list(installed or [])
        self.pulled: list[str] = []
        self.listed = False
        self.closed = False
        self.healthy_calls = 0
        self.seen_url: str | None = None

    async def healthy(self) -> bool:
        self.healthy_calls += 1
        return self.up

    async def list_models(self) -> list[dict[str, str]]:
        self.listed = True
        if not self.up:
            raise AssertionError("list_models called while Ollama is down")
        return [{"name": name} for name in self.installed]

    async def pull(self, name: str) -> str:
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
    assert "gemma4:31b is not installed." in text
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
    ollama, tika = _patch_clients(monkeypatch, ollama_up=True, installed=["gemma4:31b"])
    _forbid_confirm(monkeypatch)

    setup.setup_command(yes=True)

    text = _output(capsys)
    assert user_env_file().read_text(encoding="utf-8") == _DEFAULT_ENV
    assert ollama.pulled == [name for name in _ALL_MODELS if name != "gemma4:31b"]
    assert "gemma4:31b is installed." in text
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
    ollama, _tika = _patch_clients(monkeypatch, ollama_up=True, installed=["gemma4:31b"])
    _forbid_confirm(monkeypatch)

    setup.setup_command(
        yes=True,
        models=["deepseek-r1:14b", "gemma4:31b", "qwen3:latest", "not-a-model"],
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
) -> tuple[FakeOllama, FakeTika]:
    ollama = FakeOllama(up=ollama_up, installed=installed)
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
