# Lightweight mock Ollama server used by backend integration tests.
FROM python:3.14-slim

WORKDIR /app
COPY server.py .
EXPOSE 11434
CMD ["python", "server.py"]
