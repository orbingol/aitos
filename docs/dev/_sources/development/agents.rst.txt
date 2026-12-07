Agent notes
===========

Rules for coding agents live in :repo:`AGENTS.md` at the repository root.
Read that file before changing this checkout with an agent. It covers the
stack, where the API, the CLI, and the frontend live, how commands run
through ``scripts/container.sh``, and the skills under ``.agents/skills/``.

Local notes
-----------

If ``AGENTS.local.md`` exists at the repository root, agents should also
read it. It holds personal or machine-local guidance: shortcuts, environment
quirks, and in-flight context. It is additive only. It must not override,
weaken, or contradict ``AGENTS.md``. If the two conflict, ``AGENTS.md`` wins.

The file is gitignored. Copy :repo:`AGENTS.local.md-example` and edit the copy:

.. code-block:: bash

   cp AGENTS.local.md-example AGENTS.local.md

If ``AGENTS.local.md`` is absent, continue without asking for one.
