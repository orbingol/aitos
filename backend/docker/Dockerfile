# Backend API image. Build from the repository root so the shared prompts directory
# is in the context: docker build -f backend/docker/Dockerfile .
# The dev target reloads source; the runtime target is the production image.
FROM python:3.14-slim AS base

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# The image build cannot see the repository git directory. Compose passes the
# latest tag; 1.0.0 is the setuptools-scm fallback when that tag is absent.
ARG SETUPTOOLS_SCM_PRETEND_VERSION=1.0.0
ENV SETUPTOOLS_SCM_PRETEND_VERSION=${SETUPTOOLS_SCM_PRETEND_VERSION}

FROM base AS deps

COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

FROM deps AS dev

RUN uv sync --frozen --no-install-project
COPY backend/README.md backend/pyproject.toml backend/uv.lock backend/alembic.ini backend/openapi.yaml ./
COPY backend/src ./src
COPY prompts ./prompts
COPY backend/migrations ./migrations
COPY backend/tests ./tests
RUN uv sync --frozen
COPY backend/docker/docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

EXPOSE 3000
ENTRYPOINT ["/docker-entrypoint.sh"]
CMD ["uv", "run", "uvicorn", "aitos.main:app", "--host", "0.0.0.0", "--port", "3000", "--reload"]

FROM deps AS runtime

COPY backend/README.md backend/pyproject.toml backend/uv.lock backend/alembic.ini backend/openapi.yaml ./
COPY backend/src ./src
COPY prompts ./prompts
COPY backend/migrations ./migrations
RUN uv sync --frozen --no-dev
COPY backend/docker/docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh \
    && groupadd --gid 1000 app \
    && useradd --uid 1000 --gid app --create-home app \
    && mkdir -p /app/.data \
    && chown -R app:app /app

USER app
EXPOSE 3000
ENTRYPOINT ["/docker-entrypoint.sh"]
CMD ["uv", "run", "--no-dev", "uvicorn", "aitos.main:app", "--host", "0.0.0.0", "--port", "3000"]
