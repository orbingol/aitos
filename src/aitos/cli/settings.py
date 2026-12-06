"""Load CLI settings from the user env file and the working directory."""

from pathlib import Path

from aitos.cli.paths import user_env_file
from aitos.config import Settings


def load_cli_settings() -> Settings:
    """Load settings from the user env file, then ``./.env``, then the environment.

    Later files override earlier ones. Environment variables override both files.
    """

    return Settings(_env_file=(user_env_file(), Path(".env")))
