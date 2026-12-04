"""Map database rows onto response models."""

import json
from datetime import UTC, datetime
from typing import Any


class RecordPresenter:
    """Shared conversions for dates and stored JSON reports."""

    def as_utc(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value

    def json_object(self, raw: str) -> dict[str, Any]:
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        if isinstance(parsed, dict):
            return parsed
        return {}

    def overall_score(self, raw: str) -> float:
        score = self.json_object(raw).get("overall_score") or 0
        try:
            return float(score)
        except (TypeError, ValueError):
            return 0.0
