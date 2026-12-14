"""The aitos command line.

``analyze`` reads a resume and a job description, asks the selected provider
for a score, and prints the report. ``generate`` reads example pairs and writes
a tailored CV. ``setup`` checks each configured provider and Tika and writes
the user env file. ``config`` prints the settings those commands use. ``db``
creates and migrates the API database. ``serve`` runs the HTTP API when the
server extra is installed and the database schema is current.
"""

import asyncio
import json
from datetime import datetime
from importlib.metadata import version
from pathlib import Path
from typing import Annotated

import typer

from aitos.cli.settings import load_cli_settings
from aitos.cli.setup import setup_command
from aitos.config import Settings
from aitos.gateways.ollama import OllamaGateway
from aitos.gateways.tika import TikaClient
from aitos.services.analyzer import AnalysisResult, Analyzer
from aitos.services.builder import CvBuilder, collect_pairs
from aitos.services.errors import (
    AitosError,
    EmptyTextError,
    ExtractionFailedError,
    InputFileError,
    UnknownProviderError,
    UnsupportedFileError,
)
from aitos.services.extractor import ExtractionResult, ExtractorMode, ExtractorService
from aitos.services.parser import ResponseParser
from aitos.services.prompts import (
    apply_model_override,
    default_prompts_dir,
    load_prompt,
    resolve_prompt_path,
)
from aitos.services.providers import ProviderRegistry, build_registry

app = typer.Typer(add_completion=False, pretty_exceptions_enable=False)
config_app = typer.Typer(add_completion=False, pretty_exceptions_enable=False, invoke_without_command=True)
db_app = typer.Typer(add_completion=False, pretty_exceptions_enable=False)
app.add_typer(config_app, name="config")
app.add_typer(db_app, name="db")

_SERVER_INSTALL = "The API dependencies are not installed. Install them with: pip install 'aitos[server]'"
_DATABASE_INSTALL = "The database dependencies are not installed. Install them with: pip install 'aitos[server]'"

_ANALYZER_PROMPT = "cv-analyzer-default.yaml"
_BUILDER_PROMPT = "cv-builder-default.yaml"
_RESUME_EMPTY = "Extraction failed: Resulting file is empty"
_JOB_EMPTY = "Job description extraction failed: Resulting file is empty"
_RESUME_FORMAT = "Unsupported file format"
_JOB_FORMAT = "Unsupported job description file format"
_TARGET_FORMAT = "Unsupported target job format"
_PROMPT = Annotated[str | None, typer.Option("--prompt", help="Prompt file name or path.")]
_MODEL = Annotated[str | None, typer.Option("--model", help="Model name, with an optional tag.")]
_EXTRACTOR = Annotated[ExtractorMode, typer.Option("--extractor", help="Reader: auto, tika, or local.")]
_POPPLER = Annotated[bool, typer.Option("--poppler", help="Use the local reader.")]
_TIKA_URL = Annotated[str | None, typer.Option("--tika-url", help="Tika base URL.")]
_OLLAMA_URL = Annotated[str | None, typer.Option("--ollama-url", help="Ollama base URL.")]
_DEFAULT_PROVIDER = "ollama"
_PROVIDER = Annotated[str, typer.Option("--provider", help=f"Provider id. Defaults to {_DEFAULT_PROVIDER}.")]


def _exit_install(message: str) -> None:
    """Print how to install the server extra, then stop the command.

    Args:
        message: The hint. It names ``pip install 'aitos[server]'``.
    """
    typer.echo(message, err=True)
    raise typer.Exit(code=1)


def _show_version(value: bool) -> bool:
    if value:
        typer.echo(version("aitos"))
        raise typer.Exit()
    return value


@app.callback()
def _root(
    version_flag: Annotated[
        bool,
        typer.Option("--version", callback=_show_version, is_eager=True, help="Show the version and exit."),
    ] = False,
) -> None:
    """Analyze resumes and generate tailored CVs with local models.

    ``analyze`` scores one resume against one job. ``generate`` writes a tailored
    CV from example pairs. Both accept ``--provider``. The default id is
    ``ollama``. ``setup`` checks the configured providers and Tika and writes
    the user config. ``config`` prints the settings those commands use. ``db``
    creates and migrates the API database. ``serve`` runs the HTTP API once
    that schema is current.
    """


