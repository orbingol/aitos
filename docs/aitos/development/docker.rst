Containers
==========

You start AiToS with ``uv run poe up`` when you work from source. Agents run
the same stacks through ``scripts/container.sh``. Production publishes only
port 8080. The dev stack publishes 3000, 3001, 3002, 9998, and 11434.
Those host ports are ``AITOS_HTTP_PORT``, ``AITOS_BACKEND_PORT``,
``AITOS_FRONTEND_PORT``, ``AITOS_DOCS_PORT``, ``AITOS_TIKA_PORT``, and
``AITOS_OLLAMA_PORT``. Unset, they stay at the numbers above. A worktree
sets them in ``.env.worktree``. See :doc:`worktrees`.

From source
-----------

Dev is the default. Production is ``--prod``.

.. code-block:: bash

   uv run poe up
   uv run poe logs --follow
   uv run poe down

.. code-block:: bash

   uv run poe up --prod --build
   uv run poe down --prod

``up`` is detached. ``--build`` rebuilds images before they start.
``--setup`` pulls models through ``ollama-init`` after start (optional
``--models``). Without ``--setup``, ``up`` prints the ``setup-ollama``
hint. ``logs`` takes a service name, and ``--follow`` streams.
``down --volumes`` removes named volumes.

.. code-block:: bash

   uv run poe up --setup
   uv run poe setup-ollama
   uv run poe cli analyze my_cv.docx job_desc.txt

``setup-ollama`` sets ``COMPOSE_PROFILES=init`` and leaves ``COMPOSE_FILE``
alone. ``cli`` does the same with profile ``tools``. Extra arguments are
passed to ``aitos``.

In a container
--------------

``scripts/container.sh`` changes to the repository root, then dispatches to
Docker Compose or opossum. The subcommand comes first. ``COMPOSE_FILE``
selects the files for both runtimes.

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh up --build
   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh logs --follow
   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh down

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml scripts/container.sh up --build
   COMPOSE_FILE=docker-compose.yml scripts/container.sh down

``up`` starts detached, the same as ``docker compose up -d``. Add
``--foreground`` to stay attached. The script also accepts ``run``, ``logs``,
``ps``, ``stop``, ``down``, ``exec``, ``cp``, ``config``, ``build``, and
``runtime``.

Profiles omit ``COMPOSE_FILE``. ``cli`` and ``ollama-init`` are in
``docker-compose.yml``. When ``COMPOSE_PROFILES`` contains ``tools``,
``scripts/container.sh`` appends :repo:`docker-compose.tools.yml`, which
holds the ``lint`` service. A linked worktree always appends
:repo:`docker-compose.worktree.yml` (git common dir on ``backend`` and
``cli``). With the tools profile it also appends
:repo:`docker-compose.worktree-lint.yml`. Dev, test, and production
commands leave the tools file off.

.. code-block:: bash

   COMPOSE_PROFILES=tools scripts/container.sh run --rm lint
   COMPOSE_PROFILES=tools scripts/container.sh run --rm cli analyze my_cv.docx job_desc.txt
   COMPOSE_PROFILES=init scripts/container.sh run --rm ollama-init

The dev CLI image mounts ``./src``. You export the dev ``COMPOSE_FILE`` and
still set the ``tools`` profile:

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     COMPOSE_PROFILES=tools \
     scripts/container.sh run --rm cli analyze my_cv.docx job_desc.txt

``AITOS_CLI_DATA`` is the host directory mounted at ``/data``. When it is
unset, Compose uses the named volume ``cli_data``.

Which file is which
-------------------

The Compose project name is ``aitos`` in both sets, so you stop one stack
before you start the other. A worktree sets ``COMPOSE_PROJECT_NAME`` to
``aitos-<name>`` and can stay up beside the main checkout.
``scripts/run-tests.sh`` uses a third set and the project name ``aitos-test``
(``aitos-test-<name>`` in a worktree). The test set publishes no host ports.
See :doc:`testing` and :doc:`worktrees`.

:repo:`docker-compose.yml` includes :repo:`docker-compose.config.yml`.
That file sets the OpenAI-compatible provider on the backend. The URL
defaults to empty. The API key stays a commented secret. The test file
points ``OPENAI_COMPAT_URL`` at ``mock-openai``.
``scripts/run-tests.sh`` writes a dummy key before ``up``.
:repo:`docker-compose.test.yml` mounts that key.
See :doc:`/guide/providers` and :doc:`testing`.

.. list-table::
   :header-rows: 1
   :widths: 22 28 50

   * - Set
     - ``COMPOSE_FILE``
     - What you open
   * - Production
     - ``docker-compose.yml``, or unset
     - http://localhost:8080 only
   * - Dev
     - ``docker-compose.yml:docker-compose.dev.yml``
     - Ports 3000, 3001, 3002, 9998, and 11434
   * - Test
     - The dev pair plus ``docker-compose.test.yml``
     - Project ``aitos-test``. Publishes no host ports. Only ``scripts/run-tests.sh``

