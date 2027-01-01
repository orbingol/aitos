Database
========

You migrate the API database by starting the stack. ``uv run poe up`` is the
source form. Agents start the same dev stack with ``scripts/container.sh``.
Alembic has no poe task of its own. You run it in the backend container,
against the volume the API serves.

Where the file is
-----------------

The database is SQLite on the ``backend_data`` volume at ``/app/.data/aitos.db``.
Compose sets ``DATABASE_URL`` to ``sqlite+aiosqlite:////app/.data/aitos.db``.
The host default is ``aitos.db`` in the data directory (``~/.local/share/aitos``
unless ``AITOS_HOME`` or ``XDG_DATA_HOME`` is set), which is a different file.
You point Alembic at the volume.

The entrypoint creates the upload directory, waits for Tika (unless
``AITOS_SKIP_TIKA_WAIT=1``), syncs the environment, runs
``alembic upgrade head``, and then starts ``aitos serve``.

.. code-block:: bash

   uv run poe up

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh up backend

Tables are ``resumes``, ``job_descriptions``, and ``reports``, mapped in
``src/aitos/db/models.py``. ``reports`` stores the model name, the provider
id, the JSON report, and the human-readable report, and it references the
other two tables with ``ON DELETE CASCADE``. ``provider`` is not null and
defaults to ``ollama``, including rows created before that column existed.
The revisions are ``src/aitos/migrations/versions/0001_initial.py`` and
``0002_report_provider.py``. Those scripts ship inside the ``aitos``
package. ``aitos db create`` makes a database from an
installed wheel, and ``aitos db upgrade`` applies a later revision. The container entrypoint still runs
``alembic upgrade head`` before ``aitos serve``.

``pyproject.toml`` sets ``[tool.alembic]`` ``script_location`` to
``src/aitos/migrations`` and ``prepend_sys_path`` to ``src``.
``src/aitos/migrations/env.py`` reads ``Settings`` and rewrites the URL to a
synchronous driver. It sets ``render_as_batch=True`` so SQLite can rebuild a
table when a revision changes columns. Alembic INFO records go to stderr.

Upgrade
-------

On a dev stack that is already up:

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh exec backend \
     uv run alembic upgrade head

``exec`` needs a running backend. ``run`` goes through the entrypoint, which
already upgrades before your command starts.

New revision
------------

You change ``src/aitos/db/models.py``, then generate a revision. The dev
service bind-mounts ``src/``, so the new file is in the checkout.

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh exec backend \
     uv run alembic revision --autogenerate -m "describe the change"

.. important::

   Read the file under ``src/aitos/migrations/versions/`` before you trust it.
   Autogenerate misses some renames and constraint changes. You adjust those
   by hand in the revision, then upgrade again.

Ruff ignores ``D`` under ``src/aitos/migrations/``. The revision docstring is the Alembic
header (revision id, parent, and the message you passed).

Reset local data
----------------

Stopping the backend and removing its volume deletes stored resumes, job
descriptions, and reports. You start the backend again. The entrypoint creates
an empty database and upgrades it.

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh stop backend

With Docker Compose the volume name is ``aitos_backend_data`` (project
``aitos``, volume ``backend_data``):

.. code-block:: bash

   docker volume rm aitos_backend_data

With opossum, you remove the volume ``opossum volume ls`` prints for
``backend_data``.

.. warning::

   ``uv run poe down --volumes`` removes every named volume in the project,
   including ``ollama_data``. Removing only ``backend_data`` keeps the models
   you already pulled. See :doc:`docker`.

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh up backend

.. seealso::

   :doc:`docker`
      The ``backend_data`` volume, ``down --volumes``, and the entrypoint.

   :doc:`testing`
      Unit tests use a temporary database and do not touch this volume.
