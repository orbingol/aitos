---
name: tool-dependency-check
description: >-
  Checks that the host has git, the GitHub CLI, and a container runtime (docker compose or opossum) for the skills in this repo.
  Use when checking host dependencies, before running skills, or when a skill fails because a command is missing.
  Does not install software. Suggests how to install what is missing.
---

# Check host dependencies

From the repository root. Do not install anything. Report each tool as present or missing, and give an install suggestion only for what is missing.

Node, npm, uv, pre-commit, and Python stay off the host. The skills run those inside containers. Do not suggest installing them.

## Check

```bash
command -v git
command -v gh
gh auth status
command -v docker && docker compose version
command -v opossum
```

A missing `command -v` or a failing `docker compose version` means that tool is absent. `gh auth status` fails when the CLI is installed but not logged in.

`AITOS_COMPOSE_RUNTIME`, when set, names the runtime the skills will use. When unset, `scripts/container.sh` uses `docker compose` if it runs, otherwise opossum.

## Required

- `git` 2.31 or later — `tool-commit-changes` and `tool-manage-worktrees`.
  `scripts/worktree.sh` and `scripts/lib/worktree-env.sh` use `git rev-parse --path-format`, which landed in 2.31.
  Install from [git-scm.com/downloads](https://git-scm.com/downloads). On macOS, Xcode Command Line Tools (`xcode-select --install`).
- `gh` — `tool-bump-versions` and pull requests. Install from [cli.github.com](https://cli.github.com/). On macOS, `brew install gh`, then `gh auth login`.
- `docker compose` or `opossum` — the `app-*` skills and `tool-bump-versions`. One of the two is enough.
  Docker: [docs.docker.com/get-docker](https://docs.docker.com/get-docker/). opossum: [suruseas.github.io/opossum](https://suruseas.github.io/opossum/).

`gh` without `gh auth status` succeeding cannot call `gh api`. Suggest `gh auth login`. Do not run it.

If `AITOS_COMPOSE_RUNTIME` is set and that runtime is missing, say so even when the other runtime is present.

opossum alone is enough for the skills that call `scripts/container.sh`.
`app-run-linter`'s actionlint check needs Docker or Apple `container`,
because it is a one-off image rather than a Compose service.

## Report

List present tools, then missing tools with the suggestion above. Say which skills cannot run until the missing tool is installed.