def build_tika_client(base_url: str, timeout_ms: int) -> TikaClient:
    """Return the Tika client for ``base_url``.

    Args:
        base_url: Tika server URL.
        timeout_ms: How long a Tika request may run, in milliseconds.

    Returns:
        A client aimed at ``base_url``.
    """
    return TikaClient(base_url, timeout_ms)


def build_extractor(base_url: str, timeout_ms: int, mode: ExtractorMode) -> ExtractorService:
    """Return an extractor that reads through ``build_tika_client``.

    Args:
        base_url: Tika server URL.
        timeout_ms: How long a Tika request may run, in milliseconds.
        mode: ``auto``, ``tika``, or ``local``.

    Returns:
        The extractor ``analyze`` and ``generate`` use to read files.
    """
    return ExtractorService(build_tika_client(base_url, timeout_ms), mode)


def build_ollama(base_url: str) -> OllamaGateway:
    """Return the Ollama gateway for ``base_url``.

    Args:
        base_url: Ollama server URL.

    Returns:
        A gateway aimed at ``base_url``. Callers that need a custom
        ``num_ctx`` set ``gateway._num_ctx`` after construction (see
        ``_clients``). Tests often patch this factory with a one-argument
        stub.
    """
    return OllamaGateway(base_url)


def _prompts_dir(settings: Settings) -> Path:
    if settings.prompts_dir:
        return Path(settings.prompts_dir)
    return default_prompts_dir()


def _extractor_mode(extractor: ExtractorMode, poppler: bool) -> ExtractorMode:
    if poppler:
        return "local"
    return extractor


def _clients(
    *,
    tika_url: str | None,
    ollama_url: str | None,
    extractor: ExtractorMode,
    poppler: bool,
) -> tuple[Settings, ExtractorService, OllamaGateway]:
    settings = load_cli_settings()
    reader = build_extractor(
        tika_url or settings.tika_url,
        settings.tika_timeout_ms,
        _extractor_mode(extractor, poppler),
    )
    gateway = build_ollama(ollama_url or settings.ollama_url)
    if isinstance(gateway, OllamaGateway):
        gateway._num_ctx = settings.ollama_num_ctx
    return settings, reader, gateway


async def _aclose(client: object) -> None:
    closer = getattr(client, "aclose", None)
    if closer is not None:
        await closer()


def _generation_client(registry: ProviderRegistry, provider_id: str, ollama: OllamaGateway) -> object:
    """Return the client that runs generation for ``provider_id``.

    ``ollama`` uses the object ``build_ollama`` returned. Any other configured
    id uses that provider from ``registry``.

    Args:
        registry: Providers built for this command.
        provider_id: Id from ``--provider``.
        ollama: Ollama client already constructed for this command.

    Returns:
        The client passed to the analyzer or the builder.

    Raises:
        AitosError: ``provider_id`` is not a configured provider. The message
            names that id.
    """
    if provider_id == _DEFAULT_PROVIDER:
        return ollama
    try:
        provider = registry.get(provider_id)
    except UnknownProviderError:
        raise AitosError(f"Unknown provider: {provider_id}.") from None
    if provider.info.id == _DEFAULT_PROVIDER:
        return ollama
    return provider


async def _aclose_other_providers(registry: ProviderRegistry) -> None:
    for provider in registry.all():
        if provider.info.id == _DEFAULT_PROVIDER:
            continue
        await _aclose(provider)


def _fail(error: AitosError) -> None:
    typer.echo(str(error), err=True)
    raise typer.Exit(code=1)


def _require_file(path: Path, message: str) -> None:
    if not path.is_file():
        raise InputFileError(f"{message}: {path}")


def _stamped_output(prefix: str) -> Path:
    """Return ``./<prefix>_<local YYYY-mm-dd_HH-MM-SS>.txt`` in the working directory.

    Args:
        prefix: File name before the timestamp, such as ``ats_report`` or ``cv_output``.

    Returns:
        The path the command writes when ``--output`` is omitted.
    """
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    return Path.cwd() / f"{prefix}_{stamp}.txt"


