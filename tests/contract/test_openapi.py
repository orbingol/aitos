"""Schema checks of the ASGI app against ``contracts/openapi.yaml``."""

import pytest
from hypothesis import HealthCheck, settings

from tests.contract.profile import MAX_EXAMPLES, SEED
from tests.contract.schema import schema

pytestmark = pytest.mark.contract


@schema.parametrize()
@settings(
    max_examples=MAX_EXAMPLES,
    deadline=None,
    suppress_health_check=[
        HealthCheck.function_scoped_fixture,
        HealthCheck.too_slow,
        HealthCheck.filter_too_much,
        HealthCheck.data_too_large,
    ],
)
def test_openapi_contract(case, asgi_client) -> None:
    try:
        case.call_and_validate(session=asgi_client, base_url="http://testserver")
    except Exception:
        print(f"schemathesis seed: {SEED}")
        raise
