"""Check providers and Tika and write the CLI user env file.

``aitos setup`` calls ``setup_command``. The command prints the config and data
directories, offers to write ``aitos.env``, and checks that Ollama, any other
configured provider, and Tika are reachable. Missing models from the prompts
and the catalog can be pulled. ``--check`` prints status and writes nothing.
The API key value is never printed.
"""

import asyncio
import threading
from collections.abc import Coroutine
from pathlib import Path

import typer

from aitos.cli.paths import config_dir, data_dir, user_env_file
from aitos.cli.settings import load_cli_settings
from aitos.config import Settings
from aitos.gateways.llm import LLMProvider
from aitos.gateways.ollama import OllamaGateway
from aitos.gateways.tika import TikaClient
from aitos.services.catalog import ModelCatalog
from aitos.services.errors import PromptError
from aitos.services.prompts import load_prompt
from aitos.services.providers import ProviderRegistry, build_registry

_PULL_SIZE_WARNING = "The download can be several gigabytes."
_OLLAMA_ID = "ollama"
_COMPAT_ID = "openai-compatible"
_KEY_FILE_HINT = "A suggested path is $XDG_CONFIG_HOME/aitos/secrets/openai_compat_api_key, or under AITOS_HOME."


def setup_command(check: bool = False, yes: bool = False, models: list[str] | None = None) -> None:
    """Write the user env file, then check providers and Tika.

    ``check`` prints status and changes nothing. It exits 1 when Ollama is
    unreachable. ``yes`` accepts every confirmation. ``models`` limits which
    missing models are pulled. Each configured provider is listed with its id,
    its label, and whether it is reachable. The API key value is never printed.

    Args:
        check: Print status and change nothing.
        yes: Accept every confirmation.
        models: Limit which missing models are pulled. ``None`` considers every known model.

    Raises:
        typer.Exit: ``check`` is set and Ollama is unreachable.
    """
    typer.echo(f"Config directory: {config_dir()}")
    typer.echo(f"Data directory: {data_dir()}")
    settings = load_cli_settings()
    _offer_env_file(settings, check=check, yes=yes)
    ollama_up = _run_async(_prepare_ollama(settings, check=check, yes=yes, models=models))
    _run_async(_prepare_tika(settings))
    if check and not ollama_up:
        raise typer.Exit(1)


def build_ollama_gateway(base_url: str) -> OllamaGateway:
    """Return the Ollama gateway for ``base_url``.

    Args:
        base_url: Ollama server URL.

    Returns:
        A gateway ``setup`` uses to list models and pull the ones that are missing.
    """
    return OllamaGateway(base_url)


def build_tika_client(base_url: str, timeout_ms: int) -> TikaClient:
    """Return the Tika client for ``base_url``.

    Args:
        base_url: Tika server URL.
        timeout_ms: How long a Tika request may run, in milliseconds.

    Returns:
        A client ``setup`` uses to check that Tika is reachable.
    """
    return TikaClient(base_url, timeout_ms)


