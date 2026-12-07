"""Map database rows onto response models.

Routers call these conversions after a repository read and before they build
the response. Timestamps become timezone-aware, and stored report JSON is
parsed for the score and the report body.
"""

import json
from datetime import UTC, datetime
from typing import Any


class RecordPresenter:
    """Shared conversions for dates and stored JSON reports.

    Resume, job, and report routes use one instance to format timestamps and
    to read scores out of the stored report JSON.
    """

    def as_utc(self, value: datetime) -> datetime:
        """Return ``value`` as a timezone-aware timestamp.

        Args:
            value: Timestamp stored on a resume, job, or report.

        Returns:
            ``value`` with UTC attached when it was naive, otherwise ``value`` unchanged.
        """
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value

    def json_object(self, raw: str) -> dict[str, Any]:
        """Parse stored report JSON into an object.

        Args:
            raw: JSON text from a report row.

        Returns:
            The parsed object, or an empty mapping when the text is invalid or not an object.
        """
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        if isinstance(parsed, dict):
            return parsed
        return {}

    def overall_score(self, raw: str) -> float:
        """Read the overall score from stored report JSON.

        Args:
            raw: JSON text from a report row.

        Returns:
            The score, or ``0`` when it is missing or not numeric.
        """
        score = self.json_object(raw).get("overall_score") or 0
        try:
            return float(score)
        except (TypeError, ValueError):
            return 0.0
