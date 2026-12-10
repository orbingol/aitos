"""Schemathesis profile for the PR and full contract runs."""

import os
import secrets

PROFILE = os.environ.get("SCHEMATHESIS_PROFILE", "pr")


def _seed_from_env() -> int | None:
    """Return ``SCHEMATHESIS_SEED`` when CI passed a numeric seed."""
    raw = os.environ.get("SCHEMATHESIS_SEED", "")
    if not raw.isdigit():
        return None
    value = int(raw)
    return value or None


_FROM_ENV = _seed_from_env()

if PROFILE == "full":
    SEED = _FROM_ENV if _FROM_ENV is not None else (secrets.randbits(32) or 1)
    MAX_EXAMPLES = 500
    STATEFUL = True
elif PROFILE == "pr":
    SEED = _FROM_ENV if _FROM_ENV is not None else 20261207
    MAX_EXAMPLES = 25
    STATEFUL = False
else:
    raise RuntimeError(f"SCHEMATHESIS_PROFILE must be pr or full, got {PROFILE!r}")
