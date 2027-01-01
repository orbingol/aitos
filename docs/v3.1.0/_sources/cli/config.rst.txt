.. _cli-config:

``aitos config``
================

You print the settings ``aitos analyze``, ``aitos generate``, and ``aitos setup``
will use. The command does not contact Ollama or Tika, and it does not write
``aitos.env``.

.. code-block:: bash

   aitos config
   aitos config show

``aitos config`` with no subcommand does the same thing as ``show``.

With Docker
-----------

The Docker setup on :doc:`index` applies. The ``cli`` container has its own
``OLLAMA_URL`` and ``TIKA_URL``. This command prints those values. It does
not check that the services answer. That check is :doc:`setup`.

.. code-block:: bash

   docker compose --profile tools run --rm cli config show

From source with uv and poe
---------------------------

.. code-block:: bash

   uv run poe cli config show

Purpose
-------

You see the resolved directories and URLs. Later sources win: ``aitos.env``
in the config directory, then ``.env`` in the working directory, then the
process environment.

.. list-table::
   :widths: 22 78

   * - **Reads**
     - ``aitos.env`` when it exists, ``.env`` in the working directory, and
       the process environment.
   * - **Writes**
     - Nothing.
   * - **Exit codes**
     - ``0`` success. ``2`` a usage error.

The lines are the config directory, the user env file and whether it is
present, the data directory, the database URL, the uploads directory, the
Tika URL, whether Tika is enabled, the Ollama URL, the prompts directory,
and the OpenAPI file. ``serve`` and ``db`` do not read ``aitos.env``. The
last line says so.

.. seealso::

   :doc:`setup` for the Ollama and Tika check, and for writing ``aitos.env``.
   :doc:`/guide/configuration` for the directory lookup.
