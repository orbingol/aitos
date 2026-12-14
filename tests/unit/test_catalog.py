"""Recommended model catalog."""

from pathlib import Path

import pytest

from aitos.services.catalog import ModelCatalog

pytestmark = pytest.mark.unit

_PROMPTS = Path(__file__).resolve().parents[2] / "src" / "aitos" / "prompts"


def test_catalog_reads_the_shipped_file() -> None:
    names = [item["name"] for item in ModelCatalog(_PROMPTS).recommended()]
    assert "gemma4:e2b" in names
    assert "gemma4:e4b" in names
    assert "qwen4:35b-a3b" in names
    assert all("mlx" not in name for name in names)


def test_catalog_swaps_mlx_tags_on_the_shipped_file() -> None:
    names = [item["name"] for item in ModelCatalog(_PROMPTS, mlx=True).recommended()]
    assert "qwen4:35b-a3b-mlx-bf16" in names
    assert "gemma4:e2b-mlx" in names
    assert "gemma4:e4b-mlx" in names
    assert "qwen4:35b-a3b" not in names
    assert "gpt-oss:20b" in names
    assert "deepseek-r1:14b" in names


def test_catalog_returns_nothing_when_the_file_is_missing(tmp_path: Path) -> None:
    assert ModelCatalog(tmp_path).recommended() == []
    assert ModelCatalog(tmp_path, mlx=True).recommended() == []


def test_catalog_accepts_plain_strings(tmp_path: Path) -> None:
    (tmp_path / "recommended-models.yaml").write_text(
        "models:\n  - gemma3:latest\n  - name: qwen3:latest\n  - 7\n",
        encoding="utf-8",
    )
    assert ModelCatalog(tmp_path).recommended() == [
        {"name": "gemma3:latest"},
        {"name": "qwen3:latest"},
    ]
    assert ModelCatalog(tmp_path, mlx=True).recommended() == [
        {"name": "gemma3:latest"},
        {"name": "qwen3:latest"},
    ]


def test_catalog_uses_the_first_apple_alternative(tmp_path: Path) -> None:
    (tmp_path / "recommended-models.yaml").write_text(
        "models:\n"
        "  - name: gemma4:e4b\n"
        "    alt:\n"
        "      - nvidia: gemma4:e4b-nvidia\n"
        "      - apple: '   '\n"
        "      - apple: gemma4:e4b-mlx\n"
        "      - apple: gemma4:e4b-mlx-later\n"
        "  - name: gpt-oss:20b\n"
        "  - name: deepseek-r1:14b\n"
        "    alt: not-a-list\n"
        "  - plain:latest\n"
        "  - alt:\n"
        "      - apple: skipped\n",
        encoding="utf-8",
    )
    standard = [
        {"name": "gemma4:e4b"},
        {"name": "gpt-oss:20b"},
        {"name": "deepseek-r1:14b"},
        {"name": "plain:latest"},
    ]
    swapped = [
        {"name": "gemma4:e4b-mlx"},
        {"name": "gpt-oss:20b"},
        {"name": "deepseek-r1:14b"},
        {"name": "plain:latest"},
    ]
    assert ModelCatalog(tmp_path).recommended() == standard
    assert ModelCatalog(tmp_path, mlx=True).recommended() == swapped
