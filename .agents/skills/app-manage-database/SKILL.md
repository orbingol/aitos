---
name: app-manage-database
description: >-
  Runs Alembic upgrades, creates a revision, and resets the backend SQLite volume.
  Use when changing tables, migrating, or wiping local resume and report data.
---

# Database

From the repository root. The database is SQLite on the `backend_data` volume at `/app/.data/aitos.db`.
The entrypoint runs `alembic upgrade head` on start. Leave Alembic off the host.

## Upgrade

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh exec backend uv run alembic upgrade head
```

## New revision

Change `src/aitos/db/models.py`, then generate a revision inside the backend container:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh exec backend uv run alembic revision --autogenerate -m "describe the change"
```

Read the generated file under `src/aitos/migrations/versions/` before relying on it. Autogenerate misses some renames and constraint changes.
The same revisions are packaged with the wheel. `aitos db create` makes a database outside Compose, and `aitos db upgrade` applies a later revision.

`reports.provider` is a non-null string. The server default is `ollama`, so rows from before `0002_report_provider` read as `ollama`.
`reports.name` is a non-null string. New rows get `Report N`. `0003_report_name` backfills older rows in creation order.
`job_descriptions.description` is a non-null string (optional blurb; empty by default). Added in `0004_jd_description`.
A new revision that touches `reports` should keep both report columns.

## Reset local data

This deletes stored resumes, job descriptions, and reports:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh stop backend
docker volume rm aitos_backend_data
```

With opossum, remove the volume opossum created for `backend_data` (its name is printed by `opossum volume ls`).
Then start the backend again. The entrypoint creates an empty database and upgrades it.
