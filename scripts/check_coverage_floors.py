#!/usr/bin/env python3
"""Fail when unit-test coverage falls under the package floors.

Reads a coverage.py JSON report (``coverage json``) and compares each gated
package's combined statement-and-branch coverage to the floors in
``pyproject.toml`` under ``[tool.aitos.coverage.package_floors]``. The overall
``fail_under`` gate stays in ``[tool.coverage.report]`` and is enforced by
coverage.py itself.

Usage::

    python scripts/check_coverage_floors.py path/to/coverage.json
"""

from __future__ import annotations

import argparse
import sys
import tomllib
from collections import defaultdict
from pathlib import Path


def _repo_root() -> Path:
    """Return the repository root that holds ``pyproject.toml``."""
    return Path(__file__).resolve().parents[1]


def _load_floors(pyproject: Path) -> dict[str, float]:
    """Load package floors from ``[tool.aitos.coverage.package_floors]``.

    Args:
        pyproject: Path to ``pyproject.toml``.

    Returns:
        Package name to minimum percent_covered.

    Raises:
        SystemExit: The section is missing or empty.
    """
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    floors = data.get("tool", {}).get("aitos", {}).get("coverage", {}).get("package_floors", {})
    if not floors:
        print(
            f"No [tool.aitos.coverage.package_floors] in {pyproject}; nothing to enforce.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    return {str(name): float(value) for name, value in floors.items()}


def _package_of(filename: str) -> str:
    """Map a coverage file path onto an ``aitos.*`` package bucket.

    Args:
        filename: Path recorded in the coverage JSON.

    Returns:
        ``aitos.<subpackage>``, bare ``aitos``, or ``other``.
    """
    parts = Path(filename).parts
    if "aitos" not in parts:
        return "other"
    index = parts.index("aitos")
    if index + 1 < len(parts) and not parts[index + 1].endswith(".py"):
        return f"aitos.{parts[index + 1]}"
    return "aitos"


def _package_percents(coverage_json: Path) -> dict[str, float]:
    """Compute combined statement-and-branch coverage per package.

    Uses the same ratio coverage.py reports as ``percent_covered`` when
    branch coverage is on: covered lines and branches over statement and
    branch counts.

    Args:
        coverage_json: Path to a ``coverage json`` report.

    Returns:
        Package name to percent_covered.
    """
    import json

    payload = json.loads(coverage_json.read_text(encoding="utf-8"))
    buckets: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    for filename, info in payload.get("files", {}).items():
        summary = info.get("summary", {})
        bucket = buckets[_package_of(filename)]
        bucket[0] += int(summary.get("num_statements", 0))
        bucket[1] += int(summary.get("covered_lines", 0))
        bucket[2] += int(summary.get("num_branches", 0))
        bucket[3] += int(summary.get("covered_branches", 0))

    percents: dict[str, float] = {}
    for package, (statements, covered, branches, covered_branches) in buckets.items():
        total = statements + branches
        if total == 0:
            continue
        percents[package] = 100.0 * (covered + covered_branches) / total
    return percents


def main(argv: list[str] | None = None) -> int:
    """Check package floors against a coverage JSON report.

    Args:
        argv: Optional argument list. Defaults to ``sys.argv[1:]``.

    Returns:
        ``0`` when every floor is met, ``1`` when a floor fails, ``2`` on
        usage or config errors.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "coverage_json",
        type=Path,
        help="coverage.py JSON report (coverage json -o ...)",
    )
    parser.add_argument(
        "--pyproject",
        type=Path,
        default=None,
        help="pyproject.toml with [tool.aitos.coverage.package_floors]",
    )
    args = parser.parse_args(argv)

    coverage_json: Path = args.coverage_json
    if not coverage_json.is_file():
        print(f"Coverage JSON not found: {coverage_json}", file=sys.stderr)
        return 2

    pyproject = args.pyproject or (_repo_root() / "pyproject.toml")
    if not pyproject.is_file():
        print(f"pyproject.toml not found: {pyproject}", file=sys.stderr)
        return 2

    floors = _load_floors(pyproject)
    percents = _package_percents(coverage_json)

    print("Package coverage floors (combined statements + branches):")
    failed = False
    for package in sorted(floors):
        floor = floors[package]
        actual = percents.get(package)
        if actual is None:
            print(f"  FAIL  {package}: no coverage data (floor {floor:.0f}%)")
            failed = True
            continue
        status = "OK" if actual + 1e-9 >= floor else "FAIL"
        if status == "FAIL":
            failed = True
        print(f"  {status:4} {package}: {actual:.2f}% (floor {floor:.0f}%)")

    if failed:
        print("One or more package coverage floors failed.", file=sys.stderr)
        return 1
    print("All package coverage floors met.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
