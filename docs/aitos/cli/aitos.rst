.. _cli-aitos:

``aitos``
=========

You read the live help for every command here. The block below is rendered
from :repo:`src/aitos/cli/app.py` when the docs are built, so a docstring or
``help=`` string you change shows up on the next build.

.. code-block:: bash

   aitos --help
   aitos analyze --help

With Docker, and from a checkout, you ask the ``cli`` service for the same
text. The Docker assumptions are on :doc:`index`.

.. code-block:: bash

   docker compose --profile tools run --rm cli --help
   docker compose --profile tools run --rm cli analyze --help

.. code-block:: bash

   uv run poe cli --help
   uv run poe cli analyze --help

``uv run poe cli`` is the source form of ``docker compose --profile tools run
--rm cli``. Both append your arguments to ``aitos``.

Generated help
--------------

``sphinxcontrib-typer`` loads ``aitos.cli.app:app`` and prints the Typer help
at a width of 88 columns, including each subcommand. Furo's light and dark
modes are rendered for you. The extension does that for the Furo theme on
its own.

.. typer:: aitos.cli.app:app
   :prog: aitos
   :width: 88
   :show-nested:

The root callback is one line: analyze resumes and generate tailored CVs with
local models. ``--version`` is eager. It prints the package version and
exits 0 before a subcommand runs. Shell completion is off.

Reads, writes, and exit codes
-----------------------------

The help names each flag. The command pages describe what the process reads,
what it writes, and how it exits.

- :doc:`analyze` reads two files and prints a report. It does not write a
  file. Exit 1 sends the error to stderr.
- :doc:`generate` reads a directory of ``cvN`` and ``jobN`` pairs, plus a
  target job, and writes one CV text file.
- :doc:`setup` talks to Ollama and Tika and can write ``aitos.env``.
  ``--check`` exits 1 when Ollama does not answer.
- :doc:`serve` binds an HTTP server. Without the ``server`` extra the
  message tells you to run ``pip install 'aitos[server]'`` and the exit
  code is 1.

Usage errors stay on stderr and exit 2: an unknown option, a missing
argument, or an ``--extractor`` value other than ``auto``, ``tika``, or
``local``.

How a run finds its settings
----------------------------

:doc:`analyze`, :doc:`generate`, and :doc:`setup` load settings in this order.
Later sources win.

1. ``aitos.env`` in the config directory.
2. ``.env`` in the working directory.
3. The process environment.

The config directory is ``$AITOS_HOME/config``, then
``$XDG_CONFIG_HOME/aitos``, then ``~/.config/aitos``. The data directory is
``$AITOS_HOME/data``, then ``$XDG_DATA_HOME/aitos``, then
``~/.local/share/aitos``. :doc:`setup` prints the two directories it
resolved. The full field list is :doc:`/guide/configuration`.

Inside the ``cli`` container, ``OLLAMA_URL`` and ``TIKA_URL`` are already
set to the Compose network (``http://ollama:11434`` and
``http://tika:9998``). Those values beat ``aitos.env``. On a host install,
the defaults are ``http://localhost:11434`` and ``http://localhost:9998``
until you override them.

.. seealso::

   :doc:`index` for how to run the command.
   :doc:`/guide/rest-api` for the HTTP API that :doc:`serve` starts.
   :doc:`/development/docs` for how this page is built.
