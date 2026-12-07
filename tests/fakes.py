"""In-memory stand-in for the Ollama gateway."""

import json

SAMPLE_ANALYSIS = {
    "parsing_clarity_score": 85,
    "keyword_match_score": 80,
    "formatting_safety_score": 90,
    "overall_score": 85,
    "weighted_overall_score": 84,
    "top_missing_keywords": ["Kubernetes", "GraphQL"],
    "technical_questions": ["Explain React lifecycles.", "Node.js event loop?"],
    "cultural_questions": ["Team conflict resolution?"],
    "summary": "This is a mock analysis for testing purposes.",
}


class FakeOllamaGateway:
    """Records calls and returns a fixed analysis."""

    def __init__(self) -> None:
        self.generated: list[tuple[str, str]] = []
        self.pulled: list[str] = []
        self.deleted: list[str] = []
        self.models = [
            {
                "name": "gemma3:latest",
                "size": 123,
                "modified_at": "2026-04-10T00:00:00Z",
                "details": {
                    "family": "gemma",
                    "format": "gguf",
                    "parameter_size": "4B",
                    "parent_model": "",
                },
                "remote": False,
            }
        ]

    async def generate(self, model: str, prompt: str) -> str:
        self.generated.append((model, prompt))
        narrative = "- Parsing clarity: the resume is readable."
        return json.dumps(SAMPLE_ANALYSIS) + "\n" + narrative

    async def list_models(self) -> list[dict]:
        return self.models

    async def pull(self, name: str) -> str:
        self.pulled.append(name)
        return "success"

    async def delete(self, name: str) -> None:
        self.deleted.append(name)

    async def healthy(self) -> bool:
        return True

    async def aclose(self) -> None:
        return None
