# AiToS Frontend

React 18 web interface for resume analysis, built with Vite and Tailwind CSS.
The axios client in `src/services/api.js` talks to the backend under `/api`. JSON stays camelCase.
Screens and components are in [README.dev.md](README.dev.md).

## Layout

- `src/App.jsx` — current view and the lists of CVs, job descriptions, and reports
- `src/components/` — one screen per file. See [README.dev.md](README.dev.md)
- `src/services/api.js` — axios client for CVs, job descriptions, reports, and Ollama
- `src/utils/textCleaner.js` — cleans model text before it is shown
- `docker/` — frontend image

## Run

From the repository root, with Docker Compose or opossum:

```bash
scripts/container.sh up --build frontend
```

The app is at <http://localhost:3001>.
Starting the frontend also starts the backend, because the UI waits until the backend healthcheck passes.
`src/` and `public/` are bind-mounted. `node_modules` comes from the `frontend_node_modules` volume.

## Configuration

Vite proxies `/api` to `BACKEND_URL`. The default is `http://localhost:3000`.
Compose sets `BACKEND_URL=http://backend:3000`.
`FRONTEND_PORT` selects the dev server port. The default is 3001.

## Tests

Vitest uses jsdom. Specs sit next to the code they cover.
The frontend image has to be built first.

```bash
scripts/container.sh run --rm frontend yarn test
scripts/container.sh run --rm frontend yarn test:coverage
```

The full stack, including frontend coverage, is `./run-tests.sh` from the repository root.

## Dependencies

`resolutions` in `package.json` pin transitive packages.
Update them inside the lint image, which is Node 24 and mounts the repository:

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint sh -c 'cd /app/frontend && corepack yarn up'
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint sh -c 'cd /app/frontend && corepack yarn install'
```

`yarn up` respects `resolutions`. Drop a resolution when `yarn why` shows the package is no longer in the tree.
Rebuild the frontend image after `yarn.lock` changes.
If the `frontend_node_modules` volume still holds the previous install, run `scripts/container.sh down -v` once and start again.
