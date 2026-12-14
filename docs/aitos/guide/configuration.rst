Configuration
=============

You set every runtime value as an environment variable, and you see which
file the CLI reads before the environment. Compose sets the variables the
web stack actually uses.

A working ``.env`` in the directory where you start the API can hold:

.. code-block:: bash

   OLLAMA_URL=http://localhost:11434
   TIKA_URL=http://localhost:9998
   TIKA_ENABLE=true

Those names are the :repo:`src/aitos/config.py` fields in upper snake case.
Unknown keys are ignored. :repo:`.env-example` lists the same names.

Settings
--------

.. list-table::
   :header-rows: 1
   :widths: 32 36 32

   * - Variable
     - Default
     - What it sets
   * - ``BACKEND_PORT``
     - ``3000``
     - Loaded into settings. ``aitos serve --port`` also defaults to 3000.
       Compose listens on 3000 inside the network and does not publish that
       port.
   * - ``DATABASE_URL``
     - ``aitos.db`` in the data directory
     - SQLite database. Lookup is ``$AITOS_HOME/data``, then
       ``$XDG_DATA_HOME/aitos``, then ``~/.local/share/aitos``. ``.env`` in
       the working directory overrides it. Compose sets
       ``sqlite+aiosqlite:////app/.data/aitos.db`` on the volume.
   * - ``UPLOADS_DIR``
     - ``uploads`` in the data directory
     - Original CV files, kept next to the database. Not
       ``~/.cache``. ``.env`` overrides it. Compose sets
       ``/app/.data/uploads``.
   * - ``TIKA_ENABLE``
     - ``true``
     - ``true`` sends PDF and Word uploads to Tika. ``false`` uses the local
       readers. The API does not fall back while this is true.
   * - ``TIKA_URL``
     - ``http://localhost:9998``
     - Tika base URL. Compose sets ``http://tika:9998``.
   * - ``TIKA_TIMEOUT_MS``
     - ``10000``
     - How long one Tika call may take, in milliseconds.
   * - ``OLLAMA_URL``
     - ``http://localhost:11434``
     - Ollama base URL. Compose sets ``http://ollama:11434`` unless
       ``AITOS_OLLAMA_URL`` is set.
   * - ``OLLAMA_MLX``
     - ``false``
     - ``true`` uses the ``apple`` tag from the model catalog. Set it only
       when ``OLLAMA_URL`` is Ollama on Apple Silicon. Compose reads
       ``AITOS_OLLAMA_MLX``.
   * - ``AITOS_PROMPTS_DIR``
     - empty
     - Prompt directory. ``PROMPTS_DIR`` is an alias. Empty uses the
       templates packaged with ``aitos``.
   * - ``OPENAPI_PATH``
     - empty
     - Path to the OpenAPI document. Empty uses ``./openapi.yaml`` when
       that file exists, otherwise ``contracts/openapi.yaml`` under the
       repository root, otherwise the copy packaged with ``aitos``.
   * - ``SWAGGER_UI_VERSION``
     - ``5.32.2``
     - Swagger UI release loaded by the API docs page.
   * - ``OPENAI_COMPAT_URL``
     - empty
     - Origin of an OpenAI-compatible server. Empty disables that provider.
       The gateway calls ``/v1/models`` and ``/v1/chat/completions`` on it.
   * - ``OPENAI_COMPAT_LABEL``
     - ``OpenAI-compatible``
     - Name shown for that provider.
   * - ``OPENAI_COMPAT_REMOTE``
     - ``true``
     - ``true`` asks before a resume is sent to that provider. ``false``
       skips the question, for a LAN server.
   * - ``OPENAI_COMPAT_API_KEY_FILE``
     - empty
     - Path of a file whose contents are the bearer token. Empty sends no
       key. The file is read once when the provider registry is built.
   * - ``LLM_TIMEOUT_S``
     - ``600``
     - How long one Ollama or OpenAI-compatible request may run, in seconds.

Booleans accept ``true`` and ``false``.

``aitos analyze`` and ``aitos generate`` accept ``--tika-url`` and
``--ollama-url``. Those override ``TIKA_URL`` and ``OLLAMA_URL`` for that
command. ``--port`` on ``aitos serve`` is the listen port. It is not
``BACKEND_PORT``.

With Docker
-----------

The backend service in :repo:`docker-compose.yml` sets ``DATABASE_URL``,
``UPLOADS_DIR``, ``TIKA_URL``, ``TIKA_ENABLE``, ``OLLAMA_URL``, and
``OLLAMA_MLX``. :repo:`docker-compose.config.yml` is included from that
file and sets ``OPENAI_COMPAT_URL``, ``OPENAI_COMPAT_LABEL``,
``OPENAI_COMPAT_REMOTE``, ``OPENAI_COMPAT_API_KEY_FILE``, and
``LLM_TIMEOUT_S``. The URL there is empty unless you edit the file.
The key stays in a commented Compose secret. See :doc:`providers`.
A root ``.env`` is used for Compose interpolation. It does
not replace those assignments. ``OLLAMA_URL=...`` in that file does not
change the API. Set ``AITOS_OLLAMA_URL`` instead. The same split applies to
``OLLAMA_MLX`` and ``AITOS_OLLAMA_MLX``. Outside Compose, the
``OPENAI_COMPAT_*`` names in ``.env`` are settings. :repo:`.env-example`
lists them commented out.

