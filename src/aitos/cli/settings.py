"""Load CLI settings from the user env file and the working directory.

``analyze``, ``generate``, and ``setup`` call ``load_cli_settings`` before they
open Tika or Ollama. ``analyze`` and ``generate`` replace the Tika or Ollama URL
when the matching command flag is set.
"""

from pathlib import Path

from aitos.cli.paths import user_env_file
from aitos.config import Settings


def load_cli_settings() -> Settings:
    """Load settings from the user env file, then ``./.env``, then the environment.

    Later files override earlier ones. Environment variables override both files.

    Returns:
        Settings for this process, including the Tika and Ollama URLs.
    """
    return Settings(_env_file=(user_env_file(), Path(".env")))
