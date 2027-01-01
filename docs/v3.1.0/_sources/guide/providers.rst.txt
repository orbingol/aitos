.. _providers:

Providers
=========

AiToS is local-first, with optional cloud providers. Ollama on this machine
is the default. A cloud tag and an OpenAI-compatible server are optional.
Each one asks before a resume is sent off the machine.

The web app, ``aitos analyze``, and ``aitos generate`` choose a provider
with ``--provider``. The default id is ``ollama``. A report stores that id.

Ollama Cloud
------------

A cloud model is a tag whose name is ``cloud`` or ends with ``-cloud``,
such as ``gemma3:cloud`` or ``gpt-oss:120b-cloud``. The model list marks it
with a Cloud badge. The app holds no Ollama key. You sign in inside the
``ollama`` container, and that daemon reaches Ollama Cloud.

.. warning::

   A cloud model sends the resume text off this machine. The web app asks
   every time. Nothing is stored to skip the question. Cancel sends nothing.

Ollama Cloud usage may be limited or billed. Current terms are on
`Ollama's pricing page <https://ollama.com/pricing>`_.

The sign-in is stored in the ``ollama_data`` volume. ``docker compose down -v``
deletes that volume, so the next start asks you to sign in again.

With Docker
~~~~~~~~~~~

Start the stack, then sign in and pull one cloud tag. ``ollama signin``
prints a URL. Open it and approve the device.

.. code-block:: bash

   docker compose up -d
   docker compose exec ollama ollama signin
   docker compose exec ollama ollama pull gpt-oss:120b-cloud

The tag shows the Cloud badge. A new analysis names Ollama in the
confirmation. The stored report uses provider ``ollama`` and that tag.

From source with uv and poe
~~~~~~~~~~~~~~~~~~~~~~~~~~~

``uv run poe up --prod`` starts the same stack as ``docker compose up -d``.
``uv run poe ollama-signin`` is ``ollama signin`` in the ``ollama`` service.
The stack has to be running first. The task does not download a model.

.. code-block:: bash

   uv sync --all-extras
   uv run poe up --prod
   uv run poe ollama-signin
   docker compose exec ollama ollama pull gpt-oss:120b-cloud

The pull is the same command as in the Docker section.

OpenAI-compatible servers
-------------------------

The ``openai-compatible`` provider calls ``GET /v1/models`` and a
non-streaming ``POST /v1/chat/completions``. The body is ``model``,
``messages``, and ``stream`` set to false. vLLM, LM Studio, and a llama.cpp
server all fit. There is no bundled vLLM service.

An empty ``OPENAI_COMPAT_URL`` leaves the provider off. The label defaults
to ``OpenAI-compatible``. ``OPENAI_COMPAT_REMOTE`` defaults to true, which
asks for confirmation before a resume is sent. Set it to ``false`` for a
LAN server when you do not want that question.

This provider can list models and generate. It cannot pull or delete.
``POST /api/providers/openai-compatible/pull`` and
``DELETE /api/providers/openai-compatible/delete`` answer 409.

.. note::

   vLLM in a Linux container on macOS has no GPU. Point
   ``OPENAI_COMPAT_URL`` at a GPU host.

``OPENAI_COMPAT_URL`` is the server origin. The gateway calls
``{origin}/v1/models`` and ``{origin}/v1/chat/completions``. A trailing
slash is removed. Do not put ``/v1`` in the setting.

.. code-block:: bash

   OPENAI_COMPAT_URL=http://gpu-host:8000

.. code-block:: bash

   OPENAI_COMPAT_URL=http://127.0.0.1:1234

.. code-block:: bash

   OPENAI_COMPAT_URL=http://127.0.0.1:8088

The first is vLLM on another machine. The second is LM Studio's usual local
port. The third is a llama.cpp server on a port other than 8080, which this
stack already publishes.

The API key
-----------

The key is a file. It is not stored in SQLite, not typed into the web app,
not returned by the API, and not written to the logs.

Compose reads the provider settings from
:repo:`docker-compose.config.yml`, which :repo:`docker-compose.yml`
includes. The URL in that file is empty, so the provider stays off and no
key file is required. To send a key:

1. Create the file with mode 600. Its only contents are the key. The
   default path is ``.secrets/openai_compat_api_key``.
   ``AITOS_OPENAI_COMPAT_API_KEY_FILE`` in ``.env`` selects another path.
2. In ``docker-compose.config.yml``, set ``OPENAI_COMPAT_API_KEY_FILE``
   to ``/run/secrets/openai_compat_api_key``.
3. Uncomment the service ``secrets`` list and the top-level ``secrets``
   block in that same file.

``.secrets/`` is gitignored. Leave the secret commented in git. Compose
refuses to start when an uncommented secret file is missing.

The CLI reads the same names from ``aitos.env``. Put the key at
``$XDG_CONFIG_HOME/aitos/secrets/openai_compat_api_key``, or under
``AITOS_HOME`` when that is set. Write the absolute path. The value is
not expanded.

.. code-block:: text

   OPENAI_COMPAT_URL=http://127.0.0.1:1234
   OPENAI_COMPAT_LABEL=Lab LLM
   OPENAI_COMPAT_REMOTE=true
   OPENAI_COMPAT_API_KEY_FILE=/absolute/path/openai_compat_api_key

``aitos setup`` prints each provider, whether it answered, and the key
file path. It does not print the key. See :doc:`/cli/setup`.

Privacy confirmation
--------------------

Before an analysis that uses a remote model, the web app opens a
confirmation that names the provider. That includes an Ollama tag of
``cloud`` or ending in ``-cloud``, and an OpenAI-compatible provider whose
``remote`` flag is true. The question is asked every time.

What cannot be pulled
---------------------

Ollama can pull and delete, including a cloud tag after you sign in. The
OpenAI-compatible provider cannot. The models page shows pull and delete
only when ``canPull`` or ``canDelete`` is true. Calling them on a provider
that cannot is 409, with no URL and no key in the error.

.. seealso::

   The settings names: :doc:`configuration`.
   The HTTP paths: :doc:`rest-api`.
   How a request picks a gateway: :doc:`how-it-works`.
