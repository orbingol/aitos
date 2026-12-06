"""Runtime settings loaded from the environment."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ROOT = Path(__file__).resolve().parents[2]


def _existing_dir(candidates: list[Path]) -> Path:
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return candidates[0]


def _existing_file(candidates: list[Path]) -> Path:
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0]


class Settings(BaseSettings):
    """Process configuration.

    Environment variables use the field names in upper snake case, for example
    ``TIKA_URL`` and ``OLLAMA_URL``.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    backend_port: int = 3000
    database_url: str = "sqlite+aiosqlite:///./.data/aitos.db"
    uploads_dir: str = "./.data/uploads"
    tika_enable: bool = True
    tika_url: str = "http://localhost:9998"
    tika_timeout_ms: int = 10_000
    ollama_url: str = "http://localhost:11434"
    ollama_mlx: bool = False
    prompts_dir: str = ""
    openapi_path: str = ""
    swagger_ui_version: str = "5.32.2"

    @property
    def prompts_path(self) -> Path:
        if self.prompts_dir:
            return Path(self.prompts_dir)
        return _existing_dir(
            [
                Path.cwd() / "prompts",
                _BACKEND_ROOT / "prompts",
                _BACKEND_ROOT.parent / "prompts",
            ]
        )

    @property
    def openapi_file(self) -> Path:
        if self.openapi_path:
            return Path(self.openapi_path)
        return _existing_file([Path.cwd() / "openapi.yaml", _BACKEND_ROOT / "openapi.yaml"])

    @property
    def uploads_path(self) -> Path:
        return Path(self.uploads_dir)


def sync_database_url(url: str) -> str:
    """Return a synchronous SQLAlchemy URL for Alembic."""

    return url.replace("sqlite+aiosqlite", "sqlite", 1)
