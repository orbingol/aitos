Build the documentation
========================

You build this guide with ``uv run poe docs`` when you work from source.
Agents serve it with the dev ``docs`` service. Both paths use Sphinx. The
source pages are ``docs/aitos/``. ``docs/conf.py`` and ``docs/Makefile`` sit
next to that directory.

Autodoc imports the service, API, and database modules. Those imports need
the ``server`` extra, so you sync with ``uv sync --all-extras`` before the
first build. Without that extra, Sphinx prints a traceback for every module
it cannot import.

Build
-----

.. code-block:: bash

   uv run poe docs

That runs ``make clean html`` in ``docs/``. HTML is written to
``docs/_build/html``. ``make html`` calls ``sphinx-build`` on source directory
``aitos`` with ``-c .`` so the config in ``docs/`` is used. The theme defaults
to Furo. You can switch it when the theme package is already installed:

.. code-block:: bash

   make -C docs html SPHINX_THEME=alabaster

:repo:`.github/workflows/build-docs.yml` is the strict build. Every push
to ``main`` runs it, and so does ``workflow_dispatch``. A pull request into
``main`` runs it when the pull request changes ``docs/``, ``src/``,
``pyproject.toml``, ``uv.lock``, ``.poe_tasks.toml``, or the workflow file.
The runner is ``ubuntu-26.04``. The job syncs and builds with warnings as
errors:

.. code-block:: bash

   uv sync --frozen --all-extras

.. code-block:: bash

   SPHINXOPTS="-W --keep-going" uv run poe docs

You use the same ``SPHINXOPTS`` locally when you want that bar. The workflow
grants ``contents: read`` only, so the uv setup step disables its cache.

Serve
-----

.. code-block:: bash

   uv run poe docs-serve
   uv run poe docs-serve --port 9000

``docs-serve`` runs ``make clean html serve``. The default ``PORT`` is 3002.
``sphinx-autobuild`` reloads as you edit, and it opens a browser tab.

The dev Compose service is the container form. It publishes the same port.

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh up docs

You then open http://localhost:3002. The container command is
``sphinx-autobuild aitos /app/docs-build/html -c . --host 0.0.0.0 --port 3002``.
Output goes to the ``docs_build`` volume, not to ``docs/_build`` on the host,
so a host build and the container build do not share doctrees. The service
bind-mounts ``./docs`` read-write, and ``./src``, ``./pyproject.toml``,
``./README.md``, and ``./LICENSE`` read-only. A docstring edit under ``src/``
is visible on the next reload.

.. warning::

   Host ``uv run poe docs-serve`` and the dev ``docs`` service both default to
   port 3002. You run one of them, or you pass ``--port`` to the poe task.

Production bakes the HTML into ``aitos-docs:runtime``. nginx proxies it:

- http://localhost:8080/docs returns 301 to ``/docs/``
- http://localhost:8080/docs/ is the guide

The image build syncs ``--group docs --extra server`` and runs ``sphinx-build``.
After a docs-dependency change you rebuild. ``uv run poe build`` rebuilds the
dev images. The container form is:

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh build docs

``docs/_build/`` is gitignored. You do not commit the HTML.

Publish
-------

:repo:`.github/workflows/publish-docs.yml` publishes this guide to GitHub
Pages. A push to ``main`` publishes ``/docs/dev`` only. A published release
builds once and installs that HTML into both ``/docs/vX.Y.Z`` and
``/docs/dev``, then refreshes ``/docs/latest``. ``workflow_dispatch``
takes an optional ``tag`` input, such as ``v2.1.0``, and does the same as a
release for that tag. An empty ``tag`` publishes ``dev`` from the default
branch.

The site lives on the ``gh-pages`` branch. GitHub Pages serves that branch
directly. Older version directories stay. Nothing in the workflow deletes them.

.. code-block:: text

   /index.html            redirects to docs/
   /.nojekyll
   /docs/index.html       version picker
   /docs/versions.css
   /docs/dev/             main tip, or the same tree as the tag on release
   /docs/latest/          copy of the highest stable vX.Y.Z
   /docs/vX.Y.Z/          one directory per tag

