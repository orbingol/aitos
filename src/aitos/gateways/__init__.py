"""Clients for services outside this process.

A request that stores an upload calls the Tika client. A request that scores
a resume or rewrites one calls a language-model gateway. ``OllamaGateway``
talks to a local Ollama daemon and can install or delete models.
``OpenAICompatGateway`` talks to an OpenAI-compatible chat API.
Health checks call the clients they need. The clients do not import FastAPI
or the database, so the services can use them from the API and from the CLI.
"""
