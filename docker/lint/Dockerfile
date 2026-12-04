# Image for pre-commit. Build from the repository root.
FROM node:24-bookworm

RUN apt-get update -qq \
    && apt-get install -y -qq --no-install-recommends ca-certificates git \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

CMD ["uvx", "pre-commit", "run", "--all-files"]