def _write_output(path: Path, text: str) -> None:
    """Write ``text`` as UTF-8, adding a final newline when it has none.

    Args:
        path: Destination file. Parent directories are not created.
        text: Report or CV text.

    Raises:
        AitosError: The file could not be written. The message names ``path``.
    """
    if not text.endswith("\n"):
        text = f"{text}\n"
    try:
        path.write_text(text, encoding="utf-8")
    except OSError as exc:
        raise AitosError(f"Could not write {path}: {exc}") from exc


async def _read_input(extractor: ExtractorService, path: Path, *, job: bool) -> ExtractionResult:
    try:
        return await extractor.extract_result(path)
    except EmptyTextError as exc:
        raise EmptyTextError(_JOB_EMPTY if job else _RESUME_EMPTY) from exc
    except UnsupportedFileError as exc:
        label = _JOB_FORMAT if job else _RESUME_FORMAT
        raise UnsupportedFileError(f"{label}: {exc}") from exc
    except ExtractionFailedError as exc:
        if job:
            raise ExtractionFailedError(f"Job description extraction failed: {exc}") from exc
        raise ExtractionFailedError(f"Extraction failed: {exc}") from exc


def _analysis_text(result: AnalysisResult, *, text_only: bool) -> str:
    """Return the report text, JSON and narrative, or the narrative alone.

    Args:
        result: Scores and narrative from the analyzer.
        text_only: When true, omit the JSON object.

    Returns:
        The text written to the report file and printed after the status lines.
    """
    if text_only:
        return result.human
    payload = json.dumps(result.payload, indent=2, ensure_ascii=False)
    return f"{payload}\n{result.human}"


class _ReportingExtractor:
    """Forward reads and label an unsupported target job with the extractor's error.

    Args:
        inner: Extractor that reads each file.
        target: Job description whose unsupported-format error is relabeled.
    """

    def __init__(self, inner: ExtractorService, target: Path) -> None:
        self._inner = inner
        self._target = target

    async def extract(self, path: Path, original_name: str | None = None) -> str:
        """Return the text of ``path`` and print which reader handled it.

        ``original_name`` supplies the extension. A successful read prints the
        reader using the name of ``path``.

        Args:
            path: File to read. When this path is the target job, an unsupported
                format error is relabeled.
            original_name: Name whose suffix selects the reader. The comparison
                is case-insensitive. ``None`` uses the name of ``path``.

        Returns:
            The extracted text.

        Raises:
            InputFileError: The path is missing, not a file, unreadable, or not
                valid UTF-8.
            UnsupportedFileError: The suffix is not txt, pdf, or docx while Tika
                is not used, or Tika refused the file. When ``path`` is the target
                job, the message says that format is unsupported.
            EmptyTextError: Extraction produced no text after stripping
                whitespace.
            ExtractionFailedError: Tika, pypdf, or mammoth failed while reading
                the file.
        """
        try:
            result = await self._inner.extract_result(path, original_name)
        except UnsupportedFileError as exc:
            if path.resolve() == self._target.resolve():
                raise UnsupportedFileError(f"{_TARGET_FORMAT}: {exc}") from exc
            raise
        typer.echo(f"Extractor ({path.name}): {result.backend}")
        return result.text


