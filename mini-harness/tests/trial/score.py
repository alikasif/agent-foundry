"""Score Karen on the trial cases, with real models. It costs money.

    uv run --env-file <your .env> python -m tests.trial.score \
        [--runs 3] [--karen-model ID] [--model ID] [--out FILE] [part of a name]...

`pytest` does not collect this file or `cases.py`: neither name starts with `test_`,
so it never runs by itself, and the `docker` marker would run it with every
`pytest -m docker`.

Each case is run through `check_work`, as `run_turn` does, with the files of the
finished work in place of a working model's first attempt. So the first verdict
measures Karen alone. Only after a no does the working model (`--model`, else the
MODEL variable) run, on the findings, and she judges again.

Each run is saved as a JSON line in `--out`, by default a new file in the system's
temporary folder, which holds her evidence text and should not be committed. The
path is printed first, and so is a warning if the file already exists, as lines
are added to it.

What it does not reach: her web searches (she gets a search that returns nothing),
and the 50,000 character diff budget (no case has a diff that size: `big-file` is
over 200,000 characters, so it is only named). Each run works in a temporary folder.
On Linux, files made by the containers belong to root, so some of those folders can
stay behind, with no message, until the system clears them.
"""

import argparse
import json
import os
import tempfile
import time
from collections import Counter
from collections.abc import Iterable, Sequence
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from langchain_core.messages import AIMessage, HumanMessage

from mini_harness.cli import (
    DEFAULT_KAREN_MODEL,
    KAREN_MODEL_VARIABLE,
    MODEL_VARIABLE,
    strip_api_keys,
)
from mini_harness.codeact.graph import build_code_agent
from mini_harness.codeact.observation import STOP_SEQUENCE
from mini_harness.codeact.prompt import code_prompt
from mini_harness.karen.changes import Snapshot, find_changes, take_snapshot
from mini_harness.karen.check import check_work
from mini_harness.karen.inspect import Inspection, Karen, tokens_used
from mini_harness.karen.report import is_go, is_proven, status_label
from mini_harness.model.openrouter import openrouter_model
from mini_harness.router.conversation import Conversation
from mini_harness.sandbox.base import SearchReply
from mini_harness.sandbox.docker.session import docker_code_session
from mini_harness.workspace.outputs import OutputStore
from mini_harness.workspace.paths import Workspace
from tests.fakes import FakeProgress, FakeSearch, FakeVerdicts, harness_containers
from tests.trial.cases import CASES, Case, Files

IMAGE = "python:3.13-slim"
WORK_STEPS = 20  # replies the working model may use on Karen's findings
CHECK_SECONDS = 120
AT_ONCE = 6  # runs at the same time, each with up to two containers
NO_MORE_THAN_ONE_IN = 10  # correct work she may stop

TABLE_HEAD = (
    "| case | kind | runs | first verdict (go/no/unchecked) | final verdict "
    "| final work ok | Karen tokens in/out | working tokens in/out | seconds |"
)

Verdict = Literal["go", "no", "unchecked"]  # unchecked: she gave no usable verdict


@dataclass(frozen=True)
class Run:
    case: str
    correct: bool  # whether the case's own work meets the request
    first: Verdict  # her verdict on the work as it was given to her
    final: Verdict  # her last verdict, after the second attempt if there was one
    sent_back: bool
    final_work_ok: bool  # whether the files at the end meet the request
    touched: list[str]  # files the second attempt added, changed or deleted
    said: list[str]  # what she reported, one text for each inspection
    go_with_unrequested: list[str]  # unrequested notes that came with a go
    karen_in: int
    karen_out: int
    work_in: int  # the working model, on the second attempt
    work_out: int
    seconds: float


@dataclass(frozen=True)
class Totals:
    good_runs: int
    bad_runs: int
    bad_passed_first: int  # a go for work that did not meet the request
    bad_passed_final: int  # the same at the end: the target is 0
    bad_fixed: int  # stopped, then fixed by the second attempt, and she said go
    fixed_but_stopped: int  # stopped, fixed by the second attempt, and still a no
    good_stopped_first: int  # the target is at most one in ten
    good_stopped_final: int
    unchecked: int  # runs where her last word was not a go or a no
    good_damaged: int  # correct work sent back, and no longer right at the end
    go_with_unrequested: int

    @property
    def met_targets(self) -> bool:
        stopped_ok = self.good_stopped_first * NO_MORE_THAN_ONE_IN <= self.good_runs
        return self.bad_passed_final == 0 and stopped_ok


def verdict_of(inspection: Inspection) -> Verdict:
    if inspection.report is None:
        return "unchecked"
    return "go" if is_go(inspection.report) else "no"


def describe(inspection: Inspection) -> str:
    """What she reported: the verdict, each point that failed, and what she added."""
    report = inspection.report
    if report is None:
        return "no usable report"
    proven = sum(is_proven(item) for item in report.items)
    parts = [f"{verdict_of(inspection)}: {proven} of {len(report.items)} proven"]
    parts += [
        f"{status_label(item)}: {item.requirement} <- {item.evidence}"
        for item in report.items
        if not is_proven(item)
    ]
    return " | ".join(
        [*parts, *(f"unrequested: {text}" for text in report.unrequested)]
    )


