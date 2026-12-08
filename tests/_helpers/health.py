"""Poll ``GET /health`` until the server answers."""

from __future__ import annotations

import time
import urllib.error
import urllib.request


def wait_for_health(url: str, *, timeout_s: float = 30, interval_s: float = 0.25) -> None:
    """Block until ``url`` returns HTTP 200 or ``timeout_s`` elapses.

    Args:
        url: Absolute health URL, including the scheme and ``/health``.
        timeout_s: Seconds to keep trying.
        interval_s: Delay between attempts.

    Raises:
        TimeoutError: The endpoint did not return 200 in time.
    """
    deadline = time.monotonic() + timeout_s
    last_error = "no response"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
                last_error = f"status {response.status}"
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = str(exc)
        time.sleep(interval_s)
    raise TimeoutError(f"health check did not succeed for {url}: {last_error}")
