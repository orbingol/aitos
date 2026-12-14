.. _cli-db:

``aitos db``
============

You create and migrate the API database. The revisions are packaged with
``aitos``, so this works from an installed wheel as well as from a checkout.
``create`` makes a new database. ``upgrade`` applies a later schema change
to a database that already exists.

.. code-block:: bash

   aitos db create
   aitos db upgrade
   aitos db check

``check`` prints the status and changes nothing. ``create`` asks, then makes
the SQLite file, including its parent directory, and applies the packaged
schema. ``--yes`` accepts the question. An existing database is refused.
``--force`` asks before deleting that file and creating it again.
``upgrade`` refuses a missing database and tells you to run ``create``.
Both commands read ``DATABASE_URL`` from the environment and from ``.env`` in
the directory you start from. When neither sets it, the file is ``aitos.db``
in the data directory: ``$AITOS_HOME/data``, then ``$XDG_DATA_HOME/aitos``,
then ``~/.local/share/aitos``. That is the same file :doc:`serve` opens, from
any working directory.

With Docker
-----------

The container entrypoint runs ``alembic upgrade head`` before ``aitos serve``,
so a Compose stack does not need these commands. From a checkout you can
still run Alembic in the backend container. That path is
:doc:`/development/database`.

From source with uv and poe
---------------------------

``uv sync --extra server`` installs Alembic and SQLAlchemy. Then:

.. code-block:: bash

   uv run aitos db create
   uv run aitos serve

Purpose
-------

``check`` compares the database with the packaged revisions. ``create``
applies those revisions to a new database. ``upgrade`` applies them when
the existing schema is behind.

.. list-table::
   :widths: 22 78

   * - **Reads**
     - The ``server`` extra, ``DATABASE_URL``, and the revisions in
       ``aitos/migrations``.
   * - **Writes**
     - ``create`` makes the SQLite file and applies the schema. ``upgrade``
       changes an existing schema. ``check`` writes nothing.
   * - **Exit codes**
     - ``0`` the schema is current. ``1`` a handled error on stderr,
       including a missing database. ``2`` a usage error.

A base install does not include the ``server`` extra. The commands then
print this line on stderr and exit 1:

.. code-block:: text

   The database dependencies are not installed. Install them with: pip install 'aitos[server]'

When the file is missing, ``check`` exits 1 and does not create it:

.. code-block:: text

   Database does not exist at /home/me/.local/share/aitos/aitos.db. Run `aitos db create` to create it.

A file with no schema names ``create`` as well. A schema behind the packaged
revisions names ``upgrade``. After ``create`` or ``upgrade``, the command
prints the applied revision. With the current package that line is:

.. code-block:: text

   Database schema is current (0001_initial).

:doc:`serve` runs the same check before it binds the port. It exits 1 with
one of these messages instead of starting.

.. seealso::

   :doc:`serve` for the process that uses this database.
   :doc:`/guide/data-and-storage` for the default path and the Docker volume.
   :doc:`/development/database` for adding a revision in the checkout.
