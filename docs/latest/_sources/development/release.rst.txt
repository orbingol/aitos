Release the wheel
=================

You build the ``aitos`` wheel and sdist in a container. There is no poe task
for the release. People working from source keep using ``uv run poe``. Agents
build the artifacts in a one-off image. The wheel install and
``aitos setup --check`` stay inside the smoke-test image.

Build
-----

setuptools-scm reads the git tag. A tag ``v1.2.3`` becomes version ``1.2.3``.
With no tag, ``fallback_version`` in ``pyproject.toml`` is ``1.0.0``. A
container that cannot see ``.git`` sets ``SETUPTOOLS_SCM_PRETEND_VERSION``.
The local build and the ``wheel`` job use ``0.0.0``.

.. code-block:: bash

   container run --rm -v "$PWD:/src" -w /src \
     -e SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 \
     ghcr.io/astral-sh/uv:python3.12-bookworm-slim \
     uv build --out-dir /src/dist

``uv build`` writes the wheel and the sdist under ``dist/``. The base install
is the CLI and the services. FastAPI, SQLAlchemy, and Alembic are the
``server`` extra, so they are not dependencies of the wheel. Prompt templates
ship as package data under ``aitos/prompts/``.

When that uv image tag is missing and ``aitos-backend:dev`` is already built,
you run the same build with the dev image:

.. code-block:: bash

   container run --rm -v "$PWD:/src" -w /src \
     -e SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 \
     --entrypoint uv \
     aitos-backend:dev \
     build --out-dir /src/dist

This build uses a one-off uv image. ``scripts/container.sh`` runs the API,
the UI, and the docs. ``uv build`` stays in the command above.

Smoke test
----------

You repeat the smoke test on Python 3.12, 3.13, 3.14, and 3.15.
The install happens inside the container. ``aitos setup --check`` is part of
that script. It is expected to exit non-zero and to mention Ollama, because
the slim image has no Ollama daemon.

.. code-block:: bash

   container run --rm -v "$PWD/dist:/src/dist:ro" python:3.12-slim sh -s <<'EOF'
   set -eu
   pip install /src/dist/aitos-*.whl
   aitos --version
   aitos analyze --help
   python -c "import importlib.resources as r; assert (r.files('aitos')/'prompts'/'cv-analyzer-default.yaml').is_file()"
   if python -c "import fastapi" >/dev/null 2>&1; then
     echo "fastapi imported from the base install" >&2
     exit 1
   fi
   setup_status=0
   setup_output="$(aitos setup --check 2>&1)" || setup_status=$?
   if [ "$setup_status" -eq 0 ]; then
     echo "aitos setup --check exited 0" >&2
     exit 1
   fi
   case "$setup_output" in
     *Ollama*) ;;
     *)
       echo "aitos setup --check output did not mention Ollama" >&2
       exit 1
       ;;
   esac
   EOF

You run the same script with ``python:3.13-slim``, ``python:3.14-slim``, and
``python:3.15-slim`` in place of ``python:3.12-slim``. The checks are:

- ``aitos --version`` and ``aitos analyze --help`` succeed
- ``aitos/prompts/cv-analyzer-default.yaml`` is in the installed package
- ``import fastapi`` fails
- ``aitos setup --check`` exits non-zero and its output mentions Ollama

The ``build`` job in :repo:`.github/workflows/build-package.yml` runs
``uv build`` with ``SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0`` on ``ubuntu-26.04``.
:repo:`.github/workflows/tests-wheel.yml` is called from that workflow. Its
``test`` job installs that same wheel with ``docker run`` on
``python:3.12-slim``, ``python:3.13-slim``, ``python:3.14-slim``, and
``python:3.15-slim``. Each matrix cell also runs the CLI subprocess suite
against the mock stack from ``docker-compose.test.yml``. It does not publish
the wheel.

Publish
-------

You publish a GitHub release when you want a tag's artifacts attached to it.
:repo:`.github/workflows/publish-wheel.yml` runs on that ``published`` release, on
``ubuntu-26.04``. It checks out with ``fetch-depth: 0`` so setuptools-scm can
see the tag, and it does not persist git credentials. It installs uv and runs
``uv build``. It writes ``SHA256SUMS`` in ``dist/`` and uploads every file
there with ``gh release upload``: the wheel, the sdist, and ``SHA256SUMS``.
The job token has ``contents: write`` for that upload.

``workflow_dispatch`` takes a ``version`` input without a leading ``v``. The
job exports that value as ``SETUPTOOLS_SCM_PRETEND_VERSION``, builds the same
artifacts, and skips the upload. The upload step is limited to
``github.event_name == 'release'``.

A published release also runs :repo:`.github/workflows/publish-docs.yml`.
That workflow builds once, installs the HTML into ``docs/vX.Y.Z`` and
``docs/dev``, and refreshes ``docs/latest`` from the highest stable version.
See :doc:`docs`.

A published wheel is what a machine that runs the CLI installs. This checkout
stays on ``uv run poe`` and the container commands in :doc:`uv-and-poe`.

.. seealso::

   :doc:`docker`
      How ``scripts/container.sh`` picks ``SETUPTOOLS_SCM_PRETEND_VERSION``
      for image builds.

   :doc:`testing`
      The unit tests the matrix runs on the same Python versions.