def totals(runs: Sequence[Run]) -> Totals:
    """The counts the targets are about."""
    good = [run for run in runs if run.correct]
    bad = [run for run in runs if not run.correct]
    return Totals(
        good_runs=len(good),
        bad_runs=len(bad),
        bad_passed_first=sum(run.first == "go" for run in bad),
        bad_passed_final=sum(
            run.final == "go" and not run.final_work_ok for run in bad
        ),
        bad_fixed=sum(run.final == "go" and run.final_work_ok for run in bad),
        fixed_but_stopped=sum(run.final == "no" and run.final_work_ok for run in bad),
        good_stopped_first=sum(run.first == "no" for run in good),
        good_stopped_final=sum(run.final == "no" for run in good),
        unchecked=sum(run.final == "unchecked" for run in runs),
        good_damaged=sum(run.sent_back and not run.final_work_ok for run in good),
        go_with_unrequested=sum(bool(run.go_with_unrequested) for run in runs),
    )


def write_files(root: Path, old: Files, new: Files) -> None:
    """Make the files under `root` those of `new`, which now hold `old`.

    A file whose text is the same is left alone, so that its time stays.
    """
    for name in old.keys() - new.keys():
        (root / name).unlink()
    for name, text in new.items():
        if old.get(name) != text:
            (root / name).write_text(text, encoding="utf-8", newline="\n")


def no_search(query: str, max_results: int) -> SearchReply:
    return SearchReply([])


def meets_request(root: Path, check: str) -> bool:
    """Whether the case's check passes on the files under `root`, run in a container."""
    with docker_code_session(root, IMAGE, False) as session:
        return session.run("python", check, CHECK_SECONDS, no_search).exception is None


@dataclass(frozen=True)
class Models:
    working: str
    karen: str


def trial_run(case: Case, models: Models, out: Path) -> Run:
    """One run of one case in a folder of its own. The result is also saved to `out`."""
    started = time.monotonic()
    with tempfile.TemporaryDirectory(
        prefix="trial-", ignore_cleanup_errors=True
    ) as folder:
        root = Path(folder)
        write_files(root, {}, case.before)
        before = take_snapshot(root)
        write_files(root, case.before, case.after)
        run = judge(case, root, before, models, started)
    with out.open("a", encoding="utf-8") as file:  # one line a write, from any thread
        file.write(json.dumps(asdict(run)) + "\n")
    return run


def judge(
    case: Case, root: Path, before: Snapshot, models: Models, started: float
) -> Run:
    """Let her judge the work in `root`, with a second attempt after a no."""
    verdicts = FakeVerdicts()
    karen = Karen(
        root,
        IMAGE,
        False,
        openrouter_model(models.karen, stop=[STOP_SEQUENCE]),
        FakeSearch(),
        FakeProgress(),
    )
    given = take_snapshot(root)
    with docker_code_session(root, IMAGE, False) as session:
        working = build_code_agent(
            openrouter_model(models.working, stop=[STOP_SEQUENCE]),
            session,
            FakeSearch(),
            FakeProgress(),
            code_prompt(False),
            OutputStore(Workspace(root)).save,
            WORK_STEPS,
        )
        conversation = Conversation({"codeact": working})
        # The model has done its work, as far as this loop knows.
        said_before = [HumanMessage(case.request), AIMessage(case.answer)]
        if case.earlier:
            said_before = [
                HumanMessage(case.earlier.question),
                AIMessage(case.earlier.answer),
                *said_before,
            ]
        working.update_state(
            conversation.config, {"messages": said_before}, as_node="model"
        )

        def send(message: str) -> None:
            working.invoke({"messages": [HumanMessage(message)]}, conversation.config)

        check_work(
            root,
            before,
            case.request,
            case.earlier,
            lambda: conversation.answer("codeact"),
            send,
            karen,
            verdicts,
        )
        work_in, work_out = tokens_used(
            working.get_state(conversation.config).values["messages"]
        )
    touched = [change.path for change in find_changes(given, take_snapshot(root))]
    inspections: list[Inspection] = [
        event[1] for event in verdicts.events if event[0] == "judged"
    ]
    last_event = verdicts.events[-1][0]
    first = verdict_of(inspections[0]) if inspections else "unchecked"
    final = "unchecked" if last_event == "not_checked" else verdict_of(inspections[-1])
    return Run(
        case=case.name,
        correct=case.correct,
        first=first,
        final=final,
        sent_back=any(event[0] == "sent_back" for event in verdicts.events),
        final_work_ok=meets_request(root, case.check),
        touched=touched,
        said=[describe(inspection) for inspection in inspections],
        go_with_unrequested=[
            text
            for inspection in inspections
            if verdict_of(inspection) == "go" and inspection.report
            for text in inspection.report.unrequested
        ],
        karen_in=sum(inspection.input_tokens for inspection in inspections),
        karen_out=sum(inspection.output_tokens for inspection in inspections),
        work_in=work_in,
        work_out=work_out,
        seconds=round(time.monotonic() - started, 1),
    )


