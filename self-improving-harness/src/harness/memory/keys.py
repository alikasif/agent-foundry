"""The key that names a project in the memory."""

import hashlib
import os
from pathlib import Path

KEY_CHARS = 12


def project_key(folder: Path) -> str:
    """A short hash of the resolved path of ``folder``.

    The case is folded where the file system does it (Windows), so two spellings
    of one folder have one key.
    """
    path = os.path.normcase(str(folder.resolve()))
    return hashlib.sha256(path.encode("utf-8")).hexdigest()[:KEY_CHARS]
