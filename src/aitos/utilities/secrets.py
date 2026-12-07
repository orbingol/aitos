"""Read a credential from a file without logging its value.

Provider settings point at a file. The trimmed contents become a
``SecretStr``. An empty path or a missing file is not an error. A file
that the group or other users can read produces a warning that names the
path and omits the secret.
"""

import logging
import stat
from pathlib import Path

from pydantic import SecretStr

logger = logging.getLogger(__name__)


def read_secret_file(path: str) -> SecretStr | None:
    """Return the stripped contents of ``path`` as a secret.

    An empty ``path``, a missing file, and a file that is empty after
    stripping whitespace all return ``None``. When the file is group-readable
    or world-readable, a warning names ``path`` and does not include the file
    contents. The mode check follows symlinks.

    Args:
        path: Filesystem path of the secret file. An empty string skips the
            read.

    Returns:
        The stripped file contents, or ``None`` when there is no secret to
        read.

    Raises:
        UnicodeDecodeError: The file is not valid UTF-8.
        OSError: The file exists but cannot be read.
    """
    if not path:
        return None
    file_path = Path(path)
    if not file_path.is_file():
        return None
    _warn_if_exposed(path, file_path.stat().st_mode)
    value = file_path.read_text(encoding="utf-8").strip()
    if not value:
        return None
    return SecretStr(value)


def _warn_if_exposed(path: str, mode: int) -> None:
    """Warn when ``path`` is group-readable or world-readable.

    Args:
        path: Path to name in the warning. The file contents are not logged.
        mode: ``st_mode`` value for that file.
    """
    if mode & (stat.S_IRGRP | stat.S_IROTH):
        logger.warning(
            "Secret file %s is readable by the group or by other users",
            path,
        )
