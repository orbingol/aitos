Data and storage
================

You see where resumes, job descriptions, reports, uploads, and models are
stored, and how to wipe them.

With the stack up, list the API data directory:

.. code-block:: bash

   docker compose exec backend ls -l /app/.data

You should see ``aitos.db`` and ``uploads``. Those two paths are the web
app's storage.

With Docker
-----------

Compose keeps them on named volumes. ``docker compose down`` removes
containers and leaves the volumes in place. The next ``up`` sees the same
resumes, reports, and models.

``backend_data`` is mounted at ``/app/.data`` in the API container.

- ``/app/.data/aitos.db`` is the SQLite database. ``DATABASE_URL`` points
  here. On startup the container creates the file if it is missing and runs
  the migrations before the API listens.
- ``/app/.data/uploads`` holds the original CV files. Each name is a generated
  id plus the original suffix. ``UPLOADS_DIR`` points here.

SQLite has three tables.

``resumes``
   The filename you uploaded, the extracted text, and the time. The UI reads
   this text. It does not read the file again.

``job_descriptions``
   The title and the text you typed. There is no job-description file.

``reports``
   The model name, the JSON report, the human report, and links to one resume
   and one job description. **Reanalyze** updates this row. It does not
   insert a second one.

Deleting a resume in the UI deletes that row and its reports. Deleting a job
description deletes that row and its reports. Deleting a report deletes only
that row. None of those actions delete the file under ``uploads``. The file
remains until the directory is removed. A failed upload can leave a file
behind as well, because the file is written before extraction, and a failed
extraction does not insert a row.

``ollama_data`` is mounted at ``/root/.ollama`` in the Ollama container,
unless ``OLLAMA_MODELS_PATH`` names another host path or volume. Pulled tags
live there. ``ollama-init`` writes into that same store.

If ``AITOS_OLLAMA_URL`` points at Ollama on the host, models live in that
Ollama's own store. They are not in ``ollama_data``.

The ``cli`` service does not use ``backend_data``. It mounts
``AITOS_CLI_DATA`` at ``/data``. When that variable is unset, the mount is the
named volume ``cli_data``. ``analyze``
reads files there and prints the report. ``build`` writes
``cv_output_<YYYY-mm-dd_HH-MM-SS>.txt`` into that directory, or the name you
pass to ``--output``.

Reset
-----

.. warning::

   ``docker compose down -v`` deletes the named volumes in this compose file.
   That removes ``backend_data`` and ``ollama_data``: the database, every
   upload, and every model the bundled Ollama has pulled. It does not delete
   a host directory you set as ``OLLAMA_MODELS_PATH``, and it does not delete
   models in an Ollama you run yourself.

.. code-block:: bash

   docker compose down -v

Start again with ``docker compose up -d``, then pull a model. The database
is created empty on the next start.

``docker compose down`` without ``-v`` keeps the volumes.

From source with uv and poe
---------------------------

``uv run poe up --prod`` uses the same volumes. Inspect them with the same
``docker compose exec`` command. Reset with:

.. code-block:: bash

   uv run poe down --prod --volumes

That is ``docker compose down -v``. The warning above applies.
``uv run poe down --prod`` stops the stack and keeps the data.

The wheel
---------

The installed ``aitos`` command does not use ``backend_data``. ``analyze``
prints to the terminal and does not store a report. ``build`` writes a text
file in the working directory, or at ``--output``.

``aitos setup`` prints a config directory and a data directory. The config
directory holds ``aitos.env``. The data directory holds ``aitos.db`` and
``uploads/`` when you run ``aitos serve`` outside Compose. ``analyze`` and
``build`` do not write reports there. The lookup, and why uploads are not
under ``~/.cache``, is in :doc:`configuration`.

Models for the wheel are whatever Ollama ``OLLAMA_URL`` points at, often the
Ollama install on that machine. Removing ``~/.config/aitos`` removes
``aitos.env``. It does not remove those models.

Outside Compose, an API you start with ``aitos serve`` uses ``aitos.db`` and
``uploads/`` in the data directory. Changing the working directory does not
move those files. ``DATABASE_URL`` and ``UPLOADS_DIR`` in the environment, or
in ``.env`` in the directory you start from, override the defaults. A relative
path in that override follows the working directory, so use an absolute path.
``aitos serve`` does not create the database. When the file is missing, or the
schema is behind the migrations packaged with ``aitos``, it prints that on
stderr and exits 1. ``aitos db upgrade`` creates the file and applies the
migrations. ``aitos db check`` reports the same state and changes nothing.
Deleting the data directory drops those files. The Docker volumes are a
different store.

.. seealso::

   The settings that name these paths: :doc:`configuration`.
   How a row is written during an analysis: :doc:`how-it-works`.
