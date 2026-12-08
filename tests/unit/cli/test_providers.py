"""Provider selection on analyze and generate, and the setup help text."""

import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from aitos.cli.app import app
from aitos.services.errors import UnknownProviderError
from tests._fixtures.texts import JOB_TEXT, RESUME_TEXT, write_text_pair

pytestmark = pytest.mark.unit

_RUNNER = CliRunner()
_SECRET = "sk-test-DoNotPrint-91c4"
_ANALYSIS = """\
{"status": "success"}

- Parsing clarity: High - The resume is well-structured.
"""
_CV = "Generated CV output body.\n"
_SETTINGS_ENV = (
    "BACKEND_PORT",
    "DATABASE_URL",
    "UPLOADS_DIR",
    "TIKA_ENABLE",
    "TIKA_URL",
    "TIKA_TIMEOUT_MS",
    "OLLAMA_URL",
    "OLLAMA_MLX",
    "AITOS_PROMPTS_DIR",
    "PROMPTS_DIR",
    "OPENAPI_PATH",
    "SWAGGER_UI_VERSION",
    "OPENAI_COMPAT_URL",
    "OPENAI_COMPAT_LABEL",
    "OPENAI_COMPAT_REMOTE",
    "OPENAI_COMPAT_API_KEY_FILE",
    "LLM_TIMEOUT_S",
    "OPENAI_API_KEY",
)


class _Info:
    def __init__(self, provider_id: str, label: str) -> None:
        self.id = provider_id
        self.label = label
        self.kind = provider_id
        self.remote = provider_id != "ollama"
        self.can_pull = provider_id == "ollama"
        self.can_delete = provider_id == "ollama"


class _Provider:
    """Registry provider whose generate returns one string or raises."""

    def __init__(self, provider_id: str, label: str, result: str | Exception) -> None:
        self.info = _Info(provider_id, label)
        self._result = result
        self.generated: list[tuple[str, str]] = []
        self.closed = False

    async def generate(self, model: str, prompt: str) -> str:
        self.generated.append((model, prompt))
        if isinstance(self._result, Exception):
            raise self._result
        return self._result

    async def list_models(self) -> list[dict[str, object]]:
        return []

    async def healthy(self) -> bool:
        return True

    async def aclose(self) -> None:
        self.closed = True


class _Registry:
    def __init__(self, providers: list[_Provider]) -> None:
        self._providers = providers
        self.seen_ollama: object | None = None
        self.seen_settings: object | None = None

    def get(self, provider_id: str) -> _Provider:
        for provider in self._providers:
            if provider.info.id == provider_id:
                return provider
        raise UnknownProviderError(provider_id)

    def all(self) -> list[_Provider]:
        return list(self._providers)

    @property
    def default(self) -> _Provider:
        return self._providers[0]


class _ScriptedOllama:
    def __init__(self, result: str | Exception) -> None:
        self._result = result
        self.generated: list[tuple[str, str]] = []
        self.closed = False

    async def generate(self, model: str, prompt: str) -> str:
        self.generated.append((model, prompt))
        if isinstance(self._result, Exception):
            raise self._result
        return self._result

    async def aclose(self) -> None:
        self.closed = True


class _OfflineTika:
    def __init__(self, base_url: str, timeout_ms: int) -> None:
        self.base_url = base_url
        self.timeout_ms = timeout_ms

    async def healthy(self) -> bool:
        return False

    async def extract_text(self, data: bytes) -> str:
        raise AssertionError("Tika should not be called")

    async def aclose(self) -> None:
        return None


def _plain(text: str) -> str:
    text = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)
    return re.sub(r"\s+", " ", text)


def _isolate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("AITOS_HOME", str(tmp_path / "aitos-home"))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    for name in _SETTINGS_ENV:
        monkeypatch.delenv(name, raising=False)
    return work


