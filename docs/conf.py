# SPDX-License-Identifier: BSD-3-Clause
"""Sphinx configuration for the AiToS user guide and API reference."""

from __future__ import annotations

import os
import sys
from datetime import date
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as pkg_version
from pathlib import Path

# -- Path setup --------------------------------------------------------------
# Source RST lives in docs/aitos/; conf.py lives in docs/.
DOCS_DIR = Path(__file__).resolve().parent
REPO_ROOT = DOCS_DIR.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

# -- Project information -----------------------------------------------------
project = "AiToS"
author = "Onur R. Bingol"
copyright = f"{date.today().year}. {author}"

try:
    release = pkg_version("aitos")
except PackageNotFoundError:
    release = "0.0.0.dev0"
version = ".".join(release.split(".")[:2])

# -- General configuration ---------------------------------------------------
extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.duration",
    "sphinx.ext.extlinks",
    "sphinx.ext.intersphinx",
    "sphinx.ext.napoleon",
    "sphinx.ext.todo",
    "sphinx_copybutton",
    "sphinxcontrib.typer",
]

templates_path = ["_templates"]
exclude_patterns = [
    "_build",
    "Thumbs.db",
    ".DS_Store",
]

source_suffix = {
    ".rst": "restructuredtext",
}
root_doc = "index"
language = "en"

# Prefer ``literal`` for unmatched single backticks in prose.
default_role = "literal"

# Warn about all references (useful while editing; keep False for quiet CI).
nitpicky = False

# -- Options for autodoc and napoleon ----------------------------------------
napoleon_google_docstring = True
napoleon_numpy_docstring = False
autodoc_typehints = "description"
autodoc_member_order = "bysource"
autodoc_default_options = {
    "members": True,
    "show-inheritance": True,
    "exclude-members": "model_config",
}

# -- Options for todo extension ----------------------------------------------
todo_include_todos = False
todo_emit_warnings = False

# -- Options for extlinks ----------------------------------------------------
# Short links: :repo:`README.md`
extlinks = {
    "repo": ("https://github.com/orbingol/aitos/blob/main/%s", "%s"),
}

# -- Options for intersphinx -------------------------------------------------
intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
    "sphinx": ("https://www.sphinx-doc.org/en/master", None),
    "sqlalchemy": ("https://docs.sqlalchemy.org/en/20/", None),
    "pydantic": ("https://pydantic.dev/docs/validation/latest/", None),
}

# -- Options for sphinx_copybutton -------------------------------------------
copybutton_prompt_text = r"\$ |>>> |\.\.\. "
copybutton_prompt_is_regexp = True
copybutton_line_continuation_character = "\\"

# -- Options for HTML output -------------------------------------------------
# Override with ``make html SPHINX_THEME=alabaster`` (theme package must be installed).
html_theme = os.environ.get("SPHINX_THEME", "furo")
html_title = f"AiToS {release}"
html_short_title = "AiToS"
html_static_path = ["_static"]

html_theme_options: dict = {}
if html_theme == "furo":
    html_theme_options = {
        "sidebar_hide_name": False,
        "top_of_page_button": "edit",
        "source_repository": "https://github.com/orbingol/aitos",
        "source_branch": "main",
        "source_directory": "docs/aitos/",
    }

html_copy_source = True
html_show_sourcelink = True
html_show_sphinx = True
html_show_copyright = True

# -- Options for LaTeX output ------------------------------------------------
latex_elements: dict[str, str] = {}
latex_documents = [
    (root_doc, "aitos.tex", "AiToS Documentation", author, "manual"),
]

# -- Options for manual page output ------------------------------------------
man_pages = [
    (root_doc, "aitos", "AiToS Documentation", [author], 1),
]

# -- Options for Texinfo output ----------------------------------------------
texinfo_documents = [
    (
        root_doc,
        "aitos",
        "AiToS Documentation",
        author,
        "AiToS",
        "Resume analysis with local models.",
        "Miscellaneous",
    ),
]

# -- Options for Epub output -------------------------------------------------
epub_title = project
epub_exclude_files = ["search.html"]
