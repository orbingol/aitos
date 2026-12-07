CLI quickstart
==============

You score one resume against one job description from the terminal, using the
samples in the repository. The same command can print only the written report.

With Docker
-----------

Start the stack and pull a model first (:doc:`getting-started`). From the
repository folder:

.. code-block:: bash

   AITOS_CLI_DATA=./my-files docker compose run --rm cli analyze my_cv.docx job_desc.txt

The ``cli`` service is the ``aitos`` command. Its working directory is
``/data``. Set ``AITOS_CLI_DATA`` to the host folder that contains the resume
and the job description. When that variable is unset, Compose uses the named
volume ``cli_data``.
Compose reads the variable from the shell or from a ``.env`` file in the
repository root:

.. code-block:: bash

   AITOS_CLI_DATA=./my-cvs docker compose run --rm cli analyze resume.docx role.txt

The paths you pass are inside the container, so they are names relative to
the mounted directory, or absolute paths under ``/data``.

A successful run prints the reader it used, the model, the JSON object, and
then the written report. ``job_desc.txt`` is plain text, so its reader is
``text``:

::

   Resume extractor: tika
   Job description extractor: text
   Running ATS analysis with model: gemma4:31b

``--text-only`` skips the JSON and prints the written report:

.. code-block:: bash

   docker compose run --rm cli analyze cv1.docx job2.txt --text-only

``--model`` selects a tag that is already pulled. A bare name gets ``:latest``.
``gemma4:31b`` is the tag in the default prompt.

.. code-block:: bash

   docker compose run --rm cli analyze cv1.docx job2.txt --model gemma4:e4b

Other flags you will use immediately:

- ``--prompt`` is a prompt file name or path. The default is
  ``cv-analyzer-default.yaml``.
- ``--extractor`` is ``auto`` (the default), ``tika``, or ``local``.
- ``--poppler`` forces the local reader.
- ``--tika-url`` and ``--ollama-url`` override the URL for that run.

``auto`` uses Tika when it answers, and the local reader otherwise. Inside
Compose, Tika and Ollama are ``http://tika:9998`` and ``http://ollama:11434``.
``docker compose run --rm cli analyze --help`` lists every flag.

Exit codes are 0 on success, 1 when the command fails (the message goes to
stderr), and 2 on a usage error.

``build`` reads numbered ``cvN`` and ``jobN`` pairs and writes a tailored CV.
The sample directory is four pairs. The target job is a separate file, and it
can be one of those samples:

.. code-block:: bash

   docker compose run --rm cli build . job2.txt

The command writes ``cv_output_<YYYY-mm-dd_HH-MM-SS>.txt`` in the working
directory, which is the mounted host folder. ``--output tailored.txt`` changes
the name. The file still lands in that folder. ``--story`` adds an optional
text file. The default prompt is ``cv-builder-default.yaml``.

From source with uv and poe
---------------------------

After ``uv sync --all-extras`` (:doc:`getting-started`), the ``cli`` task runs
the same service. Extra words are passed to ``aitos``. The task does not
select another compose file, so this matches the ``docker compose run``
command above:

.. code-block:: bash

   uv run poe cli analyze cv1.docx job2.txt

That is ``docker compose run --rm cli analyze cv1.docx job2.txt``.
``uv run poe cli build . job2.txt`` is the tailored-CV command. Set
``AITOS_CLI_DATA`` in the environment the same way as in the Docker section.

``aitos setup`` checks Ollama and Tika and can write the CLI env file.
The flags and the directories it uses are in :doc:`../cli/setup` and
:doc:`../guide/configuration`.

.. seealso::

   Prompt files and model tags: :doc:`../guide/prompts-and-models`.
   Which reader runs: :doc:`../guide/extraction`.
   Every flag: :doc:`../cli/analyze`, :doc:`../cli/build`, and
   :doc:`../cli/setup`.
