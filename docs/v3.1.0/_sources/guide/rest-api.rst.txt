.. _rest-api:

REST API
========

You call the HTTP API to upload a resume, store a job description, score
the pair, and read the report. Swagger UI is the interactive form of the
same contract.

.. code-block:: bash

   curl -sS http://localhost:8080/api/openapi.yaml -o openapi.yaml

With Docker
-----------

Docker Desktop (macOS or Windows with WSL 2), or Docker CE with the Compose
plugin (Linux), is installed and running. This repository is your current
directory. Port 8080 is free, and you have enough disk and RAM for one
model.

.. code-block:: bash

   docker compose up -d

You open http://localhost:8080/api/docs for Swagger UI. The site itself is
http://localhost:8080/. nginx proxies ``/api/`` and leaves that prefix in
place, so the paths below are the same on port 8080 as on the API process.

On port 8080, ``GET /`` is the web app. On port 3000, ``GET /`` redirects
to ``/api/docs``, and ``GET /health`` answers there. The dev stack
publishes port 3000. The production stack publishes 8080.

.. important::

   Analysis calls Ollama. Pull a model before ``POST /api/analyze``. The
   default prompts name ``gemma4:e2b``.

   .. code-block:: bash

      docker compose --profile init run --rm ollama-init

.. warning::

   ``gemma4:e2b`` is the small default. ``POST /api/ollama/pull`` downloads
   whatever tag you send, and that can be just as large.

From source with uv and poe
---------------------------

``uv run poe up --prod`` is the source form of ``docker compose up -d``.
Swagger stays at http://localhost:8080/api/docs.

.. code-block:: bash

   uv sync --all-extras
   uv run poe up --prod
   uv run poe setup-ollama

``uv run poe up``, without ``--prod``, is the dev stack. The API is at
http://localhost:3000/api/docs, and the dev UI proxies ``/api`` at
http://localhost:3001/api/docs. ``uv run poe setup-ollama`` is the source
form of ``docker compose --profile init run --rm ollama-init``. To run
only the API, use :doc:`/cli/serve` (``uv run aitos serve``).

Swagger and the contract
------------------------

Swagger UI reads ``/api/openapi.json``. ``/api/openapi.yaml`` is
:repo:`contracts/openapi.yaml` unchanged. The JSON copy sets ``info.version`` from
the installed package. Field names are camelCase. How to edit the file is
:doc:`/development/api-contract`.

Uploads through port 8080 are limited to 32 MB. The production proxy waits
up to five minutes for a response, which covers a long analysis.

Endpoints
---------

Ids in the paths are strings. Deleting a resume or a job description also
deletes the reports that used it.

- ``GET /health`` reports ``database``, ``tika``, and ``ollama`` booleans,
  plus a ``providers`` object. One entry is false when that provider is down.
  A provider other than Ollama does not change the three booleans.
- ``GET /api/providers`` lists configured providers. The body has no key and
  no URL.
- ``GET /api/providers/{id}/models`` lists that provider's models. An unknown
  id is 404.
- ``GET /api/cv`` lists resumes, newest first, with a preview.
- ``POST /api/cv`` uploads a resume. The multipart field name is ``file``.
- ``GET /api/cv/{id}`` returns metadata and the full text.
- ``PUT /api/cv/{id}`` replaces the text. The body field is ``content``.
- ``DELETE /api/cv/{id}`` deletes the resume and its reports.
- ``GET /api/jd`` lists job descriptions, newest first.
- ``POST /api/jd`` creates one. The body fields are ``title`` and ``text``.
- ``GET /api/jd/{id}`` returns the title and the full text.
- ``PUT /api/jd/{id}`` replaces the title and the text.
- ``DELETE /api/jd/{id}`` deletes the job description and its reports.
- ``POST /api/analyze`` scores a pair. The body is ``cvId``, ``jdId``,
  ``model``, and an optional ``provider``. Omit ``provider`` and the id is
  ``ollama``. An unknown provider is 404.
- ``GET /api/report`` lists reports, newest first, with an overall score.
- ``GET /api/report/{id}`` returns scores, the narrative, the resume, and the job.
- ``DELETE /api/report/{id}`` deletes one report.
- ``POST /api/report/{id}/reanalyze`` scores the same pair with another
  ``model``. The body may include ``provider``. An unknown provider is 404.
