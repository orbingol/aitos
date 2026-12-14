Prompts and models
==================

You see which YAML file is sent to the model, how ``model`` and ``tag``
become a name, and how the recommended list changes on Apple Silicon.

The default analyzer prompt names ``gemma4`` and ``e2b``. Pull that tag
before you rely on it (:doc:`../intro/getting-started`):

.. code-block:: bash

   docker compose --profile ollama --profile init run --rm ollama-init

The packaged templates sit next to
:repo:`src/aitos/prompts/cv-analyzer-default.yaml`. They ship inside the
wheel as package data. A file looks like this:

.. code-block:: yaml

   model: gemma4
   tag: e2b
   prompt: |
     Resume text:
     {{RESUME}}

     Job description:
     {{JD}}

``model`` is required. ``tag`` defaults to ``latest`` when it is missing or
blank. The name sent to Ollama is ``model:tag``, so the file above is
``gemma4:e2b``. ``prompt`` is required and is kept as written, including the
trailing newline of the block scalar. ``last_update`` is a stamp for people
editing the file. The loader ignores it.

``{{RESUME}}`` and ``{{JD}}`` are replaced with the two texts. The builder
prompt uses ``{{EXAMPLES}}``, ``{{STORY}}``, and ``{{TARGET_JD}}``. Unknown
placeholders are left as they are.

Packaged files
--------------

``cv-analyzer-default.yaml``
   Analyzer prompt. ``model`` is ``gemma4``, ``tag`` is ``e2b``. This is the
   CLI default and the web default for every model whose name does not start
   with ``gpt-oss``.

``cv-analyzer-gpt-oss.yaml``
   Analyzer prompt. ``model`` is ``gpt-oss``, ``tag`` is ``latest``. The web
   app selects this file when the model name, before any colon, is
   ``gpt-oss``.

``cv-analyzer-qwen.yaml``
   Analyzer prompt. ``model`` is ``qwen3``, ``tag`` is ``latest``. The web
   app never selects this file. The CLI uses it when you pass ``--prompt``.

``cv-builder-default.yaml``
   Builder prompt for ``aitos generate``. ``model`` is ``gemma4``, ``tag`` is
   ``e2b``. Placeholders are ``{{EXAMPLES}}``, ``{{STORY}}``, and
   ``{{TARGET_JD}}``.

``recommended-models.yaml``
   The catalog of tags to offer. It is not a prompt. Files that fail to load
   as prompts are skipped, and this file is one of them.

The web app and the CLI choose files differently.

The web app looks at the model you picked in **New Analysis**. ``gpt-oss``
and ``gpt-oss:20b`` use the gpt-oss prompt. Every other name uses the default
analyzer prompt. The model string you picked is what the provider runs. The
``model`` field inside the YAML is not substituted in.

A cloud tag uses that same rule. The prompt is chosen from the name before
the first colon, so ``gemma3:cloud`` uses the default analyzer prompt and
``gpt-oss:120b-cloud`` uses the gpt-oss prompt. The tag, including
``-cloud``, is what the provider runs. See :doc:`providers`.

The CLI always starts from ``cv-analyzer-default.yaml`` for ``analyze``, and
from ``cv-builder-default.yaml`` for ``generate``, until you pass ``--prompt``.
``--prompt`` may be an absolute path, a path relative to the working
directory, or a file name inside the prompts directory. ``--model`` overrides
the name that is sent to Ollama. A value that already contains a tag is kept.
A bare name becomes that name plus ``:latest``. Omit ``--model`` to use
``model:tag`` from the file.

The next command uses the qwen prompt text and still runs ``gemma4:e2b``,
which is the tag the default setup pulls:

.. code-block:: bash

   docker compose run --rm cli analyze my_cv.docx job_desc.txt \
     --prompt cv-analyzer-qwen.yaml --model gemma4:e2b

``AITOS_PROMPTS_DIR`` (alias ``PROMPTS_DIR``) replaces the packaged directory
for both the API and the CLI. Leave it empty to keep the files in the
package.

