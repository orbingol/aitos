"""Record presenter conversions."""

from datetime import UTC, datetime

import pytest

from aitos.api.presenters import RecordPresenter

pytestmark = pytest.mark.unit


def test_presenter_normalizes_timestamps_json_and_scores() -> None:
    presenter = RecordPresenter()
    naive = datetime(2026, 1, 2, 3, 4, 5)
    aware = naive.replace(tzinfo=UTC)

    stamped = presenter.as_utc(naive)
    assert stamped.tzinfo is UTC
    assert presenter.as_utc(aware) is aware

    assert presenter.json_object("not json") == {}
    assert presenter.json_object("[1]") == {}
    assert presenter.json_object('{"overall_score": 85}') == {"overall_score": 85}

    assert presenter.overall_score("{}") == 0
    assert presenter.overall_score('{"overall_score": null}') == 0
    assert presenter.overall_score('{"overall_score": "85"}') == 85
    assert presenter.overall_score('{"overall_score": {"bad": true}}') == 0
    assert presenter.overall_score("[]") == 0