- ``POST /api/providers/{id}/pull`` installs a model when that provider can.
  The body field is ``name``. A provider that cannot pull is 409.
- ``DELETE /api/providers/{id}/delete`` deletes a model when that provider
  can. ``name`` is in the JSON body. A provider that cannot delete is 409.
- ``GET /api/ollama/tags`` lists models installed in Ollama.
- ``GET /api/ollama/recommended-models`` lists tags from the prompt catalog.
- ``POST /api/ollama/pull`` installs a model. The body field is ``name``.
- ``DELETE /api/ollama/delete`` deletes a model. ``name`` is in the JSON body.

``GET /health`` returns 200, including when a dependency is down. You read
``false`` on ``database``, ``tika``, or ``ollama``, and on an entry in
``providers``. The error object below is for the other routes.

Upload, create, analyze, and fetch
----------------------------------

You copy the ids out of each response. ``POST /api/cv`` returns ``id``,
``filename``, and ``preview``. ``POST /api/jd`` returns ``id``.
``POST /api/analyze`` returns ``reportId``. The model tag has to be one
Ollama has installed.

.. code-block:: bash

   curl -sS -F file=@resume.pdf http://localhost:8080/api/cv

.. code-block:: bash

   curl -sS -H 'content-type: application/json' \
     -d '{"title":"Backend engineer","text":"Python and FastAPI."}' \
     http://localhost:8080/api/jd

.. code-block:: bash

   curl -sS -H 'content-type: application/json' \
     -d '{"cvId":"<cv-id>","jdId":"<jd-id>","model":"gemma4:e2b","provider":"ollama"}' \
     http://localhost:8080/api/analyze

.. code-block:: bash

   curl -sS http://localhost:8080/api/report/<report-id>

The report body includes ``model``, ``provider``, ``jsonReport``, ``humanReport``,
``createdAt``, ``updatedAt``, ``resumeId``, ``jobDescriptionId``,
``resume``, and ``jobDescription``. A list row adds ``cvFilename``,
``jdTitle``, and ``score``.

``PUT /api/cv/{id}`` sends ``{"content":"..."}`` and returns
``{"ok": true}``. ``PUT /api/jd/{id}`` sends ``title`` and ``text`` and
returns the same object. Reanalyze sends ``{"model":"<tag>","provider":"ollama"}``
and returns ``{"id":"<report-id>","status":"updated"}``. Pull sends
``{"name":"gemma4:e2b"}`` and returns ``success``, ``message``, and
``status``. Delete-model sends ``{"name":"<tag>"}`` and returns
``success`` and ``message``.

An empty job ``text`` is 400 ``{"error": "text is required"}``. An empty
``title`` is 400 ``{"error": "title is required"}``. An analyze body with
an empty ``cvId``, ``jdId``, or ``model`` is 400
``{"error": "cvId, jdId, model are required"}``.

Errors
------

Failed calls use one JSON object, ``{"error": "..."}``. The status tells
you which case it is.

- 400 is a missing or invalid value. An upload with no file name is
  ``{"error": "File is required"}``. A type the extractor refuses is also
  400, with the extractor's message.
- 404 is an unknown id. ``{"error": "CV not found"}``,
  ``{"error": "Job Description not found"}``,
  ``{"error": "Report not found"}``, and
  ``{"error": "Provider not found"}`` are the messages.
- 409 is pull or delete on a provider that cannot do that.
  ``{"error": "Provider openai-compatible cannot pull models"}`` is one.
- 500 is the server or a dependency. A resume or job id that analyze
  cannot load is 500 ``{"error": "CV or Job Description not found"}``.
- 502 is an extraction that started and then failed.

.. code-block:: bash

   curl -sS http://localhost:8080/api/cv/missing

.. code-block:: json

   {"error": "CV not found"}

.. seealso::

   :doc:`providers` for cloud models and the OpenAI-compatible server.
   :doc:`/cli/analyze` for the same score from the command line.
   :doc:`/intro/first-analysis` for the same steps in the web app.
   :doc:`/guide/how-it-works` for the path from nginx to Ollama.
