.. _cli-generate:

``aitos generate``
==================

You write one tailored CV from example resume and job pairs plus a target
job. The command extracts those files, fills the builder prompt, and asks
the selected provider. The default provider is Ollama. The model's plain
text is saved.

.. code-block:: bash

   aitos generate ./pairs target-job.txt

With Docker
-----------

The Docker setup on :doc:`index` applies. The working directory inside the
container is ``/data``, so ``.`` is the mounted data directory.

.. code-block:: bash

   docker compose --profile tools run --rm cli generate . job_desc.txt

The file lands in that same directory. You find
``cv_output_<YYYY-mm-dd_HH-MM-SS>.txt`` in the folder you set as
``AITOS_CLI_DATA``, or in the ``cli_data`` volume when that variable is unset.

.. code-block:: bash

   AITOS_CLI_DATA=./my-data docker compose --profile tools run --rm cli \
     generate . target.txt --output tailored.txt

From source with uv and poe
---------------------------

.. code-block:: bash

   uv sync --all-extras
   uv run poe cli generate . job_desc.txt

``uv run poe cli`` is the source form of
``docker compose --profile tools run --rm cli``.

.. important::

   The default builder prompt names ``gemma4:31b``. Pull it before the first
   run. The download is about 20 GB. :doc:`setup` asks before it pulls.

Purpose
-------

You give the model several of your CVs, the jobs they were written for,
and one new job. It returns a plain-text CV aimed at that job. An optional
story file adds delivery notes and outcomes. You edit the result before
you send it.

.. list-table::
   :widths: 22 78

   * - **Reads**
     - A directory of ``cvN`` and ``jobN`` pairs, the target job file, an
       optional story file, and a prompt YAML. Tika and Ollama are used
       the same way as :doc:`analyze`.
   * - **Writes**
     - One UTF-8 text file. The default path is
       ``./cv_output_<YYYY-mm-dd_HH-MM-SS>.txt``. ``--output`` replaces it.
   * - **Exit codes**
     - ``0`` success. ``1`` a handled error on stderr. ``2`` a usage error.

Pairs
-----

``collect_pairs`` walks the data directory from index 1 upward, and stops
at the first missing ``jobN``. For each index it tries the job as ``.txt``,
then ``.pdf``, then ``.docx``, and the CV as ``.pdf``, then ``.docx``, then
``.txt``. A job with no CV is skipped. You see a warning that names the
job file, and the next pair keeps its own index. The scan ends at 999.

The directory has to exist. Otherwise stderr says
``Data directory not found`` and the command exits 1. An empty pair list
says ``No cv+job pairs found`` and exits 1.

The target job has to be a file (``Target job description file not found``).
A story path you pass has to be a file (``Story file not found``). A target
job whose type cannot be read says ``Unsupported target job format``.

What you see
------------

Warnings about skipped jobs are printed first. While each file is read you
see ``Extractor (<name>):`` and the reader (``tika``, ``local``, or
``text``). After the model returns, stdout continues with:

1. ``Loaded <N> CV+job pair(s)``
2. ``Generating CV with model:`` and the tag that ran
3. ``Story file loaded:`` and the path, only when you passed ``--story``
4. ``Output saved to:`` and the file that was written

The file is written before those four lines. A relative ``--output`` is
resolved from the working directory. In the ``cli`` container that
directory is ``/data``, so the file appears on the host under
``AITOS_CLI_DATA``.

Prompt, model, and story
------------------------

The default prompt is ``cv-builder-default.yaml``. It names ``gemma4:31b``
and asks for a plain-text CV that follows your examples, stays inside the
material you supplied, and avoids tables, columns, and graphics.
``--prompt`` and ``--model`` work as they do for :doc:`analyze`: a bare
model name becomes ``<name>:latest``. ``--provider`` chooses the provider
id and defaults to ``ollama``. An unknown id exits 1.

``--story`` is optional. Omit it and the prompt's story section is empty.
``--extractor``, ``--poppler``, ``--tika-url``, and ``--ollama-url`` match
:doc:`analyze`. ``--poppler`` forces the local reader.

.. code-block:: bash

   aitos generate ./pairs target.txt --story story.txt
   aitos generate ./pairs target.txt --output tailored.txt --extractor local
   aitos generate ./pairs target.txt --model gemma4:e4b
   aitos generate ./pairs target.txt --provider ollama --model gemma4:e4b

.. note::

   Pair indexes follow the file number. A skipped ``job1`` does not
   renumber ``job2`` down to 1. The prompt shows those same indexes.

.. seealso::

   :doc:`analyze` scores a resume instead of writing one.
   :doc:`/guide/prompts-and-models` for the builder template.
   :doc:`aitos` for the generated flag list.
