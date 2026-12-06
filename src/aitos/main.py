"""ASGI entrypoint. Uvicorn loads ``app`` from this module."""

from aitos.app import AitosApplication
from aitos.config import Settings

app = AitosApplication(Settings()).build()
