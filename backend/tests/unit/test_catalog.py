"""Recommended model catalog."""

from pathlib import Path

import pytest

from aitos.services.catalog import ModelCatalog

pytestmark = pytest.mark.unit


def test_catalog_reads_the_shipped_file() -> None:
    prompts = Path(__file__).resolve().parents[2] / "prompts"
    names = [item["name"] for item in ModelCatalog(prompts).recommended()]
    assert "gemma4:26b" in names
    assert "gpt-oss:20b" in names


def test_catalog_returns_nothing_when_the_file_is_missing(tmp_path: Path) -> None:
    assert ModelCatalog(tmp_path).recommended() == []


def test_catalog_accepts_plain_strings(tmp_path: Path) -> None:
    (tmp_path / "recommended-models.yaml").write_text(
        "models:\n  - gemma3:latest\n  - name: qwen3:latest\n  - 7\n",
        encoding="utf-8",
    )
    assert ModelCatalog(tmp_path).recommended() == [
        {"name": "gemma3:latest"},
        {"name": "qwen3:latest"},
    ]
