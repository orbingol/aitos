"""Database models and sessions.

The API process owns one engine from ``aitos.db.database``. A request borrows a
session, and the repositories under ``aitos.db.repositories`` read and write
``Resume``, ``JobDescription``, and ``Report`` rows before that session commits.
"""
