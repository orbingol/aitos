"""Load CLI settings from the user env file and the working directory.

``analyze``, ``generate``, and ``setup`` call ``load_cli_settings`` before they
open clients. ``analyze`` and ``generate`` replace the Tika or Ollama URL when
the matching command flag is set. Provider settings are fields on that same
``Settings`` object.
"""

from pathlib import Path

from aitos.cli.paths import user_env_file
from aitos.config import Settings


def load_cli_settings() -> Settings:
    """Load settings from the user env file, then ``./.env``, then the environment.

    Later files override earlier ones. Environment variables override both files.
    Provider settings, including the OpenAI-compatible key file path, are
    fields on the returned object.

    Returns:
        Settings for this process, including service URLs and provider fields.
    """
    return Settings(_env_file=(user_env_file(), Path(".env")))
