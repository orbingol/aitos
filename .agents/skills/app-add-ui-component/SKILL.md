---
name: app-add-ui-component
description: >-
  Adds or updates shadcn-svelte components in the frontend.
  Use when a page needs a component that is not in apps/web/src/lib/components/ui/, or when updating those components.
---

# Add a UI component

From the repository root. Leave Node and npm off the host.

The `lint` image mounts the repository and is behind the `tools` profile.
The frontend container bind-mounts only `apps/web/src` and `apps/web/static`, so the CLI has to run in the lint image.

`apps/web/components.json` already sets the utils alias to `#lib/utils/index`.
Helpers live in `apps/web/src/lib/utils/` next to `index.ts` (`cn` and the `WithElementRef` types).
If the CLI would write `#lib/utils.js`, tell it to use `#lib/utils/index`.
New imports must use `#lib/utils/index` or `#lib/utils/index.js`.

## Add

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint sh -c 'cd /app/apps/web && npm ci && npx shadcn-svelte@1.8.2 add <name>'
```

Replace `<name>` with the component name.
The CLI version is pinned to shadcn-svelte 1.8.2.

## Afterwards

If `apps/web/package.json` changed, rebuild the frontend image (`app-start-dev-server`).
Run the type check and the linter.
The frontend image has to be built first.

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps frontend npm run check
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps frontend npm run lint
```

Keep local edits to generated files in `apps/web/src/lib/components/ui/` minimal, and note them.
A re-add overwrites those files.
