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
   uv run poe test-cov
   uv run poe test-coverage
   uv run poe test-integration
   uv run poe test-contract
   uv run poe test-cli
   uv run poe test-system
   uv run poe test-live
   uv run poe test-stack

``test`` is ``pytest -m "not integration"``. Prefer ``test-cov`` for the gated
unit suite: it excludes ``integration``, ``contract``, ``cli_subprocess``,
``system``, and ``live``, writes coverage, and runs
:repo:`scripts/check_coverage_floors.py`. ``test-coverage`` is the older
``not integration`` coverage run without package floors. ``test-integration``
is ``pytest -m integration``. ``test-contract`` runs Schemathesis
(``SCHEMATHESIS_PROFILE`` defaults to ``pr``). ``test-cli`` runs CLI unit
tests and any CLI subprocess tests. ``test-system`` runs the ``system``
marker and exits 0 when none are collected. ``test-live`` needs
``pytest --live -m live`` against a real Ollama. ``test-stack`` is
``scripts/run-tests.sh``.

Markers
~~~~~~~

Markers are strict (``--strict-markers``):

* ``unit`` — no Tika or Ollama required
* ``integration`` — calls the Tika and Ollama URLs from the environment
* ``contract`` — OpenAPI schema and Schemathesis checks
* ``cli_subprocess`` — runs the ``aitos`` executable
* ``system`` — crosses the CLI, the API, and the database
  (``tests/system/``; collect with ``poe test-system``)
* ``live`` — calls a real Ollama; collected only with ``--live``

On the host the integration defaults are ``http://localhost:9998`` and
``http://localhost:11434``, so start the dev stack before
``uv run poe test-integration``.

In a container
--------------

Unit tests use an in-process app, a temporary SQLite database, a fake Ollama
gateway, and respx. ``--no-deps`` skips Tika and Ollama.
``AITOS_SKIP_TIKA_WAIT=1`` skips the entrypoint wait.

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh run --rm --no-deps \
     -e AITOS_SKIP_TIKA_WAIT=1 \
     backend uv run pytest -n auto \
     -m "not integration and not contract and not cli_subprocess and not system and not live"

Coverage uses the same marker as ``poe test-cov`` and the ``backend-unit`` CI
job:

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh run --rm --no-deps \
     -e AITOS_SKIP_TIKA_WAIT=1 \
     backend uv run pytest -n auto \
     -m "not integration and not contract and not cli_subprocess and not system and not live" \
     --cov=aitos --cov-report=term-missing \
     --cov-report=json:/tmp/aitos-unit-coverage.json

Then enforce the package floors (on the host or in the same container):

.. code-block:: bash

   python scripts/check_coverage_floors.py /tmp/aitos-unit-coverage.json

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

Coverage gates
--------------

Backend (gated unit suite, branch coverage on):

* Overall ``fail_under = 87`` in ``[tool.coverage.report]`` (Phase 0 baseline
  was 87.83%; Phase 2 keeps 87 rather than lowering to 85, and adds package
  floors). Enforced by coverage.py during ``pytest --cov`` and again in the
  CI ``coverage-report`` job.
* Package floors in ``[tool.aitos.coverage.package_floors]``, enforced by
  :repo:`scripts/check_coverage_floors.py`:

  - ``aitos.services``, ``aitos.gateways``, ``aitos.cli`` → 90%
  - ``aitos.api`` → 85%

* ``src/aitos/api/schemas/generated.py`` stays omitted from the coverage run.

Frontend (Vitest via ``npm run test:coverage``):

* 85% lines and 80% branches on ``apps/web/src/lib`` and
  ``apps/web/src/routes``
* Excludes ``apps/web/src/lib/components/ui`` and
  ``apps/web/src/lib/api/schema.d.ts``

Full stack
----------

``scripts/run-tests.sh`` is the agent form of ``uv run poe test-stack``. The
script exports ``COMPOSE_FILE`` and ``COMPOSE_PROJECT_NAME=aitos-test``,
replacing any values already in the environment. In a worktree the project
name is ``aitos-test-<name>``. ``docker-compose.test.yml`` clears published
ports, so the script waits with ``scripts/container.sh exec`` inside the
backend, the mock Ollama, and the frontend. Host ports 3000, 3001, and
11434 stay free for a dev stack. See :doc:`worktrees`.

``AITOS_SUITES`` selects which suites run. It is a comma-separated list with
no spaces. The default is
``backend,cli,frontend,integration,e2e,system``. CI often
passes a single suite (``cli``, ``integration``, ``e2e``, or ``system``).
``PLAYWRIGHT_SHARD``, when set, must look like ``1/3``.
Set ``AITOS_SKIP_PRODUCTION_SMOKE=1`` to run system parity without the
isolated production smoke project.

.. code-block:: bash

   scripts/run-tests.sh
   AITOS_SUITES=backend,frontend scripts/run-tests.sh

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

Enabled suites then run:

* ``backend`` — gated unit marker with ``--cov=aitos``
* ``cli`` — CLI subprocess tests inside the backend container (when present)
* ``frontend`` — ``npm run test:coverage``
* ``integration`` — ``pytest -m integration`` against the mocks
* ``e2e`` — Playwright in the ``e2e`` service (profile ``e2e``)
* ``system`` — CLI/API/DB parity against the test stack, then production
  smoke on project ``aitos-smoke`` (``aitos-smoke-<name>`` in a worktree)
  with ``docker-compose.yml:docker-compose.test.yml`` (mocks, no host ports)

Run system tests alone with ``AITOS_SUITES=system scripts/run-tests.sh`` or
``uv run poe test-system`` when the stack is already up.

On the way out the script runs ``down -v`` for ``aitos-test`` only
(``aitos-test-<name>`` in a worktree). The dev project's
volumes stay. Coverage data is copied to ``artifacts/coverage``. The frontend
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

``test:coverage`` requires 85% lines and 80% branches on ``apps/web/src/lib``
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

   :doc:`uv-and-poe`
      Poe task names for the test suites.
