"""AiToS backend."""

from importlib.metadata import PackageNotFoundError, version


def package_version() -> str:
    """Return the installed version, or 1.0.0 when git has no release tag."""
    try:
        return version("aitos-backend")
    except PackageNotFoundError:
        return "1.0.0"


__version__ = package_version()
