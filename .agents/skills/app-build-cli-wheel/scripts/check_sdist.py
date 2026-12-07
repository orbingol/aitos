"""Check that a built aitos sdist holds the Python package, its tests, and nothing else.

Run from the repository root with the sdist path as the only argument::

    python .agents/skills/app-build-cli-wheel/scripts/check_sdist.py dist/aitos-0.0.0.tar.gz

The script uses the standard library only. It exits 1 and lists every problem when the sdist does not match.
"""

import sys
import tarfile
from pathlib import Path, PurePosixPath

ALLOWED_TOP_LEVEL = {
    "LICENSE",
    "MANIFEST.in",
    "PKG-INFO",
    "README.md",
    "README.project.md",
    "alembic.ini",
    "contracts",
    "migrations",
    "pyproject.toml",
    "setup.cfg",
    "src",
    "tests",
    "uv.lock",
}
REQUIRED = ["LICENSE", "PKG-INFO", "pyproject.toml", "README.project.md", "contracts/openapi.yaml", "alembic.ini"]
TREES = ["src/aitos", "tests", "migrations"]


def tree_files(root: Path, tree: str) -> set[str]:
    """List the files under one source directory, without bytecode.

    Args:
        root: Repository root.
        tree: Directory relative to the root.

    Returns:
        Root-relative POSIX paths.
    """
    return {
        path.relative_to(root).as_posix()
        for path in (root / tree).rglob("*")
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc" and path.name != ".DS_Store"
    }


def check(sdist_path: Path, root: Path) -> list[str]:
    """Compare one sdist with the repository.

    Args:
        sdist_path: The built ``.tar.gz`` file.
        root: Repository root.

    Returns:
        One message per problem. Empty when the sdist is complete and clean.
    """
    prefix = sdist_path.name.removesuffix(".tar.gz")
    with tarfile.open(sdist_path) as sdist:
        members = [member.name for member in sdist.getmembers() if member.isfile()]

    errors: list[str] = []
    names: set[str] = set()
    for member in members:
        path = PurePosixPath(member)
        if path.parts[0] != prefix:
            errors.append(f"outside {prefix}/: {member}")
            continue
        names.add(PurePosixPath(*path.parts[1:]).as_posix())

    for name in sorted(names):
        path = PurePosixPath(name)
        if path.parts[0] not in ALLOWED_TOP_LEVEL:
            errors.append(f"file must not be in the sdist: {name}")
        if "__pycache__" in path.parts or name.endswith((".pyc", ".pyo")):
            errors.append(f"bytecode in the sdist: {name}")

    errors.extend(f"missing from the sdist: {name}" for name in REQUIRED if name not in names)
    for tree in TREES:
        errors.extend(f"missing from the sdist: {name}" for name in sorted(tree_files(root, tree) - names))
    return errors


def main(argv: list[str]) -> int:
    """Check the sdist named on the command line.

    Args:
        argv: ``sys.argv``. The second item is the sdist path.

    Returns:
        0 when the sdist is complete, 1 when a check fails, 2 on bad usage.
    """
    if len(argv) != 2:
        print(f"usage: {argv[0]} dist/aitos-<version>.tar.gz", file=sys.stderr)
        return 2
    sdist_path = Path(argv[1])
    errors = check(sdist_path, Path.cwd())
    if errors:
        print(f"{sdist_path.name}: {len(errors)} problem(s)", file=sys.stderr)
        for message in errors:
            print(f"  - {message}", file=sys.stderr)
        return 1
    print(f"{sdist_path.name}: holds the package, tests, contract, and migrations, and nothing else")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