def _run_async[T](coro: Coroutine[object, object, T]) -> T:
    """Run ``coro`` to completion.

    A private thread is used when this thread already has a running loop, which
    happens under pytest-asyncio. ``asyncio.run`` would refuse in that case.

    Args:
        coro: Coroutine to run to completion.

    Returns:
        The coroutine's result. An exception from the coroutine propagates.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    return _run_in_thread(coro)


def _run_in_thread[T](coro: Coroutine[object, object, T]) -> T:
    outcome: list[T | BaseException] = []

    def run() -> None:
        try:
            outcome.append(asyncio.run(coro))
        except BaseException as exc:
            outcome.append(exc)

    thread = threading.Thread(target=run)
    thread.start()
    thread.join()
    if not outcome:
        raise RuntimeError("setup task did not finish")
    result = outcome[0]
    if isinstance(result, BaseException):
        raise result
    return result


def _offer_env_file(settings: Settings, *, check: bool, yes: bool) -> None:
    path = user_env_file()
    if check:
        if path.is_file():
            typer.echo(f"User env file: {path}")
        else:
            typer.echo(f"User env file is absent: {path}")
        return
    message = f"Overwrite {path} with OLLAMA_URL and TIKA_URL?" if path.is_file() else f"Write {path} with OLLAMA_URL and TIKA_URL?"
    if not _confirmed(yes, message):
        typer.echo(f"Skipped {path}.")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_env_text(settings), encoding="utf-8")
    typer.echo(f"Wrote {path}.")


def _env_text(settings: Settings) -> str:
    return f"OLLAMA_URL={settings.ollama_url}\nTIKA_URL={settings.tika_url}\n"


def _confirmed(yes: bool, message: str) -> bool:
    if yes:
        return True
    return typer.confirm(message)


async def _prepare_ollama(
    settings: Settings,
    *,
    check: bool,
    yes: bool,
    models: list[str] | None,
) -> bool:
    gateway = build_ollama_gateway(settings.ollama_url)
    try:
        registry = build_registry(settings, gateway)
        try:
            if not await gateway.healthy():
                _echo_ollama_down(settings.ollama_url)
                ollama_up = False
            else:
                typer.echo(f"Ollama is reachable at {settings.ollama_url}.")
                installed = _installed_names(await gateway.list_models())
                available = _collect_models(settings.prompts_path, mlx=settings.ollama_mlx)
                _echo_unknown_models(available, models)
                for name in _select_models(available, models):
                    await _pull_if_missing(gateway, name, installed, check=check, yes=yes)
                ollama_up = True
            await _echo_providers(settings, registry, ollama_reachable=ollama_up)
            return ollama_up
        finally:
            await _aclose_other_providers(registry)
    finally:
        await gateway.aclose()


async def _echo_providers(settings: Settings, registry: ProviderRegistry, *, ollama_reachable: bool) -> None:
    """Print each provider id, label, and whether it is reachable.

    Ollama was already checked on the injected client. That result is reused
    here, and ``healthy`` is not called again for that id. Every other
    provider is checked with ``healthy``. A configured key file path is
    printed. The key value is never read or printed.

    Args:
        settings: CLI settings. The key file path and the compatible URL come
            from here.
        registry: Providers built for this run.
        ollama_reachable: Result of the Ollama health check already performed.
    """
    saw_compat = False
    for provider in registry.all():
        info = provider.info
        if info.id == _COMPAT_ID:
            saw_compat = True
        if info.id == _OLLAMA_ID:
            reachable = ollama_reachable
        else:
            reachable = await _provider_reachable(provider)
        state = "reachable" if reachable else "not reachable"
        line = f"Provider {info.id} ({info.label}): {state}."
        if info.id == _COMPAT_ID and settings.openai_compat_url:
            line = f"{line} URL: {settings.openai_compat_url}."
        typer.echo(line)
    if settings.openai_compat_api_key_file:
        typer.echo(f"OpenAI-compatible API key file: {settings.openai_compat_api_key_file}")
    elif saw_compat:
        typer.echo(f"OpenAI-compatible API key file is unset. {_KEY_FILE_HINT}")


async def _provider_reachable(provider: LLMProvider) -> bool:
    """Return whether ``provider`` answered ``healthy``.

    An exception counts as not reachable. The exception text is not printed,
    so a gateway error cannot reveal an API key.

    Args:
        provider: Configured provider to check.

    Returns:
        True when ``healthy`` returns True. False when it returns False or
        raises.
    """
    try:
        return bool(await provider.healthy())
    except Exception:
        return False


async def _aclose_other_providers(registry: ProviderRegistry) -> None:
    for provider in registry.all():
        if provider.info.id == _OLLAMA_ID:
            continue
        closer = getattr(provider, "aclose", None)
        if closer is not None:
            await closer()


def _echo_ollama_down(base_url: str) -> None:
    typer.echo(f"Ollama is not reachable at {base_url}.")
    typer.echo("Install Ollama:")
    typer.echo("Ollama.app or brew install ollama")
    typer.echo("https://ollama.com/download/linux")
    typer.echo("docker run -d -p 11434:11434 -v ollama:/root/.ollama ollama/ollama")


def _collect_models(prompts_dir: Path, *, mlx: bool) -> list[str]:
    """Return unique model tags from prompt files, then the model catalog.

    Prompt files are read in name order. Files that are not prompts, including
    the catalog, are skipped. A name already collected is not repeated.

    Args:
        prompts_dir: Directory of YAML prompt templates.
        mlx: When true, a catalog entry with an Apple tag uses that tag instead of ``name``.

    Returns:
        Model tags, prompt files first, with duplicates removed.
    """
    names: list[str] = []
    seen: set[str] = set()

    def add(name: str) -> None:
        if not name or name in seen:
            return
        seen.add(name)
        names.append(name)

    if prompts_dir.is_dir():
        for path in sorted(prompts_dir.glob("*.yaml")):
            try:
                model_name = load_prompt(path).full_model
            except PromptError:
                continue
            add(model_name)
    for entry in ModelCatalog(prompts_dir, mlx=mlx).recommended():
        add(entry["name"])
    return names


def _select_models(available: list[str], requested: list[str] | None) -> list[str]:
    if requested is None:
        return available
    known = set(available)
    selected: list[str] = []
    seen: set[str] = set()
    for name in requested:
        cleaned = name.strip()
        if not cleaned or cleaned in seen or cleaned not in known:
            continue
        seen.add(cleaned)
        selected.append(cleaned)
    return selected


def _echo_unknown_models(available: list[str], requested: list[str] | None) -> None:
    if requested is None:
        return
    known = set(available)
    seen: set[str] = set()
    for name in requested:
        cleaned = name.strip()
        if not cleaned or cleaned in known or cleaned in seen:
            continue
        seen.add(cleaned)
        typer.echo(f"{cleaned} is not listed in the prompts or the model catalog.")


def _installed_names(models: list[dict[str, object]]) -> set[str]:
    names: set[str] = set()
    for model in models:
        name = model.get("name")
        if isinstance(name, str) and name:
            names.add(name)
    return names


async def _pull_if_missing(
    gateway: OllamaGateway,
    name: str,
    installed: set[str],
    *,
    check: bool,
    yes: bool,
) -> None:
    if name in installed:
        typer.echo(f"{name} is installed.")
        return
    typer.echo(f"{name} is not installed. {_PULL_SIZE_WARNING}")
    if check:
        return
    if not _confirmed(yes, f"Pull {name}? {_PULL_SIZE_WARNING}"):
        typer.echo(f"Skipped pulling {name}.")
        return
    await gateway.pull(name)
    typer.echo(f"Pulled {name}.")


async def _prepare_tika(settings: Settings) -> None:
    client = build_tika_client(settings.tika_url, settings.tika_timeout_ms)
    try:
        reachable = await client.healthy()
    finally:
        await client.aclose()
    if reachable:
        typer.echo(f"Tika is reachable at {settings.tika_url}.")
        return
    typer.echo(f"Tika is not reachable at {settings.tika_url}.")
    typer.echo("Tika is optional. --extractor auto falls back to the local reader.")
    typer.echo("docker run -d -p 9998:9998 apache/tika:latest-full")
