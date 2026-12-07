"""ASGI entrypoint. Uvicorn loads ``app`` from this module.

Importing the module reads ``Settings`` from the environment and builds the
FastAPI application. ``aitos serve`` runs that application with uvicorn.
"""

from aitos.app import AitosApplication
from aitos.config import Settings

app = AitosApplication(Settings()).build()
