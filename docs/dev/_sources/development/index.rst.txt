:orphan:

Development
===========

These pages are how you run a checkout, check a change, and build the CLI wheel.
``uv run poe`` is for people working from source. Agents run
``scripts/container.sh`` and install nothing on the agent machine.

Command forms
-------------

Each page shows the poe task first, then the container command agents run.
``scripts/container.sh`` selects Docker Compose or opossum. See :doc:`docker`.

You set ``COMPOSE_FILE`` when the service comes from the dev stack. You leave
it unset for ``lint``, ``cli``, and ``ollama-init``. Those services use a
profile on ``docker-compose.yml``.

.. code-block:: bash

   uv run poe up

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh up

The first command is the source form of the second. Both start the dev stack.
:doc:`uv-and-poe` lists every task.

Pages
-----

uv and poe
~~~~~~~~~~

:doc:`uv-and-poe` installs uv, syncs the checkout with ``uv sync --all-extras``,
and tables every task in ``.poe_tasks.toml``.

Containers
~~~~~~~~~~

:doc:`docker` covers the two compose sets, the profiles, and opossum.
Production is ``docker-compose.yml`` and publishes only port 8080. Dev is
``COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml`` and publishes 3000,
3001, 3002, 9998, and 11434.

Worktrees
~~~~~~~~~

:doc:`worktrees` is ``scripts/worktree.sh``. Each linked checkout gets its own
Compose project, host ports, and image tags. The main checkout keeps the
ports above.

Testing
~~~~~~~

:doc:`testing` runs ``poe test``, ``test-cov``, ``test-integration``,
``test-contract``, ``test-cli``, ``test-system``, ``test-live``,
``test-coverage``, and ``test-stack``. It also covers coverage gates, the
frontend checks, and the Python 3.12 to 3.15 matrix.

Linting
~~~~~~~

:doc:`linting` runs pre-commit, ruff (including the ``D`` docstring rules),
doc8, and the frontend lint commands.

API contract
~~~~~~~~~~~~

:doc:`api-contract` is how you edit ``contracts/openapi.yaml``, regenerate the Pydantic
models with ``poe generate-models``, and regenerate the TypeScript types with
``npm run gen:api``.

Database
~~~~~~~~

:doc:`database` is the SQLite file on the ``backend_data`` volume. The
entrypoint runs Alembic on start. You add a revision in the backend container.

Documentation
~~~~~~~~~~~~~

:doc:`docs` builds and serves this Sphinx site, publishes it with
``.github/workflows/publish-docs.yml``, adds a page, and states the
Google docstring rules the API reference renders.

Agent notes
~~~~~~~~~~~

:doc:`agents` is :repo:`AGENTS.md` and the optional :repo:`AGENTS.local.md-example`
template. Local notes stay gitignored.

Release
~~~~~~~

:doc:`release` builds the wheel in a container and follows
``.github/workflows/publish-wheel.yml``. You keep the wheel off the agent machine.
The smoke test installs it inside a Python image.
