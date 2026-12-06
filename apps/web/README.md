# AiToS Frontend

SvelteKit 3 (Svelte 5) web interface for resume analysis.
TypeScript ~6.0.3, Vite 8, Tailwind 4, and shadcn-svelte 1.8.2 (vega style, neutral base color, lucide icons).
Built as a static single-page app.
The typed `fetch` client in `src/lib/api/` talks to the backend under `/api`.
JSON stays camelCase.
Routes and shared components are in [README.dev.md](README.dev.md).

## Layout

- `src/routes/` — pages. `src/routes/+layout.ts` sets `ssr = false` and `prerender = false`
- `src/lib/api/` — typed client, including generated `schema.d.ts`
- `src/lib/components/ui/` — shadcn-svelte components, added with the CLI
- `src/lib/components/` — shared app components
- `src/lib/utils/` — helpers. `index.ts` exports `cn` and the `WithElementRef` types
- `e2e/` — Playwright specs
- `docker/Dockerfile.web` — web image, in the repository `docker/` directory. nginx config is `docker/nginx/nginx.conf`
- `vite.config.ts` — adapter, dev server, and Vitest

SvelteKit 3 does not use `svelte.config.js`.
That file is an error.
The adapter fallback is `index.html`.
`#lib` points at `src/lib` through the `imports` field in `package.json`.

## Run

From the repository root, with Docker Compose or opossum:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh up --build frontend
```

The dev app is at <http://localhost:3001>.
Starting the frontend also starts the backend, because the UI waits until the backend healthcheck passes.
The frontend service has its own healthcheck on port 3001.
`src/` and `static/` are bind-mounted.
`node_modules` comes from the `web_node_modules` volume.
Dev and build use `node:26-slim`.

Production is the `docker-compose.yml` base.
nginx (`nginxinc/nginx-unprivileged:1.31-alpine`) serves the UI and proxies `/api` (including `/api/docs`) on port 8080.

```bash
COMPOSE_FILE=docker-compose.yml scripts/container.sh up --build
```

The production UI is at <http://localhost:8080>. No other port is published.
Docker Compose and opossum both honor `COMPOSE_FILE`.
`scripts/container.sh` takes the subcommand first, so do not pass `-f` to the script.

## Configuration

Vite proxies `/api` to `BACKEND_URL`.
The default is `http://localhost:3000`.
Compose sets `BACKEND_URL=http://backend:3000`.
`FRONTEND_PORT` selects the dev server port.
The default is 3001.
The dev set publishes `3001:3001` and does not set `FRONTEND_PORT`.
`VITE_USE_POLLING=true` makes Vite poll for file changes when the runtime does not send file events.
Compose passes `VITE_USE_POLLING` through.

The nginx runtime image also reads `BACKEND_URL` and proxies `/api` to it.

## Tests

Vitest uses jsdom.
Specs sit next to the code they cover.
The frontend image has to be built first.

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps frontend npm run test
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps frontend npm run test:coverage
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps frontend npm run check
```

`--no-deps` avoids starting the backend chain.
`test:coverage` requires 80% lines and 70% branches on `src/lib` and `src/routes`.
It excludes `src/lib/components/ui` and `src/lib/api/schema.d.ts`.
The HTML report is written to `coverage/`.
`scripts/run-tests.sh` copies that directory to `artifacts/frontend`.

`npm run check` runs `svelte-kit sync` and `svelte-check`.

Playwright runs in the `e2e` service against the mock-Ollama stack.
That service writes `e2e/fixtures/resume.pdf` with `e2e/fixtures/generate.mjs` before the tests load.
`scripts/run-tests.sh` runs that suite with the unit tests.
Traces and screenshots from a failed run are in `artifacts/e2e`.
The Playwright image tag matches `@playwright/test` (`mcr.microsoft.com/playwright:v1.65.2-noble`).

## Dependencies

Update packages inside the lint image.
That image is Node 26 and mounts the repository.
The service is behind the `tools` profile.

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint sh -c 'cd /app/apps/web && npm outdated'
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint sh -c 'cd /app/apps/web && npm update'
```

Use an npm `overrides` entry only when a security fix requires a version the tree does not already pull.
Remove that override once `npm ls <pkg>` shows it is no longer needed.
Rebuild the frontend image after `package-lock.json` changes.
If the frontend still runs an old install after a lockfile change, run this and start again.
That removes the `web_node_modules` volume.

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh down -v
```

After `openapi.yaml` at the repository root changes, regenerate the client types.
The frontend container does not mount the repository root, so this runs in the lint image:

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint sh -c 'cd /app/apps/web && npm ci && npm run gen:api'
```

`gen:api` runs `npx --yes openapi-typescript@7.13.0`.
It is not a devDependency.
OpenAPI 3.2.0 is accepted directly.
The output is `src/lib/api/schema.d.ts`.

Add a shadcn-svelte component with the CLI.
See `app-add-ui-component`.

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint sh -c 'cd /app/apps/web && npm ci && npx shadcn-svelte@1.8.2 add <name>'
```

`components.json` sets the utils alias to `#lib/utils/index`.
If the CLI would write `#lib/utils.js`, tell it to use `#lib/utils/index`.
New imports must use `#lib/utils/index` or `#lib/utils/index.js`.

TypeScript stays on 6.x until SvelteKit, `svelte-check`, and `typescript-eslint` accept 7.
Keep the Playwright image tag equal to `@playwright/test`.
