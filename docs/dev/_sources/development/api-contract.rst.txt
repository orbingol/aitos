API contract
============

You edit ``contracts/openapi.yaml``, then regenerate the Python models and the
TypeScript types. ``uv run poe generate-models`` is the source form of the Python
step. Agents run ``datamodel-codegen`` in the dev backend container. You do
not edit ``src/aitos/api/schemas/generated.py`` by hand.

The contract
------------

``contracts/openapi.yaml`` is OpenAPI 3.2.0. Swagger UI is served from that file.
FastAPI's own schema is off (``openapi_url=None`` in ``src/aitos/app.py``), so
a route docstring does not change ``/api/openapi.json``.

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - URL
     - What it serves
   * - ``/api/docs``
     - Swagger UI
   * - ``/api/openapi.yaml``
     - The contract, unchanged
   * - ``/api/openapi.json``
     - The same document as JSON, with ``info.version`` set from the package
   * - ``/``
     - Redirects to ``/api/docs``

On the dev stack those paths are on port 3000, and Vite on port 3001 proxies
``/api``. Production serves them on port 8080. ``servers`` stays a relative
``/``, so the same file works on both ports.

You stay inside what Swagger UI renders: ``info.summary``, and tags that carry
``summary`` and ``description``. Keep the document free of a path-level
``query`` key, ``in: querystring``, ``itemSchema``, ``$self``,
``additionalOperations``, and tag ``parent`` / ``kind``.

JSON field names stay camelCase. The Python generator writes snake_case fields
with aliases, so a response can use either name.

Python models
-------------

.. code-block:: bash

   uv run poe generate-models

That runs ``datamodel-codegen``. The flags live in
``[tool.datamodel-codegen]`` in ``pyproject.toml``: input ``contracts/openapi.yaml``,
output ``src/aitos/api/schemas/generated.py``, Pydantic v2, ``snake-case-field``,
``target-python-version`` ``3.12``, and base class
``aitos.api.schemas.base.APIModel``.

The dev backend container bind-mounts ``contracts/openapi.yaml`` and ``src/``, so the
generated file lands in the checkout. The runtime image does not install the
``dev`` group, and datamodel-code-generator lives there.

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh run --rm backend \
     uv run datamodel-codegen

.. important::

   Commit the generated module with the contract change. A hand edit is lost
   the next time the generator runs. Ruff excludes the file. The docstring
   rules in :doc:`docs` do not apply to it.

TypeScript types
----------------

There is no poe task for the frontend types. The frontend container does not
mount the repository root, so you run ``npm run gen:api`` in the lint image,
which does.

.. code-block:: bash

   COMPOSE_PROFILES=tools scripts/container.sh run --rm lint \
     sh -c 'cd /app/apps/web && npm ci && npm run gen:api'

``npm run gen:api`` runs ``apps/web/scripts/gen-api.mjs``. That script calls
``npx --yes openapi-typescript@7.13.0`` and writes
``apps/web/src/lib/api/schema.d.ts``. OpenAPI 3.2.0 is accepted directly. If
that version is rejected, the script retries from a temporary 3.1.0 copy and
says so on stderr.

You commit ``schema.d.ts`` with the contract change. The dev frontend
bind-mounts ``apps/web/src``, so the new types are visible without an image
rebuild. You then type-check. The frontend image has to exist already.

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh run --rm --no-deps frontend npm run check

Checks
------

``tests/unit/test_openapi_spec.py`` validates the file as OpenAPI 3.2 and
rejects the constructs above. ``tests/unit/test_openapi_contract.py`` compares
paths, methods, and status codes, then property names, required lists, and
types on component schemas. It skips ``CVUploadRequest`` in that loop and
checks the upload body on its own (``file`` is required and binary). Version,
tags, and descriptions stay out of the comparison. FastAPI emits OpenAPI
3.1.0. That difference is expected.

.. code-block:: bash

   uv run poe test

The source command above runs the whole unit suite, including those two files.
To run only the contract tests in the container:

.. code-block:: bash

   COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
     scripts/container.sh run --rm --no-deps \
     -e AITOS_SKIP_TIKA_WAIT=1 \
     backend uv run pytest \
     tests/unit/test_openapi_spec.py \
     tests/unit/test_openapi_contract.py

.. seealso::

   :doc:`testing`
      The unit-test command this check is part of.

   :doc:`linting`
      Why the generated module is excluded from ruff.
