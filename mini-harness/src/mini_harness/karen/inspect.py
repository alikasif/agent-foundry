import shutil
from collections.abc import Generator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

from mini_harness.agent.steps import Model
from mini_harness.codeact.graph import build_code_agent
from mini_harness.codeact.steps import Progress
from mini_harness.karen.changes import Change
from mini_harness.karen.prompt import inspection_message, karen_prompt
from mini_harness.karen.report import Report, read_report
from mini_harness.router.choose import Exchange
from mini_harness.sandbox.base import CodeResult, CodeSession, Search
from mini_harness.sandbox.docker.session import docker_code_session
from mini_harness.tools.web_search.tool import SearchClient
from mini_harness.workspace.outputs import OutputStore
from mini_harness.workspace.paths import Workspace, is_link

MAX_STEPS = 20  # replies in one inspection; running out counts as no report
ATTEMPTS = 2  # one try, and one more if she gave no usable report
SAVED_OUTPUTS = ".mini-harness"  # not copied: she does not need them


@dataclass(frozen=True)
class Job:
    request: str
    earlier: Exchange | None
    answer: str
    changes: list[Change]


@dataclass(frozen=True)
class Inspection:
    report: Report | None  # None when she gave none, twice
    input_tokens: int
    output_tokens: int


class Inspector(Protocol):
    def inspect(self, job: Job) -> Inspection: ...


class Recorder:
    """Passes code to a session and keeps what FINAL was last given, on its own.

    The loop shows what a block printed together with FINAL's value, and her report
    must be read from the value alone.
    """

    def __init__(self, session: CodeSession) -> None:
        self._session = session
        self.final: str | None = None

    def run(self, language: str, code: str, timeout: int, search: Search) -> CodeResult:
        result = self._session.run(language, code, timeout, search)
        if result.final is not None:
            self.final = result.final
        return result


class Karen:
    """Checks the work on a copy of the workspace, with her own model and container.

    Errors from her model, and Ctrl+C, end the inspection and pass on. The copy and
    the container are removed either way.
    """

    def __init__(
        self,
        root: Path,
        image: str,
        network: bool,
        model: Model,
        search: SearchClient,
        progress: Progress,
    ) -> None:
        self._root = root
        self._image = image
        self._network = network
        self._model = model
        self._search = search
        self._progress = progress

    def inspect(self, job: Job) -> Inspection:
        """Ask her for a report, and once more, from scratch, if it is not usable."""
        message = inspection_message(job.request, job.earlier, job.answer, job.changes)
        report, input_tokens, output_tokens = None, 0, 0
        for _ in range(ATTEMPTS):
            report, history = self._try_once(message)
            used_in, used_out = tokens_used(history)
            input_tokens += used_in
            output_tokens += used_out
            if report is not None:
                break
        return Inspection(report, input_tokens, output_tokens)

    def _try_once(self, message: str) -> tuple[Report | None, list[BaseMessage]]:
        """One CodeAct loop on a new copy. Her report, and the whole history."""
        with (
            copy_workspace(self._root) as copy,
            docker_code_session(copy, self._image, self._network) as session,
        ):
            recorder = Recorder(session)
            agent = build_code_agent(
                self._model,
                recorder,
                self._search,
                self._progress,
                karen_prompt(self._network),
                OutputStore(Workspace(copy)).save,
                MAX_STEPS,
            )
            config: RunnableConfig = {"configurable": {"thread_id": "karen"}}
            agent.invoke({"messages": [HumanMessage(message)]}, config)
            history = agent.get_state(config).values["messages"]
        return read_report(recorder.final), history


def tokens_used(history: list[BaseMessage]) -> tuple[int, int]:
    """The input and output tokens of the replies in `history`."""
    usages = [m.usage_metadata for m in history if isinstance(m, AIMessage)]
    reported = [usage for usage in usages if usage]
    return (
        sum(usage["input_tokens"] for usage in reported),
        sum(usage["output_tokens"] for usage in reported),
    )


@contextmanager
def copy_workspace(root: Path) -> Generator[Path]:
    """Copy the files under `root` to a temporary folder, and remove it on exit.

    Links and junctions are not followed or copied, and neither are saved outputs.
    A file that cannot be read is left out.
    """
    # Files made in a Linux container belong to root, so removing the copy can fail
    # for some of them. The plan accepts that they stay until the system clears them.
    with TemporaryDirectory(prefix="karen-", ignore_cleanup_errors=True) as folder:
        shutil.copytree(
            root,
            folder,
            ignore=skip_links_and_outputs,
            copy_function=copy_if_readable,
            dirs_exist_ok=True,
        )
        yield Path(folder)


def skip_links_and_outputs(folder: str, names: list[str]) -> set[str]:
    return {
        name for name in names if name == SAVED_OUTPUTS or is_link(Path(folder, name))
    }


def copy_if_readable(source: str, target: str) -> None:
    """Copy one file. If it cannot be read, leave it out: she is told it changed
    and finds she cannot open it."""
    with suppress(OSError):
        shutil.copy2(source, target)
