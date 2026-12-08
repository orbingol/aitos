Testing
=======

You run the unit tests with ``uv run poe test`` when you work from source.
Agents run pytest in the backend container. The dev ``COMPOSE_FILE`` matters
there: pytest is in the ``dev`` group, and the runtime image does not install
that group.

From source
-----------

.. code-block:: bash

   uv run poe test
   uv run poe test-coverage
   uv run poe test-integration
   uv run poe test-stack

``test`` is ``pytest -m "not integration"``. ``test-coverage`` adds
``--cov=aitos --cov-report=term-missing``. ``test-integration`` is
``pytest -m integration``. ``test-stack`` is ``scripts/run-tests.sh``.

Markers are strict. ``unit`` tests need no Tika or Ollama. ``integration``
tests call the Tika and Ollama URLs from the environment. On the host those
defaults are ``http://localhost:9998`` and ``http://localhost:11434``, so you
start the dev stack before ``uv run poe test-integration``.

In a container
--------------

Unit tests use an in-process app, a temporary SQLite database, a fake Ollama
gateway, and respx. ``--no-deps`` skips Tika and Ollama.
``AITOS_SKIP_TIKA_WAIT=1`` skips the entrypoint wait.

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh run --rm --no-deps \
     -e AITOS_SKIP_TIKA_WAIT=1 \
     backend uv run pytest -m "not integration"

Coverage uses the same shape:

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh run --rm --no-deps \
     -e AITOS_SKIP_TIKA_WAIT=1 \
     backend uv run pytest -m "not integration" \
     --cov=aitos --cov-report=term-missing

``tests/unit/test_import_boundaries.py`` runs with the unit tests. It imports
the service and gateway modules and checks that FastAPI, SQLAlchemy, Alembic,
and Starlette stay out of ``sys.modules``. CLI tests under ``tests/unit/cli/``
run here too. They write the resume and job text from ``tests/_fixtures/texts.py``
into a temporary directory. ``*.txt`` is gitignored, so those strings are not
stored as files.

Against a dev stack that is already up, integration tests use the URLs Compose
injected (``http://tika:9998`` and ``http://ollama:11434``):

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh exec backend \
     uv run pytest -m integration

Full stack
----------

``scripts/run-tests.sh`` is the agent form of ``uv run poe test-stack``. The
script exports ``COMPOSE_FILE`` and ``COMPOSE_PROJECT_NAME=aitos-test``,
replacing any values already in the environment. In a worktree the project
name is ``aitos-test-<name>``. ``docker-compose.test.yml`` clears published
ports, so the script waits with ``scripts/container.sh exec`` inside the
backend, the mock Ollama, and the frontend. Host ports 3000, 3001, and
11434 stay free for a dev stack. See :doc:`worktrees`.

.. code-block:: bash

   scripts/run-tests.sh

It layers ``docker-compose.test.yml`` on the dev set as project ``aitos-test``
(``aitos-test-<name>`` in a worktree). The test set publishes no host ports.
That file replaces Ollama with the mock in ``tests/mock_ollama`` and adds
``mock-openai`` from ``tests/mock_openai``. The backend's
``OPENAI_COMPAT_URL`` points at ``http://mock-openai:8000``. Before
``up``, the script writes a random dummy key to
``.secrets/ci_openai_compat_api_key`` with mode 600.
:repo:`docker-compose.test.yml` mounts the key at
``/run/secrets/openai_compat_api_key``. After the health checks, the
script confirms the key is absent from ``/health``, ``/api/providers``,
the backend logs, and the container environment. The key file is removed
on the way out. :repo:`docker-compose.config.yml` keeps a real key
commented, so a dev or production ``up`` does not require one.

The script waits for the backend, the mocks, and the frontend, then runs:

- ``uv run pytest --cov=aitos`` in the backend, with no marker filter.
  Integration tests call the mock. One analyzes with provider
  ``openai-compatible`` and model ``mock-compat`` when
  ``OPENAI_COMPAT_URL`` is set, and skips that case on the dev stack,
  where the variable is empty. Unit tests keep their in-process fakes.
- ``npm run test:coverage`` in the frontend
- Playwright in the ``e2e`` service (profile ``e2e``)

On the way out it runs ``down -v`` for ``aitos-test`` only
(``aitos-test-<name>`` in a worktree). The dev project's
volumes stay. Coverage XML is copied to ``artifacts/coverage``. The frontend
HTML report is copied to ``artifacts/frontend``. A failed browser run leaves
traces in ``artifacts/e2e``.

.. warning::

   ``down -v`` on project ``aitos`` deletes the dev database and the Ollama
   volume. The test script's ``down -v`` is limited to project ``aitos-test``.

To rerun Playwright against a stack you already started with the test files:

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml:docker-compose.test.yml \
     COMPOSE_PROJECT_NAME=aitos-test \
     COMPOSE_PROFILES=e2e \
     scripts/container.sh run --rm e2e

The ``e2e`` image is ``mcr.microsoft.com/playwright:v1.65.2-noble``, the same
version as ``@playwright/test``. If you started the test files without
``COMPOSE_PROJECT_NAME``, the project name is ``aitos`` and you match that
instead.

Frontend
--------

There is no poe task for the frontend tests. You run Vitest in the frontend
container. ``--no-deps`` avoids the backend chain. The image has to exist
already.

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh run --rm --no-deps frontend npm run test

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh run --rm --no-deps frontend npm run test:coverage

``test:coverage`` requires 80% lines and 70% branches on ``apps/web/src/lib``
and ``apps/web/src/routes``. It excludes ``apps/web/src/lib/components/ui``
and ``apps/web/src/lib/api/schema.d.ts``.

Python matrix
-------------

``requires-python`` is ``>=3.12``. Images use 3.12. The ``build`` job in
:repo:`.github/workflows/build-package.yml` builds one wheel. The ``test``
job installs that wheel and runs the unit tests on 3.12, 3.13, 3.14, and
3.15. For each ``v``:

.. code-block:: bash

   container run --rm -v "$PWD:/src" -w /src \
     -e UV_PROJECT_ENVIRONMENT=/tmp/venv \
     -e SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 \
     -e AITOS_SKIP_TIKA_WAIT=1 \
     ghcr.io/astral-sh/uv:python$v-bookworm-slim \
     uv run --frozen --extra server --python $v \
     pytest -m "not integration" -p no:cacheprovider

When that image tag is missing, you use ``python:$v-slim`` and install uv
inside the container. The four versions can run in parallel. This one-off
image is separate from ``scripts/container.sh``.

The ``wheel`` job in the same workflow builds the package. That check is
:doc:`release`.

.. seealso::

   :doc:`docker`
      Why the test project is ``aitos-test``.

   :doc:`api-contract`
      The spec and contract tests you run after a contract edit.
