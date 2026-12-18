import shutil
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import partial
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
MAX_NAMED = 20  # files that could not be copied are named up to this many


@dataclass(frozen=True)
class WorkspaceCopy:
    folder: Path
    # What could not be copied (unreadable, locked, no room), by path in the
    # workspace: the first MAX_NAMED, and how many more there were.
    not_copied: tuple[str, ...]
    more_not_copied: int = 0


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
    # What her last copy lacked, as in WorkspaceCopy.
    not_copied: tuple[str, ...] = ()
    more_not_copied: int = 0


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
        input_tokens, output_tokens = 0, 0
        attempt = 0
        while True:
            attempt += 1
            report, history, copy = self._try_once(job)
            used_in, used_out = tokens_used(history)
            input_tokens += used_in
            output_tokens += used_out
            if report is not None or attempt == ATTEMPTS:
                return Inspection(
                    report,
                    input_tokens,
                    output_tokens,
                    copy.not_copied,
                    copy.more_not_copied,
                )

    def _try_once(
        self, job: Job
    ) -> tuple[Report | None, list[BaseMessage], WorkspaceCopy]:
        """One CodeAct loop on a new copy. Her report, the history, and the copy
        (its folder is gone by now, but it says what it lacked)."""
        with (
            copy_workspace(self._root) as copy,
            docker_code_session(copy.folder, self._image, self._network) as session,
        ):
            message = inspection_message(
                job.request,
                job.earlier,
                job.answer,
                job.changes,
                copy.not_copied,
                copy.more_not_copied,
            )
            recorder = Recorder(session)
            agent = build_code_agent(
                self._model,
                recorder,
                self._search,
                self._progress,
                karen_prompt(self._network),
                OutputStore(Workspace(copy.folder)).save,
                MAX_STEPS,
            )
            config: RunnableConfig = {"configurable": {"thread_id": "karen"}}
            agent.invoke({"messages": [HumanMessage(message)]}, config)
            history = agent.get_state(config).values["messages"]
        return read_report(recorder.final), history, copy


def tokens_used(history: list[BaseMessage]) -> tuple[int, int]:
    """The input and output tokens of the replies in `history`."""
    usages = [m.usage_metadata for m in history if isinstance(m, AIMessage)]
    reported = [usage for usage in usages if usage]
    return (
        sum(usage["input_tokens"] for usage in reported),
        sum(usage["output_tokens"] for usage in reported),
    )


@contextmanager
def copy_workspace(root: Path) -> Generator[WorkspaceCopy]:
    """Copy the files under `root` to a temporary folder, and remove it on exit.

    Links and junctions are not followed or copied, and neither are saved outputs.
    What cannot be copied is left out and named in the result.
    """
    # Files made in a Linux container belong to root, so removing the copy can fail
    # for some of them. The plan accepts that they stay until the system clears them.
    with TemporaryDirectory(prefix="karen-", ignore_cleanup_errors=True) as folder:
        destination = Path(folder)
        failures: list[tuple[str, str, str]] = []
        try:
            shutil.copytree(
                root,
                destination,
                ignore=partial(skip_names, destination=destination),
                dirs_exist_ok=True,
            )
        except shutil.Error as error:  # it copied the rest first, then reports these
            failures = error.args[0]
        yield WorkspaceCopy(destination, *name_failures(root, failures))


def name_failures(
    root: Path, failures: list[tuple[str, str, str]]
) -> tuple[tuple[str, ...], int]:
    """The workspace paths of the failed copies, sorted: the first MAX_NAMED, and how
    many more there were."""
    paths = sorted({Path(path).relative_to(root).as_posix() for path, _, _ in failures})
    return tuple(paths[:MAX_NAMED]), max(0, len(paths) - MAX_NAMED)


def skip_names(folder: str, names: list[str], destination: Path) -> set[str]:
    """What copytree leaves out: links, saved outputs, and the copy itself, which
    is inside the workspace when the workspace holds the temporary folder."""
    return {
        name
        for name in names
        if name == SAVED_OUTPUTS
        or is_link(Path(folder, name))
        or (name == destination.name and Path(folder, name).samefile(destination))
    }
