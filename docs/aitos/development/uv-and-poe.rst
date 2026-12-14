uv and poe
==========

You install uv, sync this checkout, and run the tasks in ``.poe_tasks.toml``.
``uv run poe`` is for people working from source. Agents run the container
commands on :doc:`docker`, :doc:`testing`, :doc:`linting`, and the other pages
in this section.

Install uv and sync
-------------------

You install uv with the Astral installer, then sync from the repository root.

.. code-block:: bash

   curl -LsSf https://astral.sh/uv/install.sh | sh

.. code-block:: bash

   uv sync --all-extras

``uv sync`` installs the default groups from ``pyproject.toml``. ``dev``
includes pytest, ruff, poethepoet, and datamodel-code-generator. ``docs``
includes Sphinx and Furo. ``--all-extras`` also installs the ``server`` extra:
FastAPI, SQLAlchemy, Alembic, aiosqlite, uvicorn, and python-multipart. Typer
stays in the base dependencies, so the CLI imports with the base install.

The API image syncs with ``--no-default-groups --extra server``, and the dev
image adds ``--group dev``. Sphinx stays out of those images. The docs image
syncs ``--no-default-groups --group docs --extra server``.

.. code-block:: bash

   uv run poe --help
   uv run poe <task>

``uv run poe --help`` lists every task below. A task that accepts flags shows
them in that help.

.. tip::

   ``build``, ``logs``, ``cli``, and ``lint`` are aliases. You can run the
   alias or the longer task name (``container-*`` or ``pre-commit``).

Tasks
-----

The task file is :repo:`.poe_tasks.toml`. ``pyproject.toml`` loads it with
``[tool.poe] include``. The second column is the command the task runs, not a
second thing you type.

Compose
~~~~~~~

``up`` and ``down`` default to the dev stack. ``--prod`` switches to
``docker-compose.yml``. Passing ``--dev`` and ``--prod`` together exits with
an error. ``--setup`` on ``up`` runs ``ollama-init`` after the stack starts
(optional ``--models``). Without ``--setup``, ``up`` prints the
``setup-ollama`` hint. ``container-cli`` leaves ``COMPOSE_FILE`` unchanged.
When that variable is unset, the ``cli`` service uses the runtime image.

.. list-table::
   :header-rows: 1
   :widths: 32 68

   * - Task
     - What it runs
   * - ``up``
     - ``scripts/container.sh up``. ``--build`` rebuilds images.
       ``--prod`` selects the production file. ``--setup`` pulls models.
       ``--host-ollama`` sets ``AITOS_HOST_OLLAMA=1``.
   * - ``down``
     - ``scripts/container.sh down``. ``--volumes`` removes named volumes.
       ``--prod`` selects the production file. ``--host-ollama`` matches
       a stack started that way.
   * - ``build``
     - Alias of ``container-build``.
   * - ``logs``
     - Alias of ``container-logs``.
   * - ``cli``
     - Alias of ``container-cli``.
   * - ``container-up-dev``
     - ``scripts/container.sh up`` with the dev ``COMPOSE_FILE``.
       Optional ``--build``.
   * - ``container-down-dev``
     - ``scripts/container.sh down`` with the dev ``COMPOSE_FILE``.
       Optional ``--volumes``.
   * - ``container-up-prod``
     - ``scripts/container.sh up`` with ``COMPOSE_FILE=docker-compose.yml``.
       Optional ``--build``.
   * - ``container-down-prod``
     - ``scripts/container.sh down`` for the production file.
       Optional ``--volumes``.
   * - ``container-build``
     - ``scripts/container.sh build`` with the dev ``COMPOSE_FILE``.
   * - ``container-logs``
     - Dev-stack logs. Pass a service name. ``--follow`` streams new lines.
   * - ``container-cli``
     - ``scripts/container.sh run --rm cli``. Extra arguments go to ``aitos``.
       ``--host-ollama`` uses host Ollama with Compose Tika.
   * - ``setup-ollama``
     - ``scripts/container.sh run --rm ollama-init`` with profile ``init``.
       ``--models`` sets ``OLLAMA_INIT_MODELS``. Refused when
       ``AITOS_HOST_OLLAMA`` is set.
   * - ``ollama-signin``
     - ``scripts/container.sh exec ollama ollama signin``. The stack has to
       be running. This signs the ``ollama`` container in to Ollama Cloud.

Tests, lint, and the contract
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``test``, ``test-cov``, ``test-integration``, ``test-coverage``,
``test-contract``, ``test-cli``, ``test-system``, ``test-live``,
``test-stack``, and ``generate-models`` run in the environment ``uv sync``
created. They do not start a container (except ``test-stack``, which drives
Compose). Agents use the container forms on :doc:`testing`, :doc:`linting`,
and :doc:`api-contract`.

.. list-table::
   :header-rows: 1
   :widths: 32 68

   * - Task
     - What it runs
   * - ``test``
     - ``pytest -m "not integration"``.
   * - ``test-cov``
     - Gated unit suite with coverage and
       :repo:`scripts/check_coverage_floors.py` (excludes integration,
       contract, CLI subprocess, system, and live).
   * - ``test-integration``
     - ``pytest -m integration``.
   * - ``test-coverage``
     - Unit tests with ``--cov=aitos --cov-report=term-missing`` (no package
       floors; prefer ``test-cov``).
   * - ``test-contract``
     - Schemathesis contract tests (``SCHEMATHESIS_PROFILE``, default
       ``pr``).
   * - ``test-cli``
     - CLI unit tests and CLI subprocess tests when present.
   * - ``test-system``
     - ``pytest -m system`` (exits 0 when none are collected).
   * - ``test-live``
     - ``pytest --live -m live`` against a real Ollama.
   * - ``test-stack``
     - ``scripts/run-tests.sh`` (honors ``AITOS_SUITES``).
   * - ``pre-commit``
     - ``COMPOSE_PROFILES=tools scripts/container.sh run --rm lint``.
       The ruff hooks format ``src/``, ``tests/``, and ``migrations/``.
   * - ``lint``
     - Alias of ``pre-commit``.
   * - ``generate-models``
     - ``datamodel-codegen``, using ``[tool.datamodel-codegen]``.

Docs
~~~~

.. list-table::
   :header-rows: 1
   :widths: 32 68

   * - Task
     - What it runs
   * - ``docs``
     - ``make clean html`` with ``cwd = "docs"``.
   * - ``docs-serve``
     - ``make clean html serve`` in ``docs/``. ``--port`` defaults to 3002.

Examples:

.. code-block:: bash

   uv run poe up --build
   uv run poe up --setup --models "gemma4:e4b"
   uv run poe logs backend --follow
   uv run poe down
   uv run poe up --prod
   uv run poe setup-ollama --models "gemma4:31b"
   uv run poe ollama-signin
   uv run poe cli analyze my_cv.docx job_desc.txt
   uv run poe test
   uv run poe pre-commit
   uv run poe docs-serve --port 9000

``uv run poe up`` and ``uv run poe docs-serve`` both want port 3002 when the
dev docs service is already up. Use one of them, or pass ``--port``.
:doc:`docker` and :doc:`docs` describe that overlap.

.. seealso::

   :doc:`docker`
      Compose files, published ports, and opossum.

   :doc:`testing`
      What ``test`` and ``test-stack`` cover.