async def _analyze(
    resume: Path,
    job: Path,
    *,
    prompt: str | None,
    model: str | None,
    provider: str,
    text_only: bool,
    output: Path | None,
    extractor: ExtractorMode,
    poppler: bool,
    tika_url: str | None,
    ollama_url: str | None,
) -> None:
    _require_file(resume, "Resume file not found")
    _require_file(job, "Job description file not found")
    settings, reader, gateway = _clients(
        tika_url=tika_url,
        ollama_url=ollama_url,
        extractor=extractor,
        poppler=poppler,
    )
    try:
        registry = build_registry(settings, gateway)
        try:
            client = _generation_client(registry, provider, gateway)
            prompt_path = resolve_prompt_path(prompt, _prompts_dir(settings), _ANALYZER_PROMPT)
            template = load_prompt(prompt_path)
            model_name = apply_model_override(template, model)
            resume_text = await _read_input(reader, resume, job=False)
            job_text = await _read_input(reader, job, job=True)
            rendered = template.render(RESUME=resume_text.text, JD=job_text.text)
            result = await Analyzer(gateway, ResponseParser()).run(model_name, rendered, client=client)
            typer.echo(f"Resume extractor: {resume_text.backend}")
            typer.echo(f"Job description extractor: {job_text.backend}")
            typer.echo(f"Running ATS analysis with model: {model_name}")
            report = _analysis_text(result, text_only=text_only)
            typer.echo(report)
            destination = output if output is not None else _stamped_output("ats_report")
            _write_output(destination, report)
            typer.echo(f"Output saved to: {destination}")
        finally:
            await _aclose_other_providers(registry)
    finally:
        await _aclose(gateway)
        await _aclose(getattr(reader, "_tika", None))


async def _generate(
    data_dir: Path,
    target_job: Path,
    *,
    story: Path | None,
    prompt: str | None,
    model: str | None,
    provider: str,
    output: Path | None,
    extractor: ExtractorMode,
    poppler: bool,
    tika_url: str | None,
    ollama_url: str | None,
) -> None:
    settings, reader, gateway = _clients(
        tika_url=tika_url,
        ollama_url=ollama_url,
        extractor=extractor,
        poppler=poppler,
    )
    try:
        registry = build_registry(settings, gateway)
        try:
            client = _generation_client(registry, provider, gateway)
            pairs, warnings = collect_pairs(data_dir)
            for warning in warnings:
                typer.echo(warning)
            prompt_path = resolve_prompt_path(prompt, _prompts_dir(settings), _BUILDER_PROMPT)
            template = load_prompt(prompt_path)
            model_name = apply_model_override(template, model)
            builder = CvBuilder(_ReportingExtractor(reader, target_job), gateway)
            text = await builder.build(pairs, target_job, story, template, model_name, client=client)
            destination = output if output is not None else _stamped_output("cv_output")
            _write_output(destination, text)
            typer.echo(f"Loaded {len(pairs)} CV+job pair(s)")
            typer.echo(f"Generating CV with model: {model_name}")
            if story is not None:
                typer.echo(f"Story file loaded: {story}")
            typer.echo(f"Output saved to: {destination}")
        finally:
            await _aclose_other_providers(registry)
    finally:
        await _aclose(gateway)
        await _aclose(getattr(reader, "_tika", None))


@app.command()
def analyze(
    resume: Annotated[Path, typer.Argument(help="Resume file.")],
    job: Annotated[Path, typer.Argument(help="Job description file.")],
    prompt: _PROMPT = None,
    model: _MODEL = None,
    provider: _PROVIDER = _DEFAULT_PROVIDER,
    text_only: Annotated[bool, typer.Option("--text-only", help="Print and save only the human report.")] = False,
    output: Annotated[Path | None, typer.Option("--output", help="Where to write the report.")] = None,
    extractor: _EXTRACTOR = "auto",
    poppler: _POPPLER = False,
    tika_url: _TIKA_URL = None,
    ollama_url: _OLLAMA_URL = None,
) -> None:
    """Score a resume against a job description.

    Reads both files, fills the analyzer prompt, and prints the model report.
    ``--provider`` chooses the provider id. The default id is ``ollama``.
    Writes that report to ``--output`` or to
    ``./ats_report_<local YYYY-mm-dd_HH-MM-SS>.txt``. Exits 1 when a file, a
    prompt, the provider id, the model call, or the report write fails.
    """
    try:
        asyncio.run(
            _analyze(
                resume,
                job,
                prompt=prompt,
                model=model,
                provider=provider,
                text_only=text_only,
                output=output,
                extractor=extractor,
                poppler=poppler,
                tika_url=tika_url,
                ollama_url=ollama_url,
            )
        )
    except AitosError as exc:
        _fail(exc)


