:orphan:

.. _cli-reference:

CLI reference
=============

You run ``aitos`` to score a resume, write a tailored CV, check Ollama and
Tika, and start the HTTP API. This page is how you invoke the command. The
flag lists on :doc:`aitos` are generated from the Typer app in
:repo:`src/aitos/cli/app.py`.

The commands are :doc:`analyze`, :doc:`generate`, :doc:`setup`, :doc:`config`,
:doc:`db`, and :doc:`serve`. ``aitos --version`` prints the installed version
and exits 0.
``aitos --help`` lists the commands. Shell completion is turned off.

A successful command exits 0. A handled error exits 1. A usage error (a
missing argument or an unknown option) exits 2, and Typer prints the usage
text on stderr. :doc:`analyze`, :doc:`generate`, :doc:`db`, and the missing-extra
case of :doc:`serve` print the handled error on stderr. :doc:`setup` prints
its status on stdout. A current :doc:`db` ``check`` prints its status on
stdout.

With Docker
-----------

Docker Desktop (macOS or Windows with WSL 2), or Docker CE with the Compose
plugin (Linux), is installed and running. This repository is your current
directory. Port 8080 is free, and you have enough disk space and RAM for one
model. The commands on these pages are plain ``docker compose``, with no
``COMPOSE_FILE``, because production is the default.

The ``cli`` service belongs to the ``tools`` profile, so ``docker compose up``
does not start it. You run it by name. Its working directory is ``/data``,
and that path is the host directory ``AITOS_CLI_DATA``. When the variable is
unset, Compose uses the named volume ``cli_data``.

.. code-block:: bash

   docker compose --profile tools run --rm cli analyze my_cv.docx job_desc.txt
   docker compose --profile tools run --rm cli --help

``my_cv.docx`` and ``job_desc.txt`` are paths inside the mount. The service depends
on Tika and Ollama, so the first run starts those containers too. For host
Ollama instead, set ``AITOS_HOST_OLLAMA=1`` (``scripts/container.sh`` /
``uv run poe cli --host-ollama``). Settings live in
:repo:`docker-compose.config.yml`. See :doc:`/guide/prompts-and-models`.

.. important::

   Pull a model before the first :doc:`analyze` or :doc:`generate`. The default
   prompts name ``gemma4:e2b``. :doc:`setup` can pull it, and so can:

   .. code-block:: bash

      docker compose --profile init run --rm ollama-init

.. warning::

   ``gemma4:e2b`` is the small default; larger tags are optional.

From source with uv and poe
---------------------------

You sync the checkout, then run the ``cli`` task. Extra arguments are passed
to ``aitos``.

.. code-block:: bash

   uv sync --all-extras
   uv run poe cli analyze my_cv.docx job_desc.txt

``uv run poe cli`` is the source form of the Docker command above. It does
not set ``COMPOSE_FILE``. With that variable unset, you get the production
``cli`` service and the runtime image. The task is listed on
:doc:`/development/uv-and-poe`. Profiles, ports, and ``AITOS_CLI_DATA`` are
on :doc:`/development/docker`.

.. tip::

   ``uv run poe cli --help`` prints the same help as ``aitos --help``.

After you install the wheel, you type ``aitos`` directly. That install is
:doc:`/intro/cli-quickstart`.

Commands
--------

- :doc:`analyze` scores one resume against one job description. It prints a
  JSON object, then a narrative, and writes that report to
  ``ats_report_<YYYY-mm-dd_HH-MM-SS>.txt`` in the working directory.
  ``--text-only`` keeps the narrative alone. ``--output`` replaces the path.
- :doc:`generate` reads numbered ``cvN`` and ``jobN`` pairs and writes a
  tailored CV. The default file is
  ``cv_output_<YYYY-mm-dd_HH-MM-SS>.txt`` in the working directory.
- :doc:`setup` prints the config and data directories, offers to write
  ``aitos.env``, and checks Ollama and Tika. ``--check`` changes nothing.
- :doc:`config` prints the settings :doc:`analyze`, :doc:`generate`, and
  :doc:`setup` will use. It does not contact Ollama or Tika, and it does
  not write a file. ``show`` is the same command.
- :doc:`db` creates and migrates the API database. ``create`` makes a new
  database. ``upgrade`` applies a later schema change. ``check`` reports a
  missing or outdated database and does not create the file.
- :doc:`serve` runs the HTTP API. Without the ``server`` extra it prints
  ``pip install 'aitos[server]'`` and exits 1. Without a current
  schema it names ``aitos db create`` or ``aitos db upgrade`` and exits 1.

Swagger UI and the HTTP routes are on :doc:`/guide/rest-api`.

.. seealso::

   :doc:`/guide/configuration` for environment variables and ``AITOS_HOME``.
   :doc:`/guide/prompts-and-models` for the YAML templates and model tags.
   :doc:`/intro/getting-started` for ``docker compose up`` and the model pull.
