Linting
=======

You run the hooks with ``uv run poe pre-commit`` (or the ``lint`` alias) when
you work from source. Agents run the ``lint`` service. That service is the
same container the poe task starts. A second run should be clean, because
the hooks may rewrite files.

Pre-commit
----------

``uv run poe pre-commit`` runs every hook.

.. code-block:: bash

   uv run poe pre-commit

.. code-block:: bash

   COMPOSE_PROFILES=tools scripts/container.sh run --rm lint

You leave ``COMPOSE_FILE`` unset. ``scripts/container.sh`` appends
:repo:`docker-compose.tools.yml` when ``COMPOSE_PROFILES`` contains ``tools``.
The ``lint`` service is profile ``tools`` in that file, and a normal ``up``
does not start it. The image
mounts the repository at ``/app`` and runs ``uvx pre-commit run --all-files``.

.. important::

   Run the lint service again after it rewrites files. The second run is the
   one that should finish with no changes.

The hooks in ``.pre-commit-config.yaml`` are:

- trailing whitespace, a final newline, YAML, and TOML
- CRLF rejected and rewritten as LF
- tabs rejected and rewritten as spaces, except under ``apps/web/`` and in
  ``docs/Makefile`` (Make recipes need tabs, and the SvelteKit app uses tabs)
- markdownlint
- doc8 on ``docs/aitos/**/*.rst`` with ``--max-line-length 120``
- ruff check ``--fix`` and ruff format on ``src/``, ``tests/``, and ``migrations/``
- ``docker compose config``, which skips inside the lint image because that
  image has no Docker CLI (GitHub Actions runs it)
- hadolint and shellcheck through ``scripts/pre-commit-docker-lint.sh``, which
  skips inside the lint image because that image has no container CLI
  (GitHub Actions fails the hook when the CLI is missing)
- ESLint for ``apps/web`` through ``scripts/pre-commit-eslint.sh``
- zizmor, offline, failing at medium severity and medium confidence or higher
- zizmor again, with the pedantic persona, on
  ``.github/workflows/publish-wheel.yml`` and
  ``.github/workflows/publish-docs.yml``

``check-yaml`` skips ``docker-compose.dev.yml`` and ``docker-compose.test.yml``
because those files use Compose tags PyYAML does not know. The ruff hook
revision matches the ``ruff`` version locked for the ``dev`` group.

:repo:`.github/workflows/pre-commit.yml` runs ``uvx pre-commit run --all-files``
on ``ubuntu-26.04``, with Node.js 26 and uv. That is the CI form of the same
hooks.

Dockerfiles and shell scripts
-----------------------------

hadolint and shellcheck are profile ``tools`` in
:repo:`docker-compose.tools.yml`. Each image is pinned by digest. The tag is
a comment on the service. The repository is mounted read-only at ``/work``.

.. code-block:: bash

   COMPOSE_PROFILES=tools scripts/container.sh run --rm hadolint

.. code-block:: bash

   COMPOSE_PROFILES=tools scripts/container.sh run --rm shellcheck

hadolint reads :repo:`.hadolint.yaml`. Its failure threshold is warning, so
info and style do not fail the run. Put every ignore in that file with a
reason. shellcheck stays on its default severity. ``-P SCRIPTDIR -x`` follows
``source=`` directives that sit next to the script, which is how
``scripts/lib/worktree-env.sh`` is included.

