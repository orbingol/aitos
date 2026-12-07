"""Check the files and metadata of a built aitos wheel against the source tree.

Run from the repository root with the wheel path as the only argument::

    python .agents/skills/app-build-cli-wheel/scripts/check_wheel.py dist/aitos-0.0.0-py3-none-any.whl

The script uses the standard library only, so any Python 3.12 image can run it.
It exits 1 and lists every problem when the wheel does not match.
"""

import re
import sys
import tomllib
import zipfile
from email.parser import Parser
from pathlib import Path, PurePosixPath

PACKAGE = "aitos"
ENTRY_POINT = "aitos = aitos.cli.app:main"
FORBIDDEN_PARTS = {"tests", "docs", "apps", "scripts", "docker", ".examples", "__pycache__"}
FORBIDDEN_TOP_LEVEL = {"contracts", "migrations"}
FORBIDDEN_SUFFIXES = (".pyc", ".pyo")


def normalize_requirement(text: str) -> str:
    """Lowercase a requirement and drop its whitespace and quote style.

    Args:
        text: A requirement string from ``pyproject.toml`` or ``METADATA``.

    Returns:
        A form that compares equal for the same requirement.
    """
    return re.sub(r"\s+", "", text).replace("'", '"').lower()


def source_files(root: Path) -> set[str]:
    """List the package files the wheel must carry.

    Args:
        root: Repository root.

    Returns:
        Wheel-relative paths of every module, prompt, contract, and migration file under ``src/aitos``.
    """
    package = root / "src" / PACKAGE
    modules = {path for path in package.rglob("*.py") if "__pycache__" not in path.parts}
    prompts = set((package / "prompts").glob("*.yaml"))
    contracts = set((package / "contracts").glob("*.yaml"))
    migrations = {path for path in (package / "migrations").rglob("*") if path.is_file() and "__pycache__" not in path.parts and path.name != ".DS_Store"}
    return {path.relative_to(root / "src").as_posix() for path in modules | prompts | contracts | migrations}


def check(wheel_path: Path, root: Path) -> list[str]:
    """Compare one wheel with the project files.

    Args:
        wheel_path: The built ``.whl`` file.
        root: Repository root that holds ``pyproject.toml``, ``LICENSE``, and ``src``.

    Returns:
        One message per problem. Empty when the wheel is complete.
    """
    errors: list[str] = []
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]

    parts = wheel_path.name.removesuffix(".whl").split("-")
    if len(parts) != 5 or parts[0] != PACKAGE:
        return [f"unexpected wheel file name: {wheel_path.name}"]
    version = parts[1]
    if parts[2:] != ["py3", "none", "any"]:
        errors.append(f"wheel tag is {'-'.join(parts[2:])}, expected py3-none-any")
    dist_info = f"{PACKAGE}-{version}.dist-info"

    with zipfile.ZipFile(wheel_path) as wheel:
        names = {name for name in wheel.namelist() if not name.endswith("/")}

        def read(name: str) -> str:
            return wheel.read(name).decode("utf-8")

        top_levels = {name.split("/", 1)[0] for name in names}
        if top_levels != {PACKAGE, dist_info}:
            errors.append(f"top-level entries are {sorted(top_levels)}, expected {sorted({PACKAGE, dist_info})}")

        for name in sorted(names):
            path = PurePosixPath(name)
            forbidden_top = path.parts[0] in FORBIDDEN_TOP_LEVEL
            forbidden_part = bool(FORBIDDEN_PARTS.intersection(path.parts))
            if forbidden_top or forbidden_part or name.endswith(FORBIDDEN_SUFFIXES) or ".egg-info" in name:
                errors.append(f"file must not be in the wheel: {name}")

        packaged = {name for name in names if name.startswith(f"{PACKAGE}/")}
        expected = source_files(root)
        errors.extend(f"missing from the wheel: {name}" for name in sorted(expected - packaged))
        errors.extend(f"not in src/{PACKAGE}: {name}" for name in sorted(packaged - expected))

        required = ["METADATA", "WHEEL", "RECORD", "entry_points.txt", *(f"licenses/{name}" for name in project["license-files"])]
        for name in required:
            if f"{dist_info}/{name}" not in names:
                errors.append(f"missing from the wheel: {dist_info}/{name}")
        if errors:
            return errors

        for name in project["license-files"]:
            if read(f"{dist_info}/licenses/{name}") != (root / name).read_text(encoding="utf-8"):
                errors.append(f"{dist_info}/licenses/{name} differs from {name}")

        record = {line.split(",", 1)[0] for line in read(f"{dist_info}/RECORD").splitlines() if line}
        errors.extend(f"not listed in RECORD: {name}" for name in sorted(names - record))

        if ENTRY_POINT not in [line.strip() for line in read(f"{dist_info}/entry_points.txt").splitlines()]:
            errors.append(f"entry_points.txt does not declare `{ENTRY_POINT}`")

        metadata = Parser().parsestr(read(f"{dist_info}/METADATA"))

    expected_fields = {
        "Name": PACKAGE,
        "Version": version,
        "Requires-Python": project["requires-python"],
        "License-Expression": project["license"],
        "Description-Content-Type": "text/markdown",
    }
    for field, value in expected_fields.items():
        if metadata.get(field) != value:
            errors.append(f"METADATA {field} is {metadata.get(field)!r}, expected {value!r}")

    license_files = sorted(metadata.get_all("License-File") or [])
    if license_files != sorted(project["license-files"]):
        errors.append(f"METADATA License-File is {license_files}, expected {sorted(project['license-files'])}")

    extras = sorted(metadata.get_all("Provides-Extra") or [])
    if extras != sorted(project["optional-dependencies"]):
        errors.append(f"METADATA Provides-Extra is {extras}, expected {sorted(project['optional-dependencies'])}")

    wanted = {normalize_requirement(item) for item in project["dependencies"]}
    for extra, items in project["optional-dependencies"].items():
        wanted |= {normalize_requirement(f'{item}; extra == "{extra}"') for item in items}
    declared = {normalize_requirement(item) for item in metadata.get_all("Requires-Dist") or []}
    errors.extend(f"METADATA Requires-Dist is missing {item}" for item in sorted(wanted - declared))
    errors.extend(f"METADATA Requires-Dist has extra entry {item}" for item in sorted(declared - wanted))

    readme = (root / project["readme"]).read_text(encoding="utf-8").strip()
    if metadata.get_payload().strip() != readme:
        errors.append(f"METADATA description does not match {project['readme']}")

    return errors


def main(argv: list[str]) -> int:
    """Check the wheel named on the command line.

    Args:
        argv: ``sys.argv``. The second item is the wheel path.

    Returns:
        0 when the wheel is complete, 1 when a check fails, 2 on bad usage.
    """
    if len(argv) != 2:
        print(f"usage: {argv[0]} dist/aitos-<version>-py3-none-any.whl", file=sys.stderr)
        return 2
    wheel_path = Path(argv[1])
    errors = check(wheel_path, Path.cwd())
    if errors:
        print(f"{wheel_path.name}: {len(errors)} problem(s)", file=sys.stderr)
        for message in errors:
            print(f"  - {message}", file=sys.stderr)
        return 1
    print(f"{wheel_path.name}: contents and metadata match the source tree")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
