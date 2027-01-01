How it works
============

You follow one analysis from the browser to the model and back into SQLite.
The browser talks only to nginx. Tika and Ollama stay behind the API.

This is the production stack from :doc:`../intro/getting-started`. nginx
publishes port 8080. The other services use the Compose network.

::

   Browser
     |
     |  http://localhost:8080
     v
   nginx
     |-- /            the web app (static files)
     |-- /api/        FastAPI (the /api prefix is kept)
     |-- /docs/       this guide
     |
     v
   FastAPI
     |-- POST /api/cv
     |     save the file, extract text, store the text
     |       +--> ExtractorService --> Tika, or a local reader
     |       +--> SQLite table resumes
     |
     |-- POST /api/jd
     |     store the title and the text
     |       +--> SQLite table job_descriptions
     |
     |-- POST /api/analyze
     |     AnalysisService
     |       +--> PromptBuilder
     |       +--> ProviderRegistry
     |             +--> OllamaGateway --> Ollama
     |             +--> OpenAICompatGateway --> optional server
     |       +--> ResponseParser
     |       +--> SQLite table reports (includes provider)
     |
     v
   JSON, back through nginx to the browser

What each piece does
--------------------

The web app is a static SvelteKit site. nginx serves those files for ``/``
and for a reloaded address such as ``/reports/<id>``. It also proxies three
prefixes.

``/api/`` goes to FastAPI with the prefix left in place, so the browser's
``/api/cv`` is the API's ``/api/cv``. Uploads are limited to 32 MB at nginx.
The proxy waits up to five minutes, which covers a slow model.

``/docs/`` is this guide. ``/docs`` redirects to ``/docs/``.

Swagger UI is the API itself, at ``/api/docs``, so it uses the ``/api/``
proxy. The spec is the repository file
:repo:`contracts/openapi.yaml`, served as ``/api/openapi.yaml`` and
``/api/openapi.json``. FastAPI's generated schema is not served.

FastAPI routes call services. A service calls a gateway when it needs another
process.

- **ExtractorService** turns an uploaded resume into text. With the Compose
  default it calls the Tika gateway at ``http://tika:9998``. See
  :doc:`extraction`.
- **AnalysisService** loads the stored resume and job description, asks
  **PromptBuilder** for the prompt, and asks **ProviderRegistry** for the
  provider named on the request. The default id is ``ollama``.
- **ProviderRegistry** holds **OllamaGateway** and, when
  ``OPENAI_COMPAT_URL`` is set, **OpenAICompatGateway**. See
  :doc:`providers`.
- **Analyzer** calls the selected gateway and hands the reply to
  **ResponseParser**. Ollama's default URL is ``http://ollama:11434``
  unless ``OLLAMA_URL`` points somewhere else.
- **ResponseParser** takes the first JSON object in the reply as the scores
  and treats the text after it as the human report.
- **SQLite** stores the resume text, the job description, and the report.
  The original upload is a file next to the database. See
  :doc:`data-and-storage`.

On startup the API waits for Tika, creates the SQLite file if needed, and
runs the migrations before it listens. The container is marked healthy when
``/health`` answers. That response reports the database, Tika, and Ollama as
separate flags, and adds a ``providers`` map for every configured provider.
A provider other than Ollama can be down without changing those three
flags. nginx starts the site after the container is healthy, which
can be before a model is pulled.

The model name you pick in **New Analysis** is the name sent to Ollama.
Prompt selection is separate. When the model name before any colon is
``gpt-oss``, the prompt is ``cv-analyzer-gpt-oss.yaml``. Every other model
uses ``cv-analyzer-default.yaml``. The YAML file's own ``model`` field is not what
the web app sends. :doc:`prompts-and-models` covers that split.

**Reanalyze** loads the same resume and job description rows, so a text edit
you saved is included, and updates that report row.

The CLI uses the extractor, the prompt files, and the same provider registry.
It does not go through nginx, and it does not write SQLite. ``--provider``
selects the id. The default is ``ollama``:

::

   aitos analyze
     |
     +--> ExtractorService --> Tika, or a local reader
     +--> prompt YAML
     +--> ProviderRegistry --> Ollama, or an OpenAI-compatible server
     +--> ResponseParser
     |
     v
   the terminal (JSON, then the written report)

``aitos analyze`` does not write a report row. ``aitos generate`` uses the
builder prompt and writes a CV file. In Compose, the ``cli`` service reaches
Tika and Ollama by the same hostnames as the API. See
:doc:`../intro/cli-quickstart`.

.. seealso::

   Settings that change the URLs: :doc:`configuration`.
   Cloud models and another server: :doc:`providers`.
   Calling the HTTP API: :doc:`rest-api`.