hadolint checks ``docker/Dockerfile.backend``, ``docker/Dockerfile.docs``,
``docker/Dockerfile.lint``, and ``docker/Dockerfile.web``. shellcheck checks
``docker/backend/docker-entrypoint.sh`` and ``scripts/*.sh``. A second run
should be clean.

Ruff and the ``D`` rules
------------------------

``uv run poe pre-commit`` formats Python. The ruff hooks run ``ruff format`` and
``ruff check --fix`` on ``src/``, ``tests/``, and ``migrations/``.

Agents run ruff by itself in the dev backend container. The dev file installs
the ``dev`` group, which is where ruff lives, and it bind-mounts the tree the
formatter writes.

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh run --rm backend \
     uv run ruff check src tests migrations

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh run --rm backend \
     uv run ruff format src tests migrations

Ruff selects ``E``, ``F``, ``I``, ``UP``, ``B``, ``SIM``, and ``D``. The line
length is 120. ``[tool.ruff.lint.pydocstyle] convention`` is ``google``.

``D`` is the docstring gate described in :doc:`docs`. Two ignores matter while
you edit:

- ``D107`` is ignored. You document ``__init__`` arguments on the class.
- ``tests/**`` and ``src/aitos/migrations/**`` ignore ``D``.
- ``src/aitos/api/schemas/generated.py`` is in the ruff exclude list. You
  regenerate that file. You do not hand-edit it. See :doc:`api-contract`.

``B008`` is also ignored, because FastAPI declares dependencies with
``Depends()`` and ``File()`` in parameter defaults.

doc8
----

doc8 lints the Sphinx pages under ``docs/aitos/``. The limit is 180 characters,
the same as ruff and ``[tool.doc8]`` in ``pyproject.toml``. The pre-commit hook
passes ``--max-line-length 180`` and matches ``.rst`` files under
``docs/aitos/``.

A page that fails doc8 fails ``uv run poe pre-commit``. You wrap the line. The
sample in a ``.. code-block::`` is the command itself.

Frontend and workflows
----------------------

The ESLint hook covers ``.js``, ``.ts``, and ``.svelte``. You can also run the
frontend scripts on their own. There is no poe task for them. ``--no-deps``
skips the backend. The frontend image has to exist already.

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh run --rm --no-deps frontend npm run lint

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh run --rm --no-deps frontend npm run check

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh run --rm --no-deps frontend npm run format:check

``npm run lint`` is ESLint with ``--max-warnings 0``. ``npm run check`` is
``svelte-kit sync`` and ``svelte-check``. ``npm run format:check`` is Prettier.

Workflow files are checked with actionlint. opossum does not run this one-off
image. You use Docker or Apple ``container``:

.. code-block:: bash

   docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint:1.7.12

The workflows are :repo:`.github/workflows/tests-app.yml`,
:repo:`.github/workflows/build-package.yml`,
:repo:`.github/workflows/tests-wheel.yml`,
:repo:`.github/workflows/pre-commit.yml`,
:repo:`.github/workflows/build-docs.yml`,
:repo:`.github/workflows/publish-wheel.yml`,
:repo:`.github/workflows/publish-docs.yml`, and
:repo:`.github/workflows/zizmor.yml`.

zizmor
------

Two pre-commit hooks run zizmor offline, so the lint service and
:repo:`.github/workflows/pre-commit.yml` fail on the same findings.
The first hook reports medium severity and medium confidence or higher,
across every workflow, :repo:`.github/dependabot.yml`, and
``.pre-commit-config.yaml``.
The second hook is the pedantic persona and reads
:repo:`.github/workflows/publish-wheel.yml` and
:repo:`.github/workflows/publish-docs.yml`.

:repo:`.github/workflows/zizmor.yml` runs the online audits and uploads SARIF
to the repository Security tab. That workflow does not fail on findings.
A pull request from a fork cannot upload, because that token has no
``security-events: write``.

:repo:`.github/zizmor.yml` requires a commit SHA for every action.
:repo:`.github/dependabot.yml` opens one grouped pull request a week for
those pins, after a seven-day cooldown.
The reusable workflow call in ``build-package.yml`` stays on ``./``.
actionlint 1.7.12 rejects the ``$/`` syntax, so that line ignores
``self-repository``.

You run the same offline audit in a container. opossum does not run this
one-off image. You use Docker or Apple ``container``.

.. code-block:: bash

   docker run --rm -v "$PWD:/repo" -w /repo \
     ghcr.io/zizmorcore/zizmor:1.33.1 --offline .

Pass ``GH_TOKEN`` when you want the online audits. Do not print the token.

.. code-block:: bash

   docker run --rm -e GH_TOKEN -v "$PWD:/repo" -w /repo \
     ghcr.io/zizmorcore/zizmor:1.33.1 .

.. seealso::

   :doc:`docs`
      The Google docstring shape that ruff ``D`` enforces, and the doc8 limit.

   :doc:`testing`
      Pytest in the same dev backend container.
