AiToS
=====

You start the app, run an analysis, and read how a request moves from the
browser to a model. AiToS is local-first, with optional cloud providers.
The command reference, the Python modules, and the development notes are
here too.

.. figure:: ../_static/aitos-ui.png
   :alt: The AiToS dashboard, with resume and job counts and a prompt to run the first analysis.
   :figwidth: 100%

   A quick look at the AiToS dashboard

.. toctree::
   :maxdepth: 2
   :caption: Introduction

   intro/getting-started
   intro/first-analysis
   intro/cli-quickstart

.. toctree::
   :maxdepth: 2
   :caption: Guide

   guide/how-it-works
   guide/providers
   guide/extraction
   guide/prompts-and-models
   guide/configuration
   guide/data-and-storage
   guide/rest-api

.. toctree::
   :maxdepth: 2
   :caption: Development

   development/uv-and-poe
   development/docker
   development/worktrees
   development/testing
   development/linting
   development/api-contract
   development/database
   development/docs
   development/agents
   development/release

.. toctree::
   :maxdepth: 2
   :caption: CLI reference

   cli/aitos
   cli/analyze
   cli/generate
   cli/setup
   cli/config
   cli/db
   cli/serve

.. toctree::
   :maxdepth: 2
   :caption: API reference

   reference/services
   reference/gateways
   reference/api
   reference/db
   reference/cli
   reference/core
