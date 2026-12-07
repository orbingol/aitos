"""Directories for the CLI's user configuration and data.

Lookup follows the environment, including when the chosen directory does not exist.
Nothing here creates directories. ``setup`` writes ``aitos.env`` in the config
directory. The API database and uploads live in the data directory, so a later
``cd`` still opens the same files. ``analyze`` and ``generate`` read the env file
before they call Tika or Ollama.
"""

import os
from pathlib import Path


def config_dir() -> Path:
    """Return ``$AITOS_HOME/config``, ``$XDG_CONFIG_HOME/aitos``, or ``~/.config/aitos``."""
    return _directory("config", "XDG_CONFIG_HOME", Path.home() / ".config" / "aitos")


def data_dir() -> Path:
    """Return ``$AITOS_HOME/data``, ``$XDG_DATA_HOME/aitos``, or ``~/.local/share/aitos``."""
    return _directory("data", "XDG_DATA_HOME", Path.home() / ".local" / "share" / "aitos")


def user_env_file() -> Path:
    """Return the user env file, ``config_dir() / "aitos.env"``."""
    return config_dir() / "aitos.env"


def database_file() -> Path:
    """Return the API SQLite file, ``data_dir() / "aitos.db"``."""
    return data_dir() / "aitos.db"


def uploads_directory() -> Path:
    """Return the API upload directory, ``data_dir() / "uploads"``."""
    return data_dir() / "uploads"


def _directory(child: str, xdg_name: str, default: Path) -> Path:
    aitos_home = _env_path("AITOS_HOME")
    if aitos_home is not None:
        return aitos_home / child
    xdg_path = _env_path(xdg_name)
    if xdg_path is not None:
        return xdg_path / "aitos"
    return default


def _env_path(name: str) -> Path | None:
    value = os.environ.get(name, "")
    if value == "":
        return None
    return Path(value).expanduser()
