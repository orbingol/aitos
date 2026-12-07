#!/usr/bin/env python3
"""Build the version index for the published documentation site.

``publish-docs`` places one Sphinx build in ``<site>/docs/<slot>`` on the
``gh-pages`` branch. This script copies the newest stable tag to
``docs/latest``, renders the version picker from ``docs/_site``, and writes
the root redirect. Running it again leaves byte-identical files in place.
"""

from __future__ import annotations

import html
import re
import shutil
import string
import sys
from pathlib import Path

# Tag directories published under docs/. Stable tags are the ones latest copies.
_VERSION = re.compile(r"^v(\d+)\.(\d+)\.(\d+)([0-9A-Za-z.+-]*)$")
_STABLE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")

_ASSETS = Path(__file__).resolve().parents[1] / "docs" / "_site"


def version_names(docs_dir: Path) -> list[str]:
    """Return version directories, newest first.

    A stable tag sorts ahead of prereleases that share its numeric triple.
    Other prereleases of that triple sort by suffix, descending.

    Args:
        docs_dir: The ``docs`` directory inside the site tree.

    Returns:
        Directory names that match a version tag. Missing directories yield
        an empty list.
    """
    if not docs_dir.is_dir():
        return []
    names = [entry.name for entry in docs_dir.iterdir() if entry.is_dir() and _VERSION.fullmatch(entry.name)]
    names.sort(key=_version_sort_key)
    return names


def highest_stable(names: list[str]) -> str | None:
    """Return the newest stable tag in ``names``.

    Args:
        names: Version directory names, newest first.

    Returns:
        The first stable tag, or ``None`` when every name is a prerelease.
    """
    for name in names:
        if _STABLE.fullmatch(name):
            return name
    return None


def sync_latest(docs_dir: Path, stable: str | None) -> None:
    """Point ``docs/latest`` at the newest stable directory.

    An existing ``latest`` tree is left untouched when its files already
    match. With no stable tag, ``latest`` is removed.

    Args:
        docs_dir: The ``docs`` directory inside the site tree.
        stable: Newest stable tag, or ``None``.
    """
    latest = docs_dir / "latest"
    if stable is None:
        _remove(latest)
        return
    source = docs_dir / stable
    if _same_tree(source, latest):
        return
    _remove(latest)
    shutil.copytree(source, latest)


def build_site(site_dir: Path) -> None:
    """Refresh ``latest`` and write the picker pages under ``site_dir``.

    Args:
        site_dir: Directory that holds the ``gh-pages`` tree. ``docs/`` is
            created when this is the first publish.

    Raises:
        FileNotFoundError: ``site_dir`` is not a directory, or a page asset
            under ``docs/_site`` is missing.
    """
    if not site_dir.is_dir():
        raise FileNotFoundError(f"site directory does not exist: {site_dir}")
    docs_dir = site_dir / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    names = version_names(docs_dir)
    stable = highest_stable(names)
    sync_latest(docs_dir, stable)
    _write_if_changed(docs_dir / "versions.css", _read_asset("versions.css"))
    page = string.Template(_read_asset("index.html")).substitute(
        latest_button=_latest_button(stable),
        dev_button=_dev_button(),
        version_list=_version_list(names, stable),
        latest_tag=_latest_tag(stable),
    )
    _write_if_changed(docs_dir / "index.html", page)
    _write_if_changed(site_dir / "index.html", _read_asset("redirect.html"))
    nojekyll = site_dir / ".nojekyll"
    if not nojekyll.is_file() or nojekyll.read_bytes() != b"":
        nojekyll.write_bytes(b"")


def main(argv: list[str] | None = None) -> None:
    """Build the site described by the command line.

    Args:
        argv: Arguments after the program name. ``None`` reads ``sys.argv``.

    Raises:
        SystemExit: The usage is wrong, or the site directory is missing.
    """
    arguments = sys.argv[1:] if argv is None else argv
    if len(arguments) != 1:
        print(
            "usage: python3 scripts/build_docs_site.py <site_dir>",
            file=sys.stderr,
        )
        raise SystemExit(2)
    try:
        build_site(Path(arguments[0]))
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(1) from exc


def _version_sort_key(name: str) -> tuple[int, int, int, int, tuple[int, ...]]:
    match = _VERSION.fullmatch(name)
    if match is None:
        raise ValueError(name)
    major, minor, patch, rest = match.groups()
    stable_rank = 0 if rest == "" else 1
    suffix = tuple(-ord(char) for char in rest)
    return (-int(major), -int(minor), -int(patch), stable_rank, suffix)


def _latest_button(stable: str | None) -> str:
    if stable is None:
        return ""
    return f'<a class="btn btn-primary" href="latest/">Latest release · {html.escape(stable)}</a>'


def _dev_button() -> str:
    return '<a class="btn btn-secondary" href="dev/">Development · main</a>'


def _latest_tag(stable: str | None) -> str:
    if stable is None:
        return "No stable release is published yet."
    return f"The latest stable release is {html.escape(stable)}."


def _version_list(names: list[str], stable: str | None) -> str:
    if not names:
        return '<p class="empty">No releases yet.</p>'
    links = "\n".join(_version_link(name, stable) for name in names)
    return f'<div class="versions">\n{links}\n</div>'


def _version_link(name: str, stable: str | None) -> str:
    safe = html.escape(name)
    href = f"{html.escape(name, quote=True)}/"
    badges: list[str] = []
    if name == stable:
        badges.append('<span class="badge">latest</span>')
    if _STABLE.fullmatch(name) is None:
        badges.append('<span class="badge">pre-release</span>')
    badge_html = "".join(badges)
    return f'<a class="btn btn-version" href="{href}"><span class="version-name">{safe}</span>{badge_html}</a>'


def _read_asset(name: str) -> str:
    path = _ASSETS / name
    if not path.is_file():
        raise FileNotFoundError(f"Missing site asset: {path}")
    return path.read_text(encoding="utf-8")


def _same_tree(source: Path, dest: Path) -> bool:
    if not dest.is_dir():
        return False
    return _files(source) == _files(dest)


def _files(root: Path) -> dict[Path, bytes]:
    return {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}


def _remove(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def _write_if_changed(path: Path, content: str) -> None:
    data = content.encode("utf-8")
    if path.is_file() and path.read_bytes() == data:
        return
    path.write_bytes(data)


if __name__ == "__main__":
    main()
