"""Secret files stay out of logs and exception text."""

import logging
from pathlib import Path

import pytest
from pydantic import SecretStr

from aitos.utilities.secrets import read_secret_file

pytestmark = pytest.mark.unit

SECRET = "sk-test-9f3a2c7b"


def _assert_secret_hidden(secret: str, caplog: pytest.LogCaptureFixture) -> None:
    """Fail when ``secret`` appears in a log record."""
    assert secret not in caplog.text
    for record in caplog.records:
        assert secret not in record.getMessage()
        assert secret not in str(record.args)
        if record.exc_info is not None and record.exc_info[1] is not None:
            assert secret not in str(record.exc_info[1])


def test_empty_path_returns_none() -> None:
    assert read_secret_file("") is None


def test_missing_file_returns_none(tmp_path: Path) -> None:
    assert read_secret_file(str(tmp_path / "absent.txt")) is None


@pytest.mark.parametrize("contents", ["", " \n\t"])
def test_empty_file_returns_none(tmp_path: Path, contents: str) -> None:
    path = tmp_path / "key.txt"
    path.write_text(contents, encoding="utf-8")

    assert read_secret_file(str(path)) is None


def test_stripped_value_is_returned_without_a_warning(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    path = tmp_path / "key.txt"
    path.write_text(f"\n  {SECRET}\t\n", encoding="utf-8")
    path.chmod(0o600)
    caplog.set_level(logging.DEBUG)

    loaded = read_secret_file(str(path))

    assert isinstance(loaded, SecretStr)
    assert loaded.get_secret_value() == SECRET
    assert SECRET not in str(loaded)
    assert SECRET not in repr(loaded)
    assert caplog.records == []
    _assert_secret_hidden(SECRET, caplog)


@pytest.mark.parametrize("mode", [0o640, 0o604, 0o644])
def test_permission_warning_names_the_path_and_not_the_secret(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    mode: int,
) -> None:
    path = tmp_path / "key.txt"
    path.write_text(f"  {SECRET}\n", encoding="utf-8")
    path.chmod(mode)
    caplog.set_level(logging.DEBUG)

    loaded = read_secret_file(str(path))

    assert isinstance(loaded, SecretStr)
    assert loaded.get_secret_value() == SECRET
    warnings = [record for record in caplog.records if record.levelno >= logging.WARNING]
    assert len(warnings) == 1
    assert warnings[0].name == "aitos.utilities.secrets"
    assert str(path) in warnings[0].getMessage()
    assert "readable by the group or by other users" in warnings[0].getMessage()
    _assert_secret_hidden(SECRET, caplog)
