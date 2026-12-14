.. _cli-setup:

``aitos setup``
===============

You check that each configured provider and Tika answer, and you write the
CLI env file. The command prints the config and data directories, then
offers to record the current URLs and to pull any missing Ollama models.

.. code-block:: bash

   aitos setup

With Docker
-----------

The Docker setup on :doc:`index` applies. In the ``cli`` container,
``OLLAMA_URL`` is ``http://ollama:11434`` and ``TIKA_URL`` is
``http://tika:9998``. The environment wins over ``aitos.env``, so this
run checks the Compose services, not localhost on your machine.

.. code-block:: bash

   docker compose --profile tools run --rm cli setup --check

From source with uv and poe
---------------------------

.. code-block:: bash

   uv sync --all-extras
   uv run poe cli setup --check

``uv run poe cli`` is the source form of
``docker compose --profile tools run --rm cli``.

Purpose
-------

You confirm the providers the other commands call, and you store the Ollama
and Tika URLs. You also see which prompt and catalog models are already
installed. Nothing is pulled until you accept the question, or until you
pass ``--yes``. An OpenAI-compatible provider is listed when
``OPENAI_COMPAT_URL`` is set. Pull and delete stay on Ollama.

.. list-table::
   :widths: 22 78

   * - **Reads**
     - The config and data directories, ``aitos.env`` when it exists, the
       prompt YAML files, and ``recommended-models.yaml``. Each provider's
       health. Tika's health. The OpenAI-compatible key file path, when set.
   * - **Writes**
     - ``aitos.env`` with ``OLLAMA_URL`` and ``TIKA_URL``, when you accept
       and ``--check`` is off. Model pulls go to Ollama, not to a file in
       the repository.
   * - **Exit codes**
     - ``0`` success. ``1`` when ``--check`` is set and Ollama is
       unreachable. ``2`` a usage error.

``--check`` still prints on stdout when it exits 1. The "handled error on
stderr" line on :doc:`index` is for :doc:`analyze`, :doc:`generate`, and
:doc:`serve`. Usage errors from this command still exit 2.

Directories and ``aitos.env``
-----------------------------

The first two lines are the config directory and the data directory.
Lookup is ``$AITOS_HOME/config`` and ``$AITOS_HOME/data``, then the XDG
paths, then ``~/.config/aitos`` and ``~/.local/share/aitos``. The env
file is ``aitos.env`` in the config directory. Details are on
:doc:`/guide/configuration`.

Without ``--check``, you are asked whether to write that file, or to
overwrite it when it already exists. ``--yes`` answers yes. A refusal
prints ``Skipped`` and the path. A write prints ``Wrote`` and the path.
The file is two lines, the URLs already in settings. On a host install
the defaults look like this. In the ``cli`` container the hostnames are
``ollama`` and ``tika``.

.. code-block:: text

   OLLAMA_URL=http://localhost:11434
   TIKA_URL=http://localhost:9998

``--check`` does not write. It prints ``User env file:`` or
``User env file is absent:`` and the path.

Ollama
------

When Ollama answers, you see ``Ollama is reachable at`` and the URL.
Setup then collects model tags from each prompt file, in file-name order,
and then from the catalog. Each tag is listed once.

A tag that is installed prints ``<tag> is installed.`` A tag that is
missing prints ``<tag> is not installed. The download can be several
gigabytes.`` Without ``--check``, you are asked ``Pull <tag>?`` followed
by the same size sentence. Decline and you see ``Skipped pulling <tag>.``.
Accept and, after the download, ``Pulled <tag>.``.

.. warning::

   ``gemma4:e2b``, the default analyzer and builder tag, is the small pull.
   ``--yes`` accepts every missing tag in that list. Pass ``--model`` when
   you want a shorter list.

``--model`` may be repeated. Only tags that appear in the prompts or the
catalog are pulled. Anything else prints ``<tag> is not listed in the
prompts or the model catalog.`` and is skipped. Repeating a tag does not
pull it twice.

Each configured provider is printed as ``Provider <id> (<label>):`` and
either ``reachable`` or ``not reachable``. The OpenAI-compatible line
includes its URL when one is set. A configured key file is printed as a
path. The key itself is not printed. When that provider is on and the path
is unset, setup prints a suggested path under ``$XDG_CONFIG_HOME/aitos/secrets``
or ``AITOS_HOME``.

When Ollama does not answer, you get the URL, then install hints:
Ollama.app or ``brew install ollama``, the Linux download, and:

.. code-block:: bash

   docker run -d -p 11434:11434 -v ollama:/root/.ollama ollama/ollama

``--check`` then exits 1. Without ``--check``, those hints are still
printed and the command exits 0.

Tika
----

Tika is checked after Ollama. Reachable prints ``Tika is reachable at``
and the URL. Unreachable prints the URL, then
``Tika is optional. --extractor auto falls back to the local reader.``,
then:

.. code-block:: bash

   docker run -d -p 9998:9998 apache/tika:latest-full

Tika's result does not change the exit code. :doc:`analyze` and
:doc:`generate` still run with the local reader when the mode is ``auto``.

.. code-block:: bash

   aitos setup --check
   aitos setup --yes --model gemma4:e2b
   aitos setup --model gemma4:e2b --model gemma4:31b

.. seealso::

   :doc:`/guide/prompts-and-models` for the catalog ``setup`` reads.
   :doc:`/intro/getting-started` for the Compose model pull.
   :doc:`aitos` for the generated flag list.
