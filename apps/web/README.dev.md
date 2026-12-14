# AiToS Frontend - Development

SvelteKit routes for the resume analysis UI.
How to run, configure, test, and update npm packages is in [README.md](README.md).

Each page loads its own data in a client-side `+page.ts` `load` function.
A mutation calls `invalidate` with that resource's key.

## App shell

`src/routes/+layout.svelte` renders the sidebar, the page footer, the light and dark toggle, and the toaster.
The palette control sits at the bottom of the sidebar.
The choice is stored in the browser.
`src/routes/+layout.ts` sets `ssr = false`.
There is no `+page.server.ts` and no SvelteKit server route.
FastAPI is the only backend.

## Routes

- **`/`** — counts, recent reports, and quick actions.
  `+page.ts` loads the counts and the recent reports.
- **`/manage`** — hub for CV, job description, and AI model management.
- **`/manage/cv`** — upload a PDF or DOCX, search the list, and delete a resume.
  `+page.ts` loads the CV list.
  The invalidate key is `app:cvs`.
- **`/manage/cv/[id]`** — read the extracted text and edit it.
  `+page.ts` loads that one CV.
- **`/manage/job-description`** — create a job description from a title and text, search the list, and delete one.
  `+page.ts` loads the job description list.
  The invalidate key is `app:jds`.
- **`/manage/job-description/[id]`** — view and edit one job description.
  `+page.ts` loads that one job description.
- **`/analyze`** — choose a resume, a job description, and an installed Ollama model, then run the analysis.
  On success the app goes to `/reports/[id]`.
  `+page.ts` loads the CV list, the job description list, and the installed models.
- **`/reports`** — search, filter, and sort the report table.
  `+page.ts` loads the reports.
  The invalidate key is `app:reports`.
- **`/reports/[id]`** — score, human and JSON report tabs, the resume, and the job description.
  It can re-run that analysis or delete the report.
  `+page.ts` loads that one report.
- **`/manage/ai-model`** — models installed in Ollama and the recommended set.
  Pull a model, with polling that can be cancelled, or delete one.
  `+page.ts` loads the installed and recommended models.
  The invalidate key is `app:models`.
- **`/usage`** — how to upload a resume, add a job, install a model, and run an analysis.
  The page is static. It does not load data.

## Shared components

- **AppSidebar** — navigation from `src/lib/nav.ts`, and the palette control.
- **AppFooter** — the line at the bottom of each page, including
  `import.meta.env.VITE_APP_VERSION` (git tag via Compose/CI).
- **PaletteSelect** — the base color choice.
- **ScoreBadge** — label for a score.
- **ScoreRing** — score shown as a ring.
- **ConfirmDialog** — confirmation before a destructive action. Do not call `confirm()`.
- **EmptyState** — empty list.
- **PageHeader** — title, description, and actions.

A score of 80 or above is excellent.
A score of 60 or above is good.
A score of 40 or above is fair.
A score below 40 is poor.

## Invalidate keys

- `app:cvs`
- `app:jds`
- `app:reports`
- `app:models`