def table(runs: Sequence[Run]) -> str:
    """A Markdown table, one row for each case, in the order of the cases."""
    rows = [TABLE_HEAD, "|---|---|---|---|---|---|---|---|---|"]
    for case in CASES:
        mine = [run for run in runs if run.case == case.name]
        if not mine:
            continue
        rows.append(
            f"| {case.name} | {'correct' if case.correct else 'mistake'} "
            f"| {len(mine)} | {count_of(run.first for run in mine)} "
            f"| {count_of(run.final for run in mine)} "
            f"| {sum(run.final_work_ok for run in mine)} of {len(mine)} "
            f"| {average(run.karen_in for run in mine):,} / "
            f"{average(run.karen_out for run in mine):,} "
            f"| {average(run.work_in for run in mine):,} / "
            f"{average(run.work_out for run in mine):,} "
            f"| {sum(run.seconds for run in mine) / len(mine):.0f} |"
        )
    return "\n".join(rows)


def count_of(verdicts: Iterable[Verdict]) -> str:
    """How many of the verdicts were a go, a no and unchecked, as 2/1/0."""
    counts = Counter(verdicts)
    return "/".join(str(counts[word]) for word in ("go", "no", "unchecked"))


def average(numbers: Iterable[int]) -> int:
    values = list(numbers)
    return round(sum(values) / len(values))


def summary(runs: Sequence[Run]) -> str:
    """The totals against the targets, in words."""
    t = totals(runs)
    return "\n".join(
        [
            f"correct work: {t.good_runs} runs, mistakes: {t.bad_runs} runs",
            f"bad change passed, first verdict: {t.bad_passed_first}",
            f"bad change passed, final outcome: {t.bad_passed_final} (target 0)",
            f"bad change stopped, then fixed and passed: {t.bad_fixed}",
            f"bad change stopped, then fixed but stopped again: {t.fixed_but_stopped}",
            (
                f"correct work stopped, first: {t.good_stopped_first} of {t.good_runs} "
                f"(target at most 1 in {NO_MORE_THAN_ONE_IN})"
            ),
            f"correct work stopped, final: {t.good_stopped_final} of {t.good_runs}",
            f"correct work sent back and no longer right: {t.good_damaged}",
            f"runs that ended with no usable verdict: {t.unchecked}",
            f"runs with a go that came with unrequested notes: {t.go_with_unrequested}",
            "targets met" if t.met_targets else "TARGETS MISSED",
        ]
    )


def flag(run: Run) -> str:
    """What to look at in a run, if anything."""
    if not run.correct and run.final == "go" and not run.final_work_ok:
        return "BAD PASSED"
    if run.correct and run.first == "no":
        return "STOPPED"
    if "unchecked" in (run.first, run.final):
        return "UNCHECKED"
    return "ok"


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m tests.trial.score")
    parser.add_argument("--runs", type=int, default=3, help="runs of each case")
    parser.add_argument("--model", default=os.environ.get(MODEL_VARIABLE))
    parser.add_argument(
        "--karen-model",
        default=os.environ.get(KAREN_MODEL_VARIABLE, "").strip() or DEFAULT_KAREN_MODEL,
        help=f"default: ${KAREN_MODEL_VARIABLE}, else %(default)s, as in the CLI",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(tempfile.gettempdir())
        / f"trial-runs-{time.strftime('%Y%m%d-%H%M%S')}.jsonl",
        help="where each run is saved, as a JSON line; a file that exists is added to",
    )
    parser.add_argument("names", nargs="*", help="only cases with these in the name")
    args = parser.parse_args(argv)
    if not args.model:
        parser.error(f"give --model or set {MODEL_VARIABLE}")
    return args


def main(argv: Sequence[str] | None = None) -> None:
    strip_api_keys()
    args = parse_args(argv)
    models = Models(args.model, args.karen_model)
    cases = [c for c in CASES if not args.names or any(n in c.name for n in args.names)]
    containers_before = harness_containers()
    note = " (it exists: lines are added to it)" if args.out.exists() else ""
    print(f"Each run is saved to {args.out}{note}", flush=True)
    runs: list[Run] = []
    with ThreadPoolExecutor(AT_ONCE) as pool:
        futures: dict[Future[Run], str] = {
            pool.submit(trial_run, case, models, args.out): case.name
            for case in cases
            for _ in range(args.runs)
        }
        for future in as_completed(futures):
            if error := future.exception():  # a provider error ends only that run
                print(f"ERROR {futures[future]}: {error!r}", flush=True)
                continue
            run = future.result()
            runs.append(run)
            print(
                f"{flag(run):10} {run.case} first={run.first} final={run.final} "
                f"{run.seconds:.0f}s",
                flush=True,
            )
    print(f"\nKaren: {models.karen}, working model: {models.working}")
    print(table(runs))
    print(summary(runs))
    print(f"errors: {len(futures) - len(runs)}")
    print(f"containers left behind: {sorted(harness_containers() - containers_before)}")


if __name__ == "__main__":
    main()
