# AiToS Frontend - Development

React 18 screens for the resume analysis UI.
How to run, configure, test, and update the Yarn project is in [README.md](README.md).

## Components

`src/App.jsx` loads the CV, job description, and report lists and switches the visible screen.

- **Navigation** (`Navigation.jsx`) — top bar with Dashboard, CVs, Job Descriptions, Reports, AI Models, and New Analysis.
  On a narrow screen the links collapse into a menu.
- **Dashboard** (`Dashboard.jsx`) — counts of CVs, job descriptions, and reports, a success rate for reports scoring above 70, and the five most recent reports.
  Each card opens the matching screen.
- **CVManager** (`CVManager.jsx`) — upload a PDF or DOCX, search the list, read the extracted text, edit that text, and delete a resume.
- **JDManager** (`JDManager.jsx`) — create a job description from a title and text, search the list, edit it, and delete it.
- **AnalysisManager** (`AnalysisManager.jsx`) — choose a resume, a job description, and an installed Ollama model, then run the analysis and show the result.
- **ReportsManager** (`ReportsManager.jsx`) — search, filter by model, and sort reports.
  An open report shows the scores and the write-up beside the resume and the job description.
  It can re-run that analysis or delete the report.
- **ModelManager** (`ModelManager.jsx`) — lists models installed in Ollama and the recommended set, and can pull a model by name or delete one.