def _plant_secret(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    key_file = tmp_path / "secrets" / "openai_compat_api_key"
    key_file.parent.mkdir()
    key_file.write_text(f"  {_SECRET}\n", encoding="utf-8")
    monkeypatch.setenv("OPENAI_COMPAT_URL", "http://compat.example/v1")
    monkeypatch.setenv("OPENAI_COMPAT_LABEL", "Lab LLM")
    monkeypatch.setenv("OPENAI_COMPAT_API_KEY_FILE", str(key_file))
    monkeypatch.setenv("OPENAI_API_KEY", _SECRET)
    return key_file


def _install(monkeypatch: pytest.MonkeyPatch, ollama: _ScriptedOllama, registry: _Registry) -> None:
    monkeypatch.setattr("aitos.cli.app.build_ollama", lambda _base_url: ollama)
    monkeypatch.setattr("aitos.cli.app.build_tika_client", _OfflineTika)

    def factory(settings: object, client: object) -> _Registry:
        registry.seen_ollama = client
        registry.seen_settings = settings
        return registry

    monkeypatch.setattr("aitos.cli.app.build_registry", factory)


def _inputs(tmp_path: Path) -> tuple[Path, Path]:
    return write_text_pair(tmp_path / "inputs")


def _pair(work: Path) -> tuple[Path, Path]:
    data = work / "pairs"
    data.mkdir()
    (data / "cv1.txt").write_text(RESUME_TEXT, encoding="utf-8")
    (data / "job1.txt").write_text(JOB_TEXT, encoding="utf-8")
    target = work / "target.txt"
    target.write_text(JOB_TEXT, encoding="utf-8")
    return data, target


def test_default_provider_uses_the_patched_ollama_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _isolate(tmp_path, monkeypatch)
    ollama = _ScriptedOllama(_ANALYSIS)
    wrapper = _Provider("ollama", "Ollama", AssertionError("default provider must use the ollama client"))
    registry = _Registry([wrapper])
    _install(monkeypatch, ollama, registry)
    resume, job = _inputs(tmp_path)

    result = _RUNNER.invoke(app, ["analyze", str(resume), str(job)])

    assert result.exit_code == 0
    assert ollama.generated
    assert ollama.generated[0][0] == "gemma4:31b"
    assert "John Doe" in ollama.generated[0][1]
    assert wrapper.generated == []
    assert registry.seen_ollama is ollama
    assert ollama.closed
    assert not wrapper.closed


def test_analyze_provider_uses_that_clients_generate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _isolate(tmp_path, monkeypatch)
    key_file = _plant_secret(tmp_path, monkeypatch)
    ollama = _ScriptedOllama(AssertionError("selected provider must be used"))
    provider = _Provider("openai-compatible", "Lab LLM", _ANALYSIS)
    registry = _Registry([provider])
    _install(monkeypatch, ollama, registry)
    resume, job = _inputs(tmp_path)

    result = _RUNNER.invoke(app, ["analyze", "--provider", "openai-compatible", str(resume), str(job)])

    assert result.exit_code == 0
    assert _SECRET not in result.output
    assert ollama.generated == []
    assert provider.generated[0][0] == "gemma4:31b"
    assert "John Doe" in provider.generated[0][1]
    assert provider.closed
    assert ollama.closed
    assert registry.seen_ollama is ollama
    assert getattr(registry.seen_settings, "openai_compat_api_key_file", None) == str(key_file)


def test_generate_provider_uses_that_clients_generate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    work = _isolate(tmp_path, monkeypatch)
    _plant_secret(tmp_path, monkeypatch)
    data, target = _pair(work)
    ollama = _ScriptedOllama(AssertionError("selected provider must be used"))
    provider = _Provider("openai-compatible", "Lab LLM", _CV)
    registry = _Registry([provider])
    _install(monkeypatch, ollama, registry)

    result = _RUNNER.invoke(app, ["generate", "--provider", "openai-compatible", str(data), str(target)])

    assert result.exit_code == 0
    assert _SECRET not in result.output
    assert "Loaded 1 CV+job pair" in result.stdout
    assert ollama.generated == []
    assert provider.generated[0][0] == "gemma4:31b"
    assert "John Doe" in provider.generated[0][1]
    assert provider.closed
    assert ollama.closed
    assert registry.seen_ollama is ollama


def test_analyze_unknown_provider_exits_without_the_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _isolate(tmp_path, monkeypatch)
    key_file = _plant_secret(tmp_path, monkeypatch)
    ollama = _ScriptedOllama(_ANALYSIS)
    extra = _Provider("openai-compatible", "Lab LLM", _ANALYSIS)
    registry = _Registry([extra])
    _install(monkeypatch, ollama, registry)
    resume, job = _inputs(tmp_path)

    result = _RUNNER.invoke(app, ["analyze", "--provider", "missing-provider", str(resume), str(job)])

    assert result.exit_code == 1
    assert "Unknown provider: missing-provider." in result.stderr
    assert "Traceback" not in result.output
    assert "UnknownProviderError" not in result.output
    assert _SECRET not in result.output
    assert key_file.read_text(encoding="utf-8").strip() == _SECRET
    assert ollama.generated == []
    assert extra.generated == []
    assert extra.closed
    assert ollama.closed
    assert getattr(registry.seen_settings, "openai_compat_api_key_file", None) == str(key_file)


def test_generate_unknown_provider_exits_without_the_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    work = _isolate(tmp_path, monkeypatch)
    _plant_secret(tmp_path, monkeypatch)
    data, target = _pair(work)
    ollama = _ScriptedOllama(_CV)
    extra = _Provider("openai-compatible", "Lab LLM", _CV)
    registry = _Registry([extra])
    _install(monkeypatch, ollama, registry)

    result = _RUNNER.invoke(app, ["generate", "--provider", "missing-provider", str(data), str(target)])

    assert result.exit_code == 1
    assert "Unknown provider: missing-provider." in result.stderr
    assert "Traceback" not in result.output
    assert _SECRET not in result.output
    assert ollama.generated == []
    assert extra.closed
    assert ollama.closed


def test_aliased_ollama_provider_uses_the_ollama_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _isolate(tmp_path, monkeypatch)
    ollama = _ScriptedOllama(_ANALYSIS)
    wrapper = _Provider("ollama", "Ollama", AssertionError("aliased ollama must use the ollama client"))

    class AliasRegistry(_Registry):
        def get(self, provider_id: str) -> _Provider:
            if provider_id == "local-alias":
                return wrapper
            return super().get(provider_id)

    registry = AliasRegistry([wrapper])
    _install(monkeypatch, ollama, registry)
    resume, job = _inputs(tmp_path)

    result = _RUNNER.invoke(app, ["analyze", "--provider", "local-alias", str(resume), str(job)])

    assert result.exit_code == 0
    assert ollama.generated
    assert wrapper.generated == []
    assert ollama.closed
    assert not wrapper.closed


def test_analyze_help_names_the_provider_id() -> None:
    result = _RUNNER.invoke(app, ["analyze", "--help"])

    text = _plain(result.stdout)
    assert result.exit_code == 0
    assert "--provider" in text
    assert "Provider id. Defaults to ollama." in text


def test_generate_help_names_the_provider_id() -> None:
    result = _RUNNER.invoke(app, ["generate", "--help"])

    text = _plain(result.stdout)
    assert result.exit_code == 0
    assert "--provider" in text
    assert "Provider id. Defaults to ollama." in text


def test_setup_help_names_the_suggested_key_path() -> None:
    result = _RUNNER.invoke(app, ["setup", "--help"])

    text = _plain(result.stdout)
    assert result.exit_code == 0
    assert "openai_compat_api_key" in text
    assert "XDG_CONFIG_HOME" in text
    assert "AITOS_HOME" in text
    assert "never printed" in text