.. code-block:: bash

   AITOS_HOST_OLLAMA=1 AITOS_OLLAMA_MLX=true docker compose up -d

``TIKA_URL`` inside the API container stays ``http://tika:9998``.
``AITOS_HOST_OLLAMA=1`` skips Compose ``ollama`` (profile ``ollama``) and
defaults ``AITOS_OLLAMA_URL`` to ``http://host.docker.internal:11434``.
Ollama URL, MLX, ``OLLAMA_NUM_CTX``, and Compose ``OLLAMA_CONTEXT_LENGTH``
are edited in :repo:`docker-compose.config.yml`.

These Compose variables are not settings fields. They still change what the
stack does:

.. list-table::
   :header-rows: 1
   :widths: 34 66

   * - Variable
     - What it sets
   * - ``AITOS_OLLAMA_URL``
     - Value of ``OLLAMA_URL`` in the API and the ``cli`` service. Default
       ``http://ollama:11434`` (or ``http://host.docker.internal:11434`` with
       ``AITOS_HOST_OLLAMA``).
   * - ``AITOS_OLLAMA_MLX``
     - Value of ``OLLAMA_MLX`` in the API and the ``cli`` service. Default
       ``false``.
   * - ``OLLAMA_NUM_CTX``
     - Context window for Ollama ``generate`` ``options.num_ctx`` (Settings).
       Default ``16384``. ``0`` omits the option.
   * - ``OLLAMA_CONTEXT_LENGTH``
     - Compose Ollama server default context. Default ``16384``.
   * - ``AITOS_HOST_OLLAMA``
     - When ``1`` / ``true`` / ``yes``, ``scripts/container.sh`` does not
       enable profile ``ollama``. Poe ``up --host-ollama`` and
       ``cli --host-ollama`` set this.
   * - ``AITOS_CLI_DATA``
     - Host directory mounted at ``/data`` for ``cli``. When unset, Compose
       uses the named volume ``cli_data``.
   * - ``OLLAMA_INIT_MODELS``
     - Space-separated tags for ``ollama-init``. Default ``gemma4:e2b``.
   * - ``OLLAMA_MODELS_PATH``
     - Host path or named volume mounted at ``/root/.ollama``. Default volume
       ``ollama_data``.

From source with uv and poe
---------------------------

``uv run poe up --prod`` starts that same Compose file, so the table above
is how you configure it. Put ``AITOS_OLLAMA_URL`` and ``AITOS_OLLAMA_MLX``
in the environment of the poe command, or in the root ``.env``, the same way
as the Docker section. Prefer ``--host-ollama`` over editing the compose
URL by hand:

.. code-block:: bash

   AITOS_OLLAMA_MLX=true uv run poe up --prod --host-ollama

The CLI env file
----------------

``aitos analyze``, ``aitos generate``, and ``aitos setup`` load settings in
this order. Later sources win:

1. ``aitos.env`` in the config directory.
2. ``.env`` in the working directory.
3. The process environment.

``aitos serve`` does not read ``aitos.env``. It reads ``.env`` in the
working directory, then the process environment. The API image is started
with the Compose environment, which wins over a file inside the container.

``aitos setup`` can write ``aitos.env``. The file it writes contains
``OLLAMA_URL`` and ``TIKA_URL`` only. Add ``OPENAI_COMPAT_URL``,
``OPENAI_COMPAT_LABEL``, ``OPENAI_COMPAT_REMOTE``, and
``OPENAI_COMPAT_API_KEY_FILE`` yourself. Setup asks
before it overwrites an existing file. The key file path it suggests is
``$XDG_CONFIG_HOME/aitos/secrets/openai_compat_api_key``, or under
``AITOS_HOME``. Setup prints that path and does not print the key.

Directories
------------

Host paths follow the XDG layout. ``AITOS_HOME`` wins over the XDG variables.
An empty variable is treated as unset, and ``~`` in a value is expanded.
The working directory does not change these paths. ``.env`` and the
environment can still point ``DATABASE_URL`` and ``UPLOADS_DIR`` somewhere
else. A relative path in that override follows the directory you start from.

.. list-table::
   :header-rows: 1
   :widths: 16 50 34

   * - Role
     - Lookup, first match
     - What is stored there
   * - Config
     - ``$AITOS_HOME/config``, ``$XDG_CONFIG_HOME/aitos``, ``~/.config/aitos``
     - ``aitos.env``, written by ``aitos setup``
   * - Data
     - ``$AITOS_HOME/data``, ``$XDG_DATA_HOME/aitos``, ``~/.local/share/aitos``
     - ``aitos.db`` and ``uploads/`` for ``aitos serve``

``aitos.env`` is ``<config directory>/aitos.env``. ``analyze`` and ``generate``
do not write reports in the data directory.

There is no cache directory. ``XDG_CACHE_HOME`` and ``~/.cache/aitos`` are
not used. A successful upload deletes its file from ``uploads/`` after the
resume row is stored. A failed extraction can leave that file behind.

.. seealso::

   What those directories and volumes hold: :doc:`data-and-storage`.
   Model tags and ``OLLAMA_MLX``: :doc:`prompts-and-models`.
   Cloud models and the key file: :doc:`providers`.