Recommended models
------------------

:repo:`src/aitos/prompts/recommended-models.yaml` lists tags the UI can
offer. Each entry has a ``name``. An optional ``alt`` list can hold an
``apple`` tag. The current names are:

- ``gemma4:e2b``, apple ``gemma4:e2b-mlx``
- ``gemma4:e4b``, apple ``gemma4:e4b-mlx``
- ``gemma4:31b``, apple ``gemma4:31b-mlx``
- ``qwen3.5:35b``, apple ``qwen3.5:35b-mlx``
- ``qwen4:35b-a3b``, apple ``qwen4:35b-a3b-mlx-bf16``
- ``inkling-2-mini:26b-a5b``, apple ``inkling-2-mini:26b-a5b-nvfp4``
- ``gpt-oss:20b``
- ``deepseek-r1:14b``

**Manage AI Models** shows those names as buttons. Choosing one fills the
install field. **Install** pulls that tag into Ollama. **Delete** removes it
from Ollama. The buttons do not pull anything until you install.

``aitos setup`` collects ``model:tag`` from each prompt file, in file-name
order, then adds catalog names that are not already in the list. It asks
before each pull. Limit it with ``--model``. See :doc:`../intro/cli-quickstart`.

MLX
---

``OLLAMA_MLX=true`` replaces each catalog ``name`` with its ``apple`` tag
when one exists. Entries without an ``apple`` tag keep ``name``. The web
recommended list and ``aitos setup`` both follow that switch. Other keys in
``alt`` are unused.

Set this only when ``OLLAMA_URL`` points at Ollama on Apple Silicon. MLX
tags do not run in the Linux container this stack ships. The bundled
``ollama`` service is that Linux container.

With Docker
-----------

Compose does not pass a root ``.env`` value named ``OLLAMA_MLX`` into the
API. It reads ``AITOS_OLLAMA_URL`` and ``AITOS_OLLAMA_MLX``.

To keep Tika in Compose and use Ollama on the host (including MLX on Apple
Silicon), set ``AITOS_HOST_OLLAMA=1``. That skips Compose ``ollama`` and
defaults ``OLLAMA_URL`` to ``http://host.docker.internal:11434``
(:repo:`docker-compose.config.yml`):

.. code-block:: bash

   AITOS_HOST_OLLAMA=1 AITOS_OLLAMA_MLX=true docker compose up -d

Docker Desktop resolves ``host.docker.internal`` (the base compose file also
sets ``extra_hosts: host.docker.internal:host-gateway``). Pull models on the
host with ``ollama pull``; do not run ``ollama-init`` in this mode.

When you still want Compose Ollama, leave ``AITOS_HOST_OLLAMA`` unset and
pull with the init service (enable profile ``ollama``):

.. code-block:: bash

   docker compose --profile ollama --profile init run --rm ollama-init

``OLLAMA_INIT_MODELS`` is a space-separated list. The default is
``gemma4:e2b``.

From source with uv and poe
---------------------------

``uv run poe up --host-ollama`` sets ``AITOS_HOST_OLLAMA=1`` so
``scripts/container.sh`` skips profile ``ollama``. On Apple Container /
opossum, when ``AITOS_OLLAMA_URL`` is unset, the script fills it from the
Compose network gateway (opossum ignores ``host-gateway``).

.. code-block:: bash

   AITOS_OLLAMA_MLX=true uv run poe up --host-ollama
   ollama pull gemma4:e2b-mlx

``uv run poe setup-ollama`` stays for Compose Ollama only. ``--models`` sets
``OLLAMA_INIT_MODELS`` for that run.

.. warning::

   Larger tags such as ``gemma4:31b`` need much more disk and memory.
   The Compose default is ``gemma4:e2b``. Pull one tag you intend to run.

.. seealso::

   Every setting, including ``OLLAMA_URL``: :doc:`configuration`.
   The first pull: :doc:`../intro/getting-started`.
