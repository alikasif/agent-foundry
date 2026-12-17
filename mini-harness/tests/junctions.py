import sys
from pathlib import Path

import pytest


def make_junction(link: Path, target: Path) -> None:
    """Make `link` a junction to `target`, or skip the test if this is not Windows.

    Unlike a symlink, a junction needs no special rights.
    """
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        pytest.skip("junctions exist only on Windows")


def make_folder_link(link: Path, target: Path) -> None:
    """Make `link` a link to the folder `target`: a junction, or else a symlink."""
    if sys.platform == "win32":
        make_junction(link, target)
    else:
        link.symlink_to(target, target_is_directory=True)
