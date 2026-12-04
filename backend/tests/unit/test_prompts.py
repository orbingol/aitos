"""Prompt template selection."""

from pathlib import Path

import pytest

from aitos.services.prompts import PromptBuilder

pytestmark = pytest.mark.unit

PROMPTS = Path(__file__).resolve().parents[2] / "prompts"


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


def test_prompt_template_is_cached() -> None:
    builder = PromptBuilder(PROMPTS)
    assert builder.build("gemma3", "a", "b") == builder.build("gemma3", "a", "b")
