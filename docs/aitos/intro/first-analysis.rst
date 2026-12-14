Your first run
==============

You upload a resume, add a job description, and read the score.
The default model stays on this machine. A cloud model asks before the
resume is sent. Reanalyze runs that pair again and replaces the report.
See :doc:`../guide/providers`.

Open <http://localhost:8080> after the stack from :doc:`getting-started` is up
and a model is pulled. The screens are the same whether you started with
``docker compose`` or with ``uv run poe up --prod``.

The path through the sidebar is short:

1. **Manage CV / Resume** — upload a resume.
2. **Manage JD** — add the role.
3. **New Analysis** — pick the resume, the role, and a model.
4. **Report** — read the score and the write-up.
5. **Reanalyze** — run the same pair again.

Upload a CV
-----------

Open **Manage CV / Resume** (<http://localhost:8080/manage/cv>). Under **Upload CV**,
choose a PDF or Word file. The file picker accepts ``.pdf``, ``.docx``, and
``.doc``.

AiToS stores the file, extracts the text, and adds a row that keeps the
original filename. A toast says the upload finished. Open that row. The page
title is the filename, and the body is the text scoring uses.

Read it. If a heading was split or a line was lost, choose **Edit**, change
**CV text**, and choose **Save**. Later analyses use the saved text.

An empty extraction fails the upload. Scanned pages with no text layer often
do that. :doc:`../guide/extraction` describes which reader runs.

Add a job description
---------------------

Open **Manage JD** (<http://localhost:8080/manage/job-description>) and choose **Create New JD**.
The dialog asks for **Job title** and **Job description**. Paste the full
role, then choose **Create JD**.

Both fields are required. The title is what you pick later in the analysis
list. The body is sent to the model with the resume. Open the new row if you
want to correct the title or the text. **Save** keeps the edit.

Analyze
-------

Open **New Analysis** (<http://localhost:8080/analyze>).

Select one resume, one job description, and one installed model. The model
list is whatever Ollama has pulled. After the default setup that is
``gemma4:31b``. **Start Analysis** stays disabled until all three are chosen.

.. important::

   The page says **No models are available** when Ollama has nothing
   installed. Pull one with the ``ollama-init`` step in
   :doc:`getting-started`, or install a tag under **Manage AI Models**
   (<http://localhost:8080/manage/ai-model>). See :doc:`../guide/prompts-and-models`.

Choose **Start Analysis**. The button reads **Analyzing** while the model
runs. A large model can take several minutes. Stay on the page. When the run
finishes, the browser opens the new report.

Read the report
---------------

The report page shows a ring with the model's ``overall_score`` and a word for
that number:

- 80 and above is **Excellent**
- 60 and above, below 80, is **Good**
- 40 and above, below 60, is **Fair**
- below 40 is **Poor**

The header names the model, the resume filename, and the job title. Two tabs
follow.

**Human report** is the written analysis: parsing clarity, keyword and skills
match, formatting risks, improvement suggestions, and questions you could ask
the company. If the model returns no narrative, the tab says so.

**JSON report** is the object the model returned. It includes:

- ``parsing_clarity_score``
- ``keyword_match_score``
- ``formatting_safety_score``
- ``overall_score``
- ``weighted_overall_score``
- ``top_missing_keywords``
- ``technical_questions``
- ``cultural_questions``
- ``summary``

The ring and the reports list use ``overall_score``. The weighted score is
in the JSON, and it is not the number on the ring:

``0.4 * keyword_match_score + 0.3 * parsing_clarity_score + 0.3 * formatting_safety_score``

Below the tabs, **Resume** and **Job description** show the text that was
scored.

.. note::

   The scores are this model's reading of the two texts. Review anything you
   plan to send to an employer. AiToS is a way to explore that reading. It is
   not career advice.

**Analysis Reports** (<http://localhost:8080/reports>) lists every saved run
with the resume filename, job title, model, score, and date. Search, filter
by model, and sort by date, score, or model. Open a row to return to that
report. The address stays valid if you reload it.

The dashboard counts resumes, job descriptions, and reports. Its success rate
is the share of reports whose score is above 70, which is a different cutoff
from the words on the ring.

Reanalyze
---------

On the report, **Reanalyze** runs the analysis again with the same model. The
button does not ask you to pick another model. The request uses the resume
text and the job text as they are now, so an edit you saved on the CV or the
job description is included. The same report is updated: the ring, the human
report, and the JSON report change in place.

**New Analysis** with the same pair creates a second report and leaves the
first one as it was.

**Delete report** asks you to confirm, then removes that report and returns
you to the list. The resume and the job description stay.

.. seealso::

   How the browser reaches the model: :doc:`../guide/how-it-works`.
   Where the report is stored: :doc:`../guide/data-and-storage`.
