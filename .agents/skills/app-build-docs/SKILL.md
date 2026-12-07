---
name: app-build-docs
description: >-
  Builds the Sphinx guide through the V11 container command, serves it with the docs service
  on port 3002, and covers production /docs/, adding a page, and the Google docstring rules.
  Use when building the docs, serving them, adding a page under docs/aitos/, or writing a docstring.
---

# Documentation

From the repository root. Leave uv, Sphinx, and Python off the host.
Agents run the container commands below.
People working from source may use `uv run poe`; see `docs/aitos/development/uv-and-poe.rst`.

## Build

V11 builds the HTML in `ghcr.io/astral-sh/uv:python3.14-bookworm`. That tag ships `make`.
`SPHINXOPTS=-W --keep-going` matches `.github/workflows/build-docs.yml`.
The container runs `uv sync --frozen --all-extras`, then `uv run poe docs` (`make clean html` in `docs/`).

```bash
container run --rm -v "$PWD:/src" -w /src \
  -e UV_PROJECT_ENVIRONMENT=/tmp/venv \
  -e SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 \
  -e SPHINXOPTS="-W --keep-going" \
  ghcr.io/astral-sh/uv:python3.14-bookworm \
  sh -c 'uv sync --frozen --all-extras && uv run poe docs'
```

HTML is written to `docs/_build/html`. That directory is gitignored. Do not commit it.

## Serve

The dev `docs` service is part of the dev set, so the command keeps the dev `COMPOSE_FILE`.
The image is `aitos-docs:dev`. It publishes port 3002 and reloads when `docs/` or `src/` changes.
Output goes to the `docs_build` volume, not to `docs/_build` on the host.

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh up docs
```

Open <http://localhost:3002>. Starting the whole dev stack starts `docs` as well (`app-start-dev-server`).

Production builds `aitos-docs:runtime`. nginx serves the guide on the frontend port.
<http://localhost:8080/docs> returns 301. The guide is <http://localhost:8080/docs/>.
No other port is published.

```bash
COMPOSE_FILE=docker-compose.yml scripts/container.sh up --build
```

After a docs-dependency change, rebuild the dev image:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh build docs
```

People working from source may run `uv run poe docs-serve`. Agents serve the guide with the Compose service.
Both default to port 3002, so run only one.

## Add a page

Add a `.rst` file under `docs/aitos/`, then list it in the matching toctree in `docs/aitos/index.rst`.
A page left out of every toctree starts with `:orphan:`.
Keep each line at 180 characters. doc8 checks that (`app-run-linter`).
Use `:doc:` and `:ref:` for cross-references. Use `:repo:` for a file in this repository.
Code samples use `.. code-block::` and include no `$` prompt.
Rebuild with the V11 command and read the warnings before you finish.

## Docstrings

Google style, enforced by ruff `D`. `D107` is ignored because `__init__` arguments live on the class docstring.
Every module, class, and public function in `src/aitos/` needs a docstring.
`src/aitos/api/schemas/generated.py` stays excluded. `tests/` and `src/aitos/migrations/` ignore `D`.

Write one summary line, then a few lines on how the module fits the request flow.
Use `Args`, `Returns`, `Raises`, `Yields`, and `Attributes` where they help.
`Attributes` belongs on Pydantic, SQLAlchemy, and settings classes.
Types come from the annotations, so do not repeat them.
Document `__init__` arguments on the class docstring, not on `__init__`.
Do not change behavior, signatures, or imports.
The first line of a Typer command docstring is the help text, so keep that line short.

```python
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
```