Production services
~~~~~~~~~~~~~~~~~~~

``frontend`` publishes ``8080:8080``. nginx serves the UI at ``/``, proxies
the ``/api`` prefix to the backend, and proxies the ``/docs`` prefix to the
docs container. A request to /docs returns 301 to /docs/. The docs service only exposes
3002. Backend, Tika, and Ollama publish nothing.

http://localhost:8080/api/docs is Swagger UI. http://localhost:8080/docs/ is
this guide. The frontend waits until the docs container has started, because
nginx resolves that upstream at startup.

Dev services
~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 18 16 66

   * - Service
     - Host port
     - Role
   * - ``backend``
     - 3000
     - API. Swagger at http://localhost:3000/api/docs
   * - ``frontend``
     - 3001
     - Vite. It proxies ``/api`` to the backend.
   * - ``docs``
     - 3002
     - Sphinx with live reload. See :doc:`docs`.
   * - ``tika``
     - 9998
     - Apache Tika
   * - ``ollama``
     - 11434
     - Model runtime

Starting the dev frontend also starts ``docs``. The base ``depends_on`` stays
in place, and Vite proxies ``/api`` only, so the guide stays on port 3002.

The dev backend image is ``aitos-backend:dev``. It bind-mounts ``src/``
(which holds the migrations and the OpenAPI document), ``alembic.ini``,
``contracts/openapi.yaml``, and ``tests/``. Its command is
``uv run aitos serve --host 0.0.0.0 --port 3000 --reload``. The runtime image
runs ``uv run --no-default-groups aitos serve --host 0.0.0.0 --port 3000``
with no ``--reload``. Production leaves port 3000 unpublished.

The entrypoint waits for Tika, syncs dependencies, runs ``alembic upgrade
head``, and then starts the server. ``AITOS_SKIP_TIKA_WAIT=1`` skips the wait.
See :doc:`database`.

Profiles
--------

``lint`` (in :repo:`docker-compose.tools.yml`) and ``cli`` are profile
``tools``. ``ollama-init`` is profile ``init``. A plain ``up`` does not
start them.

``ollama-init`` pulls each name in ``OLLAMA_INIT_MODELS``. When that variable
is empty, the service pulls ``gemma4:31b``. Models land in the ``ollama``
volume (``OLLAMA_MODELS_PATH``, default ``ollama_data``).

.. warning::

   ``gemma4:31b`` is about 20 GB. ``uv run poe down --volumes`` deletes named
   volumes, including ``backend_data`` (resumes, job descriptions, and reports)
   and ``ollama_data`` (pulled models).

Host Ollama
-----------

``AITOS_HOST_OLLAMA=1`` makes ``scripts/container.sh`` append
:repo:`docker-compose.host-ollama.yml`. Compose ``ollama`` stays off; Tika
and the rest of the stack stay on. The API and ``cli`` default to
``http://host.docker.internal:11434``. Poe exposes the same switch as
``uv run poe up --host-ollama`` and ``uv run poe cli --host-ollama``.

On Apple Container / opossum, ``extra_hosts: host-gateway`` is ignored. When
``AITOS_OLLAMA_URL`` is unset, ``scripts/container.sh`` sets it from the
Compose network ``ipv4Gateway`` so containers can reach Ollama on the Mac.
Pull models on the host; do not run ``setup-ollama`` in this mode.

Opossum
-------

When ``AITOS_COMPOSE_RUNTIME`` is unset, the script uses Docker Compose if
``docker compose version`` succeeds, and `opossum <https://suruseas.github.io/opossum/>`_
otherwise.

.. code-block:: bash

   scripts/container.sh runtime
   AITOS_COMPOSE_RUNTIME=docker scripts/container.sh runtime
   AITOS_COMPOSE_RUNTIME=opossum scripts/container.sh runtime

``AITOS_COMPOSE_RUNTIME`` must be ``docker`` or ``opossum``. The script exports
``SETUPTOOLS_SCM_PRETEND_VERSION`` from the latest git tag when you have not
set it, because the image build cannot see ``.git``. With no tag, the value
is ``1.0.0``. A tag ``v1.2.3`` becomes ``1.2.3``.

You can put the dev ``COMPOSE_FILE`` assignment in a ``.env`` file in the
repository root. A variable you export in the shell wins over that file, and
the poe tasks that set ``COMPOSE_FILE`` win over both.

.. seealso::

   :doc:`uv-and-poe`
      The ``up``, ``down``, ``logs``, ``cli``, and ``setup-ollama`` tasks.
