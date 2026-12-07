# Lightweight mock OpenAI-compatible server used by backend integration tests.
FROM python:3.12-slim

WORKDIR /app
COPY server.py .
EXPOSE 8000
CMD ["python", "server.py"]
