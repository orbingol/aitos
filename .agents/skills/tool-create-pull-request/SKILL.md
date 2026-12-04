---
name: tool-create-pull-request
description: >-
  Creates a draft GitHub pull request for the current branch.
  Use when the user asks to create a pull request, open a PR, or open a draft PR.
  Do not open a pull request unless the user asks. Do not merge.
---

# Create a pull request

From the repository root. Open a pull request only when the user asks. Use `gh` for GitHub. Leave the merge to the user. Never merge a pull request.

## Branch

Work on a branch. Do not push to the default branch.

Compare `git rev-parse --abbrev-ref HEAD` with `git symbolic-ref --short refs/remotes/origin/HEAD` (the name after `origin/`).
If `origin/HEAD` is missing, ask which branch is the default.
If the checkout is the default branch, stop and ask whether the agent should create the branch or the user will.
After a branch is created, verify it with `git rev-parse --abbrev-ref HEAD` and `git status -sb`.

If `gh pr view` already shows a pull request for this branch, stop and return that URL.

## Inspect

Run these in parallel:

```bash
git status
git diff
git diff --cached
git log --format='%h %s' origin/HEAD..HEAD
git rev-parse --abbrev-ref --symbolic-full-name @{u}
```

Read every commit that will be in the pull request, not only the latest. Do not open a pull request that includes uncommitted work the user did not ask to include. Warn and stop if the branch has no commits ahead of the default branch.

## Body

Always create a draft PR. Start with 1-2 short sentences describing the purpose of the PR. Then add a summary section. In the summary section list the changes briefly. If the reviewer needs to check something specific, optionally mention these in the Reviewer Notes section. Reviewer Notes section is always optional.

```markdown
One or two short sentences on why this pull request exists.

## Summary

- Brief change.
- Brief change.

## Reviewer Notes

- Only when the reviewer needs to check something specific.
```

Omit `## Reviewer Notes` when there is nothing specific to check.

## Create

Push the feature branch, then open the draft:

```bash
git push -u origin HEAD

gh pr create --draft --title "the pr title" --body "$(cat <<'EOF'
Purpose sentences here.

## Summary

- Change here.

EOF
)"
```

The title is one short imperative sentence.

## Report

Return the pull request URL. Do not merge.