@app.command()
def generate(
    data_dir: Annotated[Path, typer.Argument(help="Directory of cvN and jobN pairs.")],
    target_job: Annotated[Path, typer.Argument(help="Target job description.")],
    story: Annotated[Path | None, typer.Option("--story", help="Optional story file.")] = None,
    prompt: _PROMPT = None,
    model: _MODEL = None,
    provider: _PROVIDER = _DEFAULT_PROVIDER,
    output: Annotated[Path | None, typer.Option("--output", help="Where to write the CV.")] = None,
    extractor: _EXTRACTOR = "auto",
    poppler: _POPPLER = False,
    tika_url: _TIKA_URL = None,
    ollama_url: _OLLAMA_URL = None,
) -> None:
    """Write a tailored CV from example pairs and a target job.

    Loads ``cvN`` and ``jobN`` pairs from the data directory, asks the selected
    provider for a CV aimed at the target job, and writes that text to
    ``--output`` or to ``./cv_output_<local YYYY-mm-dd_HH-MM-SS>.txt``.
    ``--provider`` chooses the provider id. The default id is ``ollama``.
    Exits 1 when a file, a prompt, the provider id, or the model call fails.
    """
    try:
        asyncio.run(
            _generate(
                data_dir,
                target_job,
                story=story,
                prompt=prompt,
                model=model,
                provider=provider,
                output=output,
                extractor=extractor,
                poppler=poppler,
                tika_url=tika_url,
                ollama_url=ollama_url,
            )
        )
    except AitosError as exc:
        _fail(exc)


@app.command()
def setup(
    check: Annotated[bool, typer.Option("--check", help="Report status and change nothing.")] = False,
    yes: Annotated[bool, typer.Option("--yes", help="Accept confirmations.")] = False,
    model: Annotated[
        list[str] | None,
        typer.Option("--model", help="Model to pull. Repeat to pull more than one."),
    ] = None,
) -> None:
    """Check Ollama and Tika, and write the user config.

    Prints the config and data directories, offers to write ``aitos.env``, and
    reports whether each configured provider is reachable. Ollama's model
    checks stay, and Tika is still checked. Missing models from the prompts
    and the catalog can be pulled. ``--check`` prints the same status and
    changes nothing, and exits 1 when Ollama is unreachable. The
    OpenAI-compatible API key is read from a file. A suggested path is
    ``$XDG_CONFIG_HOME/aitos/secrets/openai_compat_api_key``, or under
    ``AITOS_HOME``. The key value is never printed.
    """
    setup_command(check=check, yes=yes, models=model)


def _print_config() -> None:
    """Print the settings ``analyze``, ``generate``, and ``setup`` will use."""
    from aitos.cli.paths import config_dir, data_dir, user_env_file

    settings = load_cli_settings()
    env_file = user_env_file()
    state = "present" if env_file.is_file() else "absent"
    lines = (
        f"Config directory: {config_dir()}",
        f"User env file: {env_file} ({state})",
        f"Data directory: {data_dir()}",
        f"Database URL: {settings.database_url}",
        f"Uploads directory: {settings.uploads_path}",
        f"Tika URL: {settings.tika_url}",
        f"Tika enabled: {str(settings.tika_enable).lower()}",
        f"Ollama URL: {settings.ollama_url}",
        f"Prompts directory: {settings.prompts_path}",
        f"OpenAPI file: {settings.openapi_file}",
        "analyze, generate, and setup read these values. serve and db do not read aitos.env.",
    )
    for line in lines:
        typer.echo(line)


@config_app.callback()
def _config(ctx: typer.Context) -> None:
    """Show the settings ``analyze``, ``generate``, and ``setup`` will use.

    ``show`` prints the resolved directories and URLs. It does not contact
    Ollama or Tika, and it does not write ``aitos.env``. With no subcommand,
    ``aitos config`` does the same thing.
    """
    if ctx.invoked_subcommand is None:
        _print_config()


@config_app.command()
def show() -> None:
    """Print the resolved settings and change nothing.

    Reads ``aitos.env``, then ``.env`` in the working directory, then the
    process environment. Later sources win. Exits 0. ``serve`` and ``db``
    do not read ``aitos.env``.
    """
    _print_config()


