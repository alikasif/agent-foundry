from pathlib import Path

import pytest

from mini_harness.terminal.chat import Workbench
from tests.fakes import FakeVerdicts, NoInspector


@pytest.fixture
def work(tmp_path: Path) -> Workbench:
    """A workbench on an empty folder for a turn that changes no file.

    Its inspector fails the test if it is called.
    """
    return Workbench(tmp_path, NoInspector(), FakeVerdicts())
