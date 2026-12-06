"""Prompt template selection."""

from pathlib import Path

import pytest

from aitos.services.prompts import PromptBuilder

pytestmark = pytest.mark.unit

PROMPTS = Path(__file__).resolve().parents[2] / "src" / "aitos" / "prompts"


@pytest.mark.parametrize(
    ("model", "needle"),
    [
        ("gemma3", "ATS resume analyzer"),
        ("gemma4:26b", "ATS resume analyzer"),
        ("gpt-oss", "commercial Applicant Tracking System"),
        ("gpt-oss:20b", "commercial Applicant Tracking System"),
    ],
)
def test_prompt_follows_the_base_model_name(model: str, needle: str) -> None:
    prompt = PromptBuilder(PROMPTS).build(model, "RESUME TEXT", "JOB TEXT")
    assert needle in prompt
    assert "RESUME TEXT" in prompt
    assert "JOB TEXT" in prompt
    assert "{{RESUME}}" not in prompt


def test_prompt_rereads_a_changed_template(tmp_path: Path) -> None:
    path = tmp_path / "cv-analyzer-default.yaml"
    path.write_text("prompt: 'Hello {{RESUME}} {{JD}}'\n", encoding="utf-8")
    builder = PromptBuilder(tmp_path)
    assert builder.build("gemma3", "R", "J") == "Hello R J"
    path.write_text("prompt: 'Updated {{RESUME}} {{JD}}'\n", encoding="utf-8")
    assert builder.build("gemma3", "R", "J") == "Updated R J"