Sphinx reads the version from the installed package. setuptools-scm sets that
version from the git tag, so a tag ``v2.1.0`` shows ``AiToS 2.1.0`` in the
HTML title. A dev build shows a local version such as ``AiToS 2.0.3.dev8+g5054030``.
The workflow checks out with ``fetch-depth: 0`` so the tags are present.
A stable tag build fails when the package version does not match the tag
without its leading ``v``.

``scripts/build_docs_site.py`` writes the version picker. Its page assets are
``docs/_site/``, outside the Sphinx source directory, so the HTML build leaves
them alone. ``docs/latest`` is a copy of the highest stable ``vX.Y.Z``
directory. With no stable tag, that directory is absent and the picker says
"No releases yet."

GitHub Pages must use Deploy from a branch (not GitHub Actions). The
workflow only pushes ``gh-pages``; it does not call ``deploy-pages``. Serving
from the branch avoids a Pages bug where two Actions deploys for the same
source commit (a merge to ``main``, then a release of that commit) leave the
site on the first artifact.

- Settings, Pages, Build and deployment, Source: Deploy from a branch.
- Branch: ``gh-pages`` / ``/`` (root).

Tags created before this workflow do not contain ``docs/conf.py``. The first
``docs/vX.Y.Z`` and ``docs/latest`` appear with the next release. Until then
the index shows only ``dev``.

Add a page
----------

You add a ``.rst`` file under ``docs/aitos/``, then list it in the matching
toctree in :doc:`/index`. A page that stays out of every toctree starts with
``:orphan:``, or Sphinx warns that the document is not included.

You keep each line at 180 characters. doc8 checks that. See :doc:`linting`.
You rebuild with ``uv run poe docs`` and read the warnings before you commit.
``SPHINXOPTS="-W --keep-going"`` matches the workflow.

Cross-references use ``:doc:`` and ``:ref:``. A link to a file in the
repository uses ``:repo:``, which points at ``github.com/orbingol/aitos`` on
``main``. Code samples use ``.. code-block::`` and include no ``$`` prompt.

Docstrings
----------

Ruff ``D`` requires a Google docstring on every module, class, and public
function under ``src/aitos/``. Napoleon renders them (``napoleon_google_docstring``
is on, and NumPy style is off). Autodoc lists members in source order, puts
type hints in the description, shows inheritance, and hides ``model_config``.

You write one summary line, then a few lines on how the module fits the
request flow. You use ``Args``, ``Returns``, ``Raises``, ``Yields``, and
``Attributes`` where they help. ``Attributes`` belongs on Pydantic, SQLAlchemy,
and settings classes. Types come from the annotations, so you do not repeat
them in the text. You document ``__init__`` arguments on the class. Ruff
ignores ``D107`` for that reason.

The docstring does not change runtime behavior. ``generated.py`` stays
excluded. Route docstrings also stay out of ``/api/openapi.json``, because
FastAPI's schema URL is unset. The first line of a Typer command docstring is
the help text ``sphinxcontrib-typer`` renders on the CLI pages, so you keep
that line short.

You follow this shape:

.. code-block:: python

   """Extract plain text from resumes and job descriptions.

   Tika is tried first when ``mode`` is ``auto``. The local reader (pypdf and mammoth)
   is the fallback.
   """


   class ExtractorService:
       """Turn an uploaded file into plain text.

       Args:
           tika: Gateway for Apache Tika. ``None`` disables Tika.
           mode: ``auto``, ``tika``, or ``local``.

       Example:
           >>> text = await ExtractorService(tika, mode="local").extract(Path("cv.docx"))
       """

       async def extract(self, path: Path) -> str:
           """Return the text of ``path``.

           Args:
               path: A ``.pdf``, ``.docx``, or ``.txt`` file.

           Returns:
               The extracted text, stripped.

           Raises:
               ExtractionError: The file is empty after extraction.
           """

``tests/`` and ``src/aitos/migrations/`` ignore ``D``. The API reference pages are the
place those docstrings are collected. Swagger UI remains the view of the HTTP
contract. See :doc:`api-contract`.

.. seealso::

   :doc:`linting`
      doc8 and the ruff ``D`` selection.

   :doc:`uv-and-poe`
      The ``docs`` and ``docs-serve`` tasks.
