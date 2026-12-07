"""Application services.

Routes and the CLI call into this package once a request is in hand. File text
is extracted, a YAML prompt is filled, and a provider's completion is split
into a score and a narrative. The provider registry selects Ollama or, when
configured, an OpenAI-compatible server. Health checks, the model catalog,
and the tailored-CV builder are the other entry points.
"""
