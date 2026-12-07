.. _cli-serve:

``aitos serve``
===============

You start the HTTP API on your machine. The production stack already runs
this command inside the backend container and publishes the site on port
8080, so you use ``aitos serve`` when you want that process yourself.

.. code-block:: bash

   aitos serve

Swagger UI is then at http://127.0.0.1:3000/api/docs. The routes are
:doc:`/guide/rest-api`.

With Docker
-----------

The Docker setup on :doc:`index` applies. ``docker compose up -d`` starts
the API for you. nginx on port 8080 proxies ``/api/`` to the backend.
The stack picks the bind address and the port.

The runtime image runs:

.. code-block:: bash

   aitos serve --host 0.0.0.0 --port 3000

The dev image adds ``--reload``. The production Compose file keeps port
3000 on the Compose network. The ``cli`` service publishes no ports, so
``docker compose --profile tools run --rm cli serve`` is reachable from
other containers on that network.

From source with uv and poe
---------------------------

``uv sync --all-extras`` installs the ``server`` extra, and you run the
command with uv. ``uv run poe up`` starts the stack, which is the Docker
path above, on the dev ports.

.. code-block:: bash

   uv sync --all-extras
   uv run aitos serve

``uv run poe up`` starts the dev stack, including this server with
``--reload`` on port 3000. ``uv run poe up --prod`` starts the production
stack on port 8080. Both are on :doc:`/development/docker`.

Purpose
-------

You bind uvicorn to the FastAPI app. ``--host`` defaults to ``0.0.0.0``,
so every interface can connect. ``--port`` defaults to 3000. ``--reload``
restarts the process when the source changes. Reload watches the import
string ``aitos.main:app``. An app object cannot be reloaded.

.. list-table::
   :widths: 22 78

   * - **Reads**
     - The ``server`` extra (uvicorn and the API). With ``--reload``, the
       source tree. Settings and the database are read once the process
       is up. See :doc:`/guide/configuration`.
   * - **Writes**
     - Nothing from the command itself. Requests then store resumes, job
       descriptions, and reports. See :doc:`/guide/data-and-storage`.
   * - **Exit codes**
     - ``0`` success, including a clean stop. ``1`` a handled error on
       stderr. ``2`` a usage error.

The handled error you get from this command is the missing extra. A base
install does not include it. The API image does.

.. code-block:: text

   The API dependencies are not installed. Install them with: pip install 'aitos[server]'

That line is printed on stderr, and the process exits 1. The same hint is
printed when FastAPI, SQLAlchemy, Alembic, aiosqlite, or python-multipart
is missing, not only uvicorn. From a checkout, ``uv sync --extra server``
installs that extra into the project environment.

Database
--------

``aitos serve`` checks the database before it binds the port. It does not
create the file. A missing SQLite file, a file with no schema, or a schema
behind the migrations packaged with ``aitos`` is printed on stderr and the
process exits 1. A missing database names ``aitos db create``. A schema
that is behind names ``aitos db upgrade``. Create the database, then start
the API:

.. code-block:: bash

   aitos db create
   aitos serve

:doc:`db` covers ``check``, ``create``, and ``upgrade``. The container entrypoint still
runs ``alembic upgrade head`` before this command, so a Compose stack is
already migrated and does not print that error.

Bind address and reload
-----------------------

You stop the server with Ctrl-C. A clean stop exits 0.

Pass ``--host 127.0.0.1`` when you want the port limited to your machine.
The container keeps ``0.0.0.0`` because nginx and the other services reach
it by the Compose network.

.. code-block:: bash

   aitos serve --host 127.0.0.1 --port 3000
   aitos serve --reload

``--reload`` is for a checkout, where the source is on disk and you are
editing it. The runtime image does not pass it. A bad ``--port`` or an
unknown flag is a usage error and exits 2.

On port 3000, ``GET /`` redirects to ``/api/docs``. The production site on
port 8080 serves the web app at ``/`` and Swagger at ``/api/docs``. Both
are described on :doc:`/guide/rest-api`.

.. note::

   The dev frontend on port 3001 proxies ``/api``, so Swagger is also at
   http://localhost:3001/api/docs while ``uv run poe up`` is running.
   ``GET /health`` is only on the API port.

.. seealso::

   :doc:`/guide/rest-api` for the routes this process serves.
   :doc:`/development/uv-and-poe` for ``uv run poe up``.
   :doc:`aitos` for the generated flag list.
