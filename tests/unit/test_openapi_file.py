"""OpenAPI document lookup for a checkout and an installed wheel."""

from pathlib import Path

import pytest

from aitos.config import Settings

pytestmark = pytest.mark.unit


def test_openapi_file_prefers_the_checkout_contract(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    checkout = tmp_path / "contracts" / "openapi.yaml"
    checkout.parent.mkdir()
    checkout.write_text("openapi: checkout\n", encoding="utf-8")
    packaged = tmp_path / "packaged.yaml"
    packaged.write_text("openapi: packaged\n", encoding="utf-8")
    monkeypatch.setattr("aitos.config._BACKEND_ROOT", tmp_path)
    monkeypatch.setattr("aitos.config._packaged_openapi", lambda: packaged)
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)

    assert Settings().openapi_file == checkout


def test_openapi_file_uses_the_packaged_contract_outside_a_checkout(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    packaged = tmp_path / "openapi.yaml"
    packaged.write_text("openapi: packaged\n", encoding="utf-8")
    monkeypatch.setattr("aitos.config._BACKEND_ROOT", tmp_path / "not-a-checkout")
    monkeypatch.setattr("aitos.config._packaged_openapi", lambda: packaged)
    monkeypatch.chdir(tmp_path)

    assert Settings().openapi_file == packaged


def test_packaged_contract_matches_the_published_file() -> None:
    from importlib.resources import files

    root = Path(__file__).resolve().parents[2]
    packaged = (files("aitos") / "contracts" / "openapi.yaml").read_text(encoding="utf-8")
    published = (root / "contracts" / "openapi.yaml").read_text(encoding="utf-8")

    assert packaged == published
    assert packaged.startswith("openapi:")
