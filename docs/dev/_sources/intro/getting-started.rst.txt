Getting started
===============

You start AiToS and pull one model, then open the web app.
The app is local-first, with optional cloud providers. It scores a resume
against a job description with the model you pick.

With Docker
-----------

Use Docker Desktop (macOS, or Windows with WSL 2) or Docker CE with the
Compose plugin (Linux). Docker is installed and running. You have cloned this
repository, and the terminal is in its folder. Port 8080 is free. You have
enough disk space and memory for one model.

From that folder, start the stack and pull the default model:

.. code-block:: bash

   docker compose up -d
   docker compose --profile init run --rm ollama-init

Open <http://localhost:8080>.

``docker compose up -d`` builds the AiToS images the first time, pulls the
Tika, Ollama, and nginx images, and starts the stack in the background. Later
starts reuse the images you already have. nginx is the only published port.
The API, Apache Tika, and Ollama stay on the Compose network.

.. important::

   Pull a model before the first analysis. ``up`` starts Ollama with an empty
   model store. The ``ollama-init`` command fills it. A plain ``up`` does not,
   because that service is behind the ``init`` profile.

``ollama-init`` waits until Ollama is healthy, then pulls ``gemma4:31b`` when
``OLLAMA_INIT_MODELS`` is unset.

.. warning::

   ``gemma4:31b`` is about 20 GB. The pull needs that much free disk, and the
   machine needs enough memory to run a model of that size. A smaller tag from
   the recommended list, such as ``gemma4:e4b``, is enough to try the app.

.. code-block:: bash

   OLLAMA_INIT_MODELS="gemma4:e4b" docker compose --profile init run --rm ollama-init

Wait until <http://localhost:8080> loads. The first start can take a minute
while Tika becomes healthy and the API migrates its database.

You then have:

- the web app at <http://localhost:8080>
- Swagger UI at <http://localhost:8080/api/docs>
- this guide at <http://localhost:8080/docs/>

``/docs`` redirects to ``/docs/``.

.. tip::

   When the page does not load, run ``docker compose ps``. The images may
   still be building, or the backend may still be waiting on Tika or on the
   database migration.

.. warning::

   If another program is listening on port 8080, ``docker compose up -d``
   cannot publish the site. Free that port and run the command again.

Stop the stack with:

.. code-block:: bash

   docker compose down

Containers stop. Named volumes stay, so resumes, reports, uploads, and pulled
models are still there the next time you start.

.. warning::

   ``docker compose down -v`` deletes those volumes. You lose the SQLite
   database, uploaded files, and every model the bundled Ollama has pulled.
   Use it only when you mean to wipe that data. Models you pulled into an
   Ollama you run yourself, outside this stack, stay where they are.

.. tip::

   ``docker compose up -d --build`` rebuilds the images before starting. Use
   it after you change a Dockerfile or a lockfile.

From source with uv and poe
---------------------------

This path runs the same production stack. Install `uv <https://docs.astral.sh/uv/>`_,
then sync the project. You need Python 3.12 or newer. ``uv sync --all-extras``
installs the project, the server extra, and the dev and docs groups, including
poe.

.. code-block:: bash

   uv sync --all-extras
   uv run poe up --prod
   uv run poe setup-ollama

``uv run poe up --prod`` starts the production stack in the background, the
same result as ``docker compose up -d``. Add ``--build`` when you want the
images rebuilt:

.. code-block:: bash

   uv run poe up --prod --build

``uv run poe setup-ollama`` is the model pull, the same result as
``docker compose --profile init run --rm ollama-init``. ``--models`` sets
``OLLAMA_INIT_MODELS`` for that run:

.. code-block:: bash

   uv run poe setup-ollama --models "gemma4:e4b"

Open <http://localhost:8080>. The model-size warning above still applies.

Stop with ``uv run poe down --prod``, which is ``docker compose down``.
``uv run poe down --prod --volumes`` is ``docker compose down -v`` and deletes
the volumes.

.. seealso::

   Score a resume in the browser: :doc:`first-analysis`.
   Score one from the terminal: :doc:`cli-quickstart`.
   Optional cloud models and another server: :doc:`../guide/providers`.
   Where the database and models are stored: :doc:`../guide/data-and-storage`.
