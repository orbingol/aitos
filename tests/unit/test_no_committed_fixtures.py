"""Fail when data files are tracked under the test trees.

The backend image does not ship a git binary, so this reads the index directly.
"""

import struct
from pathlib import Path

import pytest

_FORBIDDEN = {".pdf", ".txt", ".docx", ".png", ".jpg", ".jpeg", ".zip", ".bin"}
_ROOTS = ("tests/", "apps/web/e2e/")


def _git_dir(root: Path) -> Path:
    git = root / ".git"
    if git.is_file():
        line = git.read_text(encoding="utf-8").strip()
        prefix = "gitdir: "
        if not line.startswith(prefix):
            pytest.fail(f"unrecognized gitdir pointer in {git}")
        raw = Path(line.removeprefix(prefix))
        return raw if raw.is_absolute() else (root / raw).resolve()
    if git.is_dir():
        return git
    pytest.fail(f"git metadata is not available at {git}")


def _index_paths(git_dir: Path) -> list[str]:
    data = (git_dir / "index").read_bytes()
    if data[:4] != b"DIRC":
        pytest.fail("git index does not start with DIRC")
    version, count = struct.unpack(">II", data[4:12])
    if version not in (2, 3):
        pytest.fail(f"unsupported git index version {version}")
    offset = 12
    paths: list[str] = []
    for _ in range(count):
        flags = struct.unpack(">H", data[offset + 60 : offset + 62])[0]
        entry = offset + 62
        if version == 3 and flags & 0x4000:
            entry += 2
        name_length = flags & 0xFFF
        if name_length == 0xFFF:
            end = data.index(b"\x00", entry)
            path = data[entry:end].decode("utf-8")
            raw_end = end + 1
        else:
            path = data[entry : entry + name_length].decode("utf-8")
            raw_end = entry + name_length + 1
        paths.append(path)
        # Padding makes the entry a multiple of 8 bytes from its own start.
        span = raw_end - offset
        offset += (span + 7) & ~7
    return paths


def test_no_committed_data_fixtures() -> None:
    """Tracked paths under tests and e2e must not be generated data files."""
    root = Path(__file__).resolve().parents[2]
    paths = _index_paths(_git_dir(root))
    offenders = [path for path in paths if path.startswith(_ROOTS) and Path(path).suffix.lower() in _FORBIDDEN]
    assert offenders == []
