"""Clients for services outside this process.

A request that stores an upload calls the Tika client. A request that scores
a resume or rewrites one calls the Ollama client. Health checks call both.
The clients do not import FastAPI or the database, so the services can use
them from the API and from the CLI.
"""