@db_app.callback()
def _db() -> None:
    """Create and migrate the API database.

    ``check`` reports whether the database exists and whether its schema
    matches the migrations packaged with ``aitos``. ``create`` makes a new
    database. ``upgrade`` applies a later schema change to a database that
    already exists. ``serve`` refuses to start until the schema is current.
    """


@db_app.command()
def check() -> None:
    """Report whether the API database exists and its schema is current.

    Prints the status and exits 0 when the schema matches the packaged
    migrations. Exits 1 when the database is missing, has no schema, is
    behind, or cannot be opened. Does not create the database file.
    """
    try:
        from aitos.cli.database import inspect_database

        report = inspect_database(Settings())
    except ImportError:
        _exit_install(_DATABASE_INSTALL)
    typer.echo(report.message(), err=not report.ready)
    if not report.ready:
        raise typer.Exit(code=1)


@db_app.command()
def create(
    force: Annotated[bool, typer.Option("--force", help="Replace an existing database.")] = False,
    yes: Annotated[bool, typer.Option("--yes", help="Accept confirmations.")] = False,
) -> None:
    """Create the API database and apply the packaged schema.

    Asks before creating the file. ``--yes`` accepts that question. An
    existing database is left unchanged unless ``--force`` is set, which
    asks again before deleting it. Prints the current revision and exits 0.
    Exits 1 when the database already exists without ``--force``, or when
    the schema cannot be applied.
    """
    try:
        from aitos.cli.database import DatabaseOperationError, DatabaseStatus, create_database, inspect_database
    except ImportError:
        _exit_install(_DATABASE_INSTALL)
    settings = Settings()
    report = inspect_database(settings)
    if report.status is not DatabaseStatus.MISSING and not force:
        try:
            create_database(settings)
        except DatabaseOperationError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from None
    question = f"Create the database at {report.location}?"
    if report.status is not DatabaseStatus.MISSING:
        question = f"Replace the database at {report.location}? This deletes its resumes, job descriptions, and reports."
    if not yes and not typer.confirm(question):
        typer.echo(f"Skipped {report.location}.")
        return
    try:
        created = create_database(settings, force=force)
    except DatabaseOperationError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from None
    typer.echo(created.message())


@db_app.command()
def upgrade() -> None:
    """Apply packaged schema changes to an existing API database.

    Prints the current revision and exits 0. Exits 1 when the database does
    not exist or the schema cannot be applied. A current schema is left as it
    is.
    """
    try:
        from aitos.cli.database import DatabaseOperationError, upgrade_database

        report = upgrade_database(Settings())
    except ImportError:
        _exit_install(_DATABASE_INSTALL)
    except DatabaseOperationError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from None
    typer.echo(report.message())


@app.command()
def serve(
    host: Annotated[str, typer.Option("--host", help="Bind address.")] = "0.0.0.0",
    port: Annotated[int, typer.Option("--port", help="Bind port.")] = 3000,
    reload: Annotated[bool, typer.Option("--reload", help="Restart when source changes.")] = False,
) -> None:
    """Run the HTTP API. Requires the server extra and a current schema.

    Starts uvicorn on ``--host`` and ``--port``. ``--reload`` restarts the
    process when the source changes. Exits 1 when the server extra is not
    installed, and prints ``pip install 'aitos[server]'``. It also exits 1
    when the database is missing or behind the packaged migrations. It does
    not create the database. Run ``aitos db create`` for a new database, or
    ``aitos db upgrade`` when the schema is behind.
    """
    try:
        import uvicorn
    except ImportError:
        _exit_install(_SERVER_INSTALL)
    try:
        from aitos.cli.database import inspect_database

        report = inspect_database(Settings())
    except ImportError:
        _exit_install(_SERVER_INSTALL)
    if not report.ready:
        typer.echo(report.message(), err=True)
        raise typer.Exit(code=1)
    try:
        from aitos.main import app as api_app
    except ImportError:
        _exit_install(_SERVER_INSTALL)

    # Reload watches an import string. An app object cannot be reloaded.
    uvicorn.run("aitos.main:app" if reload else api_app, host=host, port=port, reload=reload)


def main() -> None:
    """Run the command line.

    The ``aitos`` console script and ``python -m aitos.cli`` both call this.
    """
    app()
