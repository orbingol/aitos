# isort: skip_file
# ruff: noqa: E402
"""OpenAPI schema used by the contract tests.

``HYPOTHESIS_STORAGE_DIRECTORY`` is set before Schemathesis imports Hypothesis,
so example databases stay out of the worktree.
"""

import os
import tempfile
from pathlib import Path

if not os.environ.get("HYPOTHESIS_STORAGE_DIRECTORY"):
    os.environ["HYPOTHESIS_STORAGE_DIRECTORY"] = tempfile.mkdtemp(prefix="aitos-hypothesis-")

import schemathesis
from schemathesis.config import (
    CoveragePhaseConfig,
    ChecksConfig,
    GenerationConfig,
    HealthCheck,
    NotAServerErrorConfig,
    PhasesConfig,
    PositiveDataAcceptanceConfig,
    ProjectConfig,
    ProjectsConfig,
    SchemathesisConfig,
    StatefulPhaseConfig,
)
from schemathesis.generation import GenerationMode

from tests.contract.profile import MAX_EXAMPLES, SEED, STATEFUL

SPEC_PATH = Path(__file__).resolve().parents[2] / "contracts" / "openapi.yaml"

schema = schemathesis.openapi.from_path(
    SPEC_PATH,
    config=SchemathesisConfig(
        seed=SEED,
        suppress_health_check=[
            HealthCheck.too_slow,
            HealthCheck.filter_too_much,
            HealthCheck.data_too_large,
        ],
        projects=ProjectsConfig(
            default=ProjectConfig(
                # The spec is loaded from a file and its server URL is relative.
                # Without this, generated calls use file:// and never reach the app.
                base_url="http://testserver",
                generation=GenerationConfig(
                    modes=[GenerationMode.POSITIVE, GenerationMode.NEGATIVE],
                    max_examples=MAX_EXAMPLES,
                    database=os.environ["HYPOTHESIS_STORAGE_DIRECTORY"],
                ),
                checks=ChecksConfig(
                    positive_data_acceptance=PositiveDataAcceptanceConfig(
                        expected_statuses=["2xx", "3xx", "400", "401", "403", "404", "409", "429", "5xx"],
                    ),
                    not_a_server_error=NotAServerErrorConfig(enabled=False),
                ),
                phases=PhasesConfig(
                    coverage=CoveragePhaseConfig(unexpected_methods=set()),
                    stateful=StatefulPhaseConfig(enabled=STATEFUL),
                ),
            )
        ),
    ),
)
