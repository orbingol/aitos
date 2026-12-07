"""CLI config and data directory lookup."""

from pathlib import Path

import pytest

from aitos.cli.paths import config_dir, data_dir, database_file, uploads_directory, user_env_file

pytestmark = pytest.mark.unit


def test_unset_overrides_use_the_home_directories(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    home.mkdir()
    _set_dirs(monkeypatch, home=home, xdg_config=None, xdg_data=None, aitos_home=None)

    assert config_dir() == home / ".config" / "aitos"
    assert data_dir() == home / ".local" / "share" / "aitos"
    assert database_file() == home / ".local" / "share" / "aitos" / "aitos.db"
    assert uploads_directory() == home / ".local" / "share" / "aitos" / "uploads"
    assert user_env_file() == home / ".config" / "aitos" / "aitos.env"
    assert not config_dir().exists()
    assert not data_dir().exists()


def test_xdg_directories_override_home_even_when_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    (home / ".config" / "aitos").mkdir(parents=True)
    (home / ".local" / "share" / "aitos").mkdir(parents=True)
    xdg_config = tmp_path / "xdg-config"
    xdg_data = tmp_path / "xdg-data"
    _set_dirs(monkeypatch, home=home, xdg_config=str(xdg_config), xdg_data=str(xdg_data), aitos_home=None)

    assert config_dir() == xdg_config / "aitos"
    assert data_dir() == xdg_data / "aitos"
    assert user_env_file() == xdg_config / "aitos" / "aitos.env"
    assert not config_dir().exists()
    assert not data_dir().exists()


def test_aitos_home_overrides_xdg_even_when_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    (home / ".config" / "aitos").mkdir(parents=True)
    (home / ".local" / "share" / "aitos").mkdir(parents=True)
    xdg_config = tmp_path / "xdg-config"
    xdg_data = tmp_path / "xdg-data"
    xdg_config.mkdir()
    xdg_data.mkdir()
    aitos_home = tmp_path / "aitos-home"
    _set_dirs(
        monkeypatch,
        home=home,
        xdg_config=str(xdg_config),
        xdg_data=str(xdg_data),
        aitos_home=str(aitos_home),
    )

    assert config_dir() == aitos_home / "config"
    assert data_dir() == aitos_home / "data"
    assert user_env_file() == aitos_home / "config" / "aitos.env"
    assert not aitos_home.exists()


def test_config_and_data_follow_their_own_xdg_variables(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    home.mkdir()
    xdg_config = tmp_path / "xdg-config"
    _set_dirs(monkeypatch, home=home, xdg_config=str(xdg_config), xdg_data=None, aitos_home=None)

    assert config_dir() == xdg_config / "aitos"
    assert data_dir() == home / ".local" / "share" / "aitos"


def test_empty_aitos_home_falls_through_to_xdg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    home.mkdir()
    xdg_config = tmp_path / "xdg-config"
    xdg_data = tmp_path / "xdg-data"
    _set_dirs(monkeypatch, home=home, xdg_config=str(xdg_config), xdg_data=str(xdg_data), aitos_home="")

    assert config_dir() == xdg_config / "aitos"
    assert data_dir() == xdg_data / "aitos"


def test_empty_xdg_variables_fall_back_to_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    home.mkdir()
    _set_dirs(monkeypatch, home=home, xdg_config="", xdg_data="", aitos_home=None)

    assert config_dir() == home / ".config" / "aitos"
    assert data_dir() == home / ".local" / "share" / "aitos"


def test_tilde_in_override_variables_expands_from_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    home.mkdir()
    _set_dirs(monkeypatch, home=home, xdg_config="~/xdg-config", xdg_data="~/xdg-data", aitos_home=None)

    assert config_dir() == home / "xdg-config" / "aitos"
    assert data_dir() == home / "xdg-data" / "aitos"

    _set_dirs(monkeypatch, home=home, xdg_config="~/xdg-config", xdg_data="~/xdg-data", aitos_home="~/aitos")

    assert config_dir() == home / "aitos" / "config"
    assert data_dir() == home / "aitos" / "data"


def _set_dirs(
    monkeypatch: pytest.MonkeyPatch,
    *,
    home: Path,
    xdg_config: str | None,
    xdg_data: str | None,
    aitos_home: str | None,
) -> None:
    monkeypatch.setenv("HOME", str(home))
    _set_or_clear(monkeypatch, "XDG_CONFIG_HOME", xdg_config)
    _set_or_clear(monkeypatch, "XDG_DATA_HOME", xdg_data)
    _set_or_clear(monkeypatch, "AITOS_HOME", aitos_home)


def _set_or_clear(monkeypatch: pytest.MonkeyPatch, name: str, value: str | None) -> None:
    if value is None:
        monkeypatch.delenv(name, raising=False)
    else:
        monkeypatch.setenv(name, value)
