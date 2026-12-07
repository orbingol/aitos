"""Runtime settings loaded from the environment.

The API builds ``Settings`` in ``main`` before constructing the application.
The CLI builds its own ``Settings`` for analyze, generate, and setup. Those
objects choose the database, the upload directory, and the Tika and Ollama
servers. ``sync_database_url`` gives Alembic a synchronous URL for the same
database.
"""

from importlib.resources import files
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from aitos.cli.paths import database_file, uploads_directory

_BACKEND_ROOT = Path(__file__).resolve().parents[2]


def _default_database_url() -> str:
    """Return the SQLite URL of ``aitos.db`` in the data directory."""
    return f"sqlite+aiosqlite:///{database_file().as_posix()}"


def _default_uploads_dir() -> str:
    """Return the ``uploads`` directory inside the data directory."""
    return uploads_directory().as_posix()


def _packaged_openapi() -> Path:
    """Return the OpenAPI document packaged with ``aitos``.

    Returns:
        ``contracts/openapi.yaml`` inside the installed package. The file is
        absent until the package is built or the checkout contains it.
    """
    return Path(str(files("aitos").joinpath("contracts", "openapi.yaml")))


def _existing_file(candidates: list[Path]) -> Path:
    """Return the first candidate that exists on disk.

    Args:
        candidates: Paths to try, in order.

    Returns:
        The first path that is a file, or the first candidate when none exist.
    """
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0]


class Settings(BaseSettings):
    """Process configuration.

    Environment variables use the field names in upper snake case, for example
    ``TIKA_URL`` and ``OLLAMA_URL``.

    Attributes:
        backend_port: Configured listen port for the API.
        database_url: SQLAlchemy URL for resumes, job descriptions, and reports.
            Defaults to ``aitos.db`` in the data directory. ``DATABASE_URL`` in
            the environment or in ``.env`` overrides it.
        uploads_dir: Directory where uploaded files are stored. Defaults to
            ``uploads`` in the data directory. ``UPLOADS_DIR`` in the
            environment or in ``.env`` overrides it.
        tika_enable: When true, extraction sends PDF and DOCX bytes to Tika.
            When false, the local readers are used.
        tika_url: Base URL of the Apache Tika server.
        tika_timeout_ms: How long one Tika request may run, in milliseconds.
        ollama_url: Base URL of the Ollama server.
        ollama_mlx: When true, recommended models use the Apple Silicon tag
            from ``recommended-models.yaml``. Use this only when ``ollama_url``
            points at native Ollama on Apple Silicon.
        prompts_dir: Directory that overrides the packaged prompt templates.
            Empty uses the templates in ``aitos.prompts``. Read from
            ``AITOS_PROMPTS_DIR`` or ``PROMPTS_DIR``.
        openapi_path: Override location of the OpenAPI document. Empty searches
            ``openapi.yaml`` in the working directory, then
            ``contracts/openapi.yaml`` under the repository root, then the copy
            packaged with ``aitos``. The working-directory path is used when
            none of those files exist.
        swagger_ui_version: swagger-ui-dist release the docs page loads.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    backend_port: int = 3000
    database_url: str = Field(default_factory=_default_database_url)
    uploads_dir: str = Field(default_factory=_default_uploads_dir)
    tika_enable: bool = True
    tika_url: str = "http://localhost:9998"
    tika_timeout_ms: int = 10_000
    ollama_url: str = "http://localhost:11434"
    ollama_mlx: bool = False
    prompts_dir: str = Field(
        default="",
        validation_alias=AliasChoices("AITOS_PROMPTS_DIR", "PROMPTS_DIR"),
    )
    openapi_path: str = ""
    swagger_ui_version: str = "5.32.2"

    @property
    def prompts_path(self) -> Path:
        """Directory of YAML prompt templates.

        ``prompts_dir`` when that override is set, otherwise the ``prompts``
        directory packaged with ``aitos``.

        Returns:
            The directory the prompt builder and the model catalog read.
        """
        if self.prompts_dir:
            return Path(self.prompts_dir)
        return Path(str(files("aitos").joinpath("prompts")))

    @property
    def openapi_file(self) -> Path:
        """OpenAPI document served at ``/api/openapi.yaml`` and ``/api/openapi.json``.

        ``openapi_path`` when set. Otherwise the first file that exists:
        ``openapi.yaml`` in the working directory, then
        ``contracts/openapi.yaml`` under the repository root, then the copy
        packaged with ``aitos``. When none of those files exist, the
        working-directory path is still returned.

        Returns:
            The document the docs router reads.
        """
        if self.openapi_path:
            return Path(self.openapi_path)
        return _existing_file(
            [
                Path.cwd() / "openapi.yaml",
                _BACKEND_ROOT / "contracts" / "openapi.yaml",
                _packaged_openapi(),
            ]
        )

    @property
    def uploads_path(self) -> Path:
        """Directory where uploaded files are stored."""
        return Path(self.uploads_dir)


def sync_database_url(url: str) -> str:
    """Return a synchronous SQLAlchemy URL for Alembic.

    Args:
        url: Async database URL, usually using the ``sqlite+aiosqlite`` driver.

    Returns:
        The same URL with the first ``sqlite+aiosqlite`` driver replaced by
        ``sqlite``.
    """
    return url.replace("sqlite+aiosqlite", "sqlite", 1)
