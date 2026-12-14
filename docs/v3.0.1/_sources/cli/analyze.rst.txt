.. _cli-analyze:

``aitos analyze``
=================

You score one resume against one job description and print the result. The
command reads the two files, fills the analyzer prompt, and asks the
selected provider. The default provider is Ollama.

.. code-block:: bash

   aitos analyze resume.pdf job.txt

With Docker
-----------

The Docker setup on :doc:`index` applies. Paths are inside the ``/data``
mount. Set ``AITOS_CLI_DATA`` to that host folder. When it is unset, Compose
uses the named volume ``cli_data``.

.. code-block:: bash

   docker compose --profile tools run --rm cli analyze my_cv.docx job_desc.txt

Point the mount at the folder that holds the files:

.. code-block:: bash

   AITOS_CLI_DATA=./my-data docker compose --profile tools run --rm cli \
     analyze resume.pdf role.txt

From source with uv and poe
---------------------------

``uv run poe cli`` is the source form of the Docker command. You sync once
with ``uv sync --all-extras``.

.. code-block:: bash

   uv run poe cli analyze my_cv.docx job_desc.txt

.. important::

   The default prompt asks for ``gemma4:e2b``. Pull that model, or pass
   ``--model`` with a tag you already have, before this command.
   :doc:`setup` and ``docker compose --profile init run --rm ollama-init``
   both pull. ``gemma4:e2b`` is the small default.

Purpose
-------

You compare one resume with one job. The printed report is an ATS-style
reading of keyword match, parsing clarity, and formatting, plus a short
narrative. You review it yourself. It is not a hiring decision.

.. list-table::
   :widths: 22 78

   * - **Reads**
     - The resume file, the job file, and a prompt YAML. Settings come from
       ``aitos.env``, then ``.env``, then the environment. Tika is used when
       the extractor mode selects it. The selected provider generates the
       report. The default id is ``ollama``.
   * - **Writes**
     - One UTF-8 text file in the working directory. The default path is
       ``./ats_report_<YYYY-mm-dd_HH-MM-SS>.txt``. ``--output`` replaces it.
       The same text is printed on stdout.
   * - **Exit codes**
     - ``0`` success. ``1`` a handled error on stderr. ``2`` a usage error.

What you see
------------

When the run finishes, stdout is four parts, in this order:

1. ``Resume extractor:`` and the reader that handled the resume
   (``tika``, ``local``, or ``text``).
2. ``Job description extractor:`` and the reader for the job file.
3. ``Running ATS analysis with model:`` and the model tag that ran.
4. The JSON object, then the human-readable report.
5. ``Output saved to:`` and the report path.

``--text-only`` keeps the two extractor lines, the model line, and the
narrative. It skips the JSON in both stdout and the file. The file still
holds the narrative.

The default prompt, ``cv-analyzer-default.yaml``, asks the model for
``parsing_clarity_score``, ``keyword_match_score``,
``formatting_safety_score``, ``overall_score``, ``weighted_overall_score``,
``top_missing_keywords``, ``technical_questions``, ``cultural_questions``,
and ``summary``, then a narrative with parsing, keywords, formatting,
suggestions, and questions. The CLI prints that object, then the
narrative. Omitted keys are absent from that JSON. A completion with no
JSON object raises an error, and the report lines stay unprinted.

Files and the extractor
-----------------------

Both arguments have to be files. A missing resume prints
``Resume file not found`` on stderr. A missing job prints
``Job description file not found``. Either one exits 1.

``.txt`` is always read as UTF-8. ``--extractor`` chooses the reader for
other types:

- ``auto``, the default, uses Tika when Tika answers, and the local reader
  otherwise.
- ``tika`` sends the file to Tika.
- ``local`` reads PDF with pypdf and DOCX with mammoth.

``--poppler`` forces ``local``, including when you also pass another
``--extractor``. The local reader does not shell out to Poppler. An
unsupported type prints ``Unsupported file format`` or
``Unsupported job description file format`` and exits 1. An empty extract
prints ``Extraction failed: Resulting file is empty`` or
``Job description extraction failed: Resulting file is empty``.

``--tika-url`` and ``--ollama-url`` override the settings for this run
only.

Prompt and model
----------------

``--prompt`` is a file name or a path. The search tries that path, then
the working directory, then the prompts directory. The packaged default
is ``cv-analyzer-default.yaml``, which names ``gemma4:e2b``.
``AITOS_PROMPTS_DIR`` or ``PROMPTS_DIR`` replaces the packaged directory.
A missing file prints ``Prompt file not found`` and exits 1.

``--model`` replaces the tag from the prompt. A name with no tag is sent
as ``<name>:latest``. A value that already contains a tag is kept. Omit
the flag to keep the prompt's model. The templates and the catalog are
:doc:`/guide/prompts-and-models`.

``--provider`` chooses the provider id. The default is ``ollama``. An
unknown id exits 1 and prints ``Unknown provider:`` and that id. Settings
for an OpenAI-compatible server come from ``aitos.env``. See
:doc:`/guide/providers`.

.. code-block:: bash

   aitos analyze resume.pdf job.txt --text-only
   aitos analyze resume.pdf job.txt --output report.txt
   aitos analyze resume.pdf job.txt --extractor local
   aitos analyze resume.pdf job.txt --model gemma4:e2b
   aitos analyze resume.pdf job.txt --provider ollama --model gemma3:cloud
   aitos analyze resume.pdf job.txt --prompt cv-analyzer-gpt-oss.yaml

.. note::

   Tika is optional. With ``--extractor auto``, a silent Tika falls back
   to the local reader for PDF, DOCX, and TXT. See :doc:`/guide/extraction`.

.. seealso::

   :doc:`generate` writes a CV instead of a score.
   :doc:`/guide/rest-api` is the same scoring step over HTTP.
   :doc:`aitos` for the generated flag list.
