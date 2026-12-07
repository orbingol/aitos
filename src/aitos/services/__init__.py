"""Application services.

Routes and the CLI call into this package once a request is in hand. File text
is extracted, a YAML prompt is filled, and Ollama's completion is split into a
score and a narrative. Health checks, the model catalog, and the tailored-CV
builder are the other entry points.
"""
