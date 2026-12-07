"""AiToS backend.

The package exposes the installed version as ``__version__``. The FastAPI
application and the OpenAPI document at ``/api/openapi.json`` both publish
that version. Importing the package does not build the application.
``aitos.main`` builds it when the server starts.
"""

from importlib.metadata import PackageNotFoundError, version


def package_version() -> str:
    """Return the installed version, or ``0.0.0.dev0`` when the package is not installed."""
    try:
        return version("aitos")
    except PackageNotFoundError:
        return "0.0.0.dev0"


__version__ = package_version()
