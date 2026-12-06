# Lightweight mock Ollama server used by backend integration tests.
FROM python:3.12-slim

WORKDIR /app
COPY server.py .
EXPOSE 11434
CMD ["python", "server.py"]
