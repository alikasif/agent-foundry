# mini-harness Karen Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan slice by slice. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** approved 2026-12-17. Starts when the large-outputs PR is merged.

**Goal:** after every message that changed files, a second model inspects the work, and plain code decides whether it passes.

**Architecture:** `karen/` notes the workspace before a turn and compares it afterwards. If files changed, Karen runs as a CodeAct loop on a copy, with her own model and container. `run_turn` calls her, so the working model has no say.

**Tech stack:** as today, no new dependency.

**Spec:** `docs/superpowers/specs/2026-12-17-mini-harness-karen-design.md`, approved 2026-12-17.

**Base:** agent-foundry `main` after the large-outputs PR is merged. Branch `feat/mini-harness-karen`.

## Changes to the approved design

Found while planning. The design has been updated to match.

1. **Her findings are an ordinary message that says who it is from.** The design wanted a tag on it. Nothing would read that tag: the step limit already restarts on a new message, and the router and the other mode only get your question.
2. **No usable report means no second attempt.** There is nothing for the model to fix. You are told that the work was not checked.
3. **Big and binary files are compared by size and time**, not content, so a large data file isn't read before and after every message.

Decided while building (2026-12-18):

4. **Her diff has a budget of 50,000 characters** (Kasif). Each diff that doesn't fit is only named, with "open it in your copy". Without a budget, one install or build folder could overflow her context and end the session.
5. **If her copy is incomplete** (disk full, a locked file), she and you are told which files are missing, and she still judges (Kasif).
6. **A blank answer counts as no answer**, a **report with no items** gets no second attempt, and **a second attempt that undoes every change** is reported as not checked.
7. **Claims she can't check aren't points** (Kasif, after the trial). A general sentence in her prompt, then the trial is rerun. The plan allowed prompt changes only after a missed target, so this needed his OK.

## Global Constraints

- She runs when files changed and the turn ended with an answer. Never otherwise.
- Default model `qwen/qwen4-35b-a3b`; `KAREN_MODEL` or `--karen-model` names another. No off switch.
- Go only if there is at least one item and every item is `proven` with evidence. `unrequested` is shown and never decides.
- At most 20 replies per inspection, one retry for a missing or malformed report, and one second attempt for the working model.
- She judges against your original message and the files from before it, also the second time.
- She never sees the working model's messages, code or reasoning, only the diff and the final answer.
- Nothing she does reaches the real workspace. No keys in her container.
- Every search she makes is printed.
- Nothing task-specific in her prompt, and specific exceptions only.

## Review Focus

1. **A changed file she can't be shown** (binary, over 200,000 characters, unreadable, deleted) is still named, and nothing crashes (slice 1).
2. **Links and junctions** in the workspace are neither followed nor copied (slice 1).
3. **A file name or content with instructions, fences or odd characters** can't break the message she gets or your terminal (slice 1).
4. **Ctrl+C during an inspection** exits with 130 and leaves no container or copy (slice 1).
5. **A second attempt that undoes everything**, or ends without an answer (slice 2).

## 1. Call tree

```
run_turn(conversation, text, + karen)                 terminal/chat.py
├─ conversation.pick(text)                            as today
├─ + take_snapshot(root)
├─ + send(message)                                    the streaming part of today's run_turn
├─ + check_work(...)                                  karen/check.py
│  ├─ find_changes(before, take_snapshot(root))       none -> stop here
│  ├─ Karen.inspect(Job)                              karen/inspect.py
│  │  ├─ copy_workspace(root)                         temporary folder
│  │  ├─ docker_code_session(copy), build_code_agent  what CodeAct uses
│  │  └─ read_report(final)                           pydantic
│  ├─ is_go(report)                                   the decision
│  └─ no -> send(findings(report)), then once more
└─ conversation.finish(mode, text)                    as today, with the last answer
```

## 2. File-tree diff

```
src/mini_harness/
  karen/__init__.py            NEW
  karen/changes.py             NEW       snapshot, changes, diff
  karen/report.py              NEW       her report, the decision, the findings message
  karen/prompt.py              NEW       her instructions, and the message she gets
  karen/inspect.py             NEW       one inspection on a copy
  karen/check.py               NEW       when she runs, the second attempt
  router/conversation.py       MODIFIED  gives out the last exchange and a loop's answer
  terminal/chat.py             MODIFIED  run_turn split: send, then check
  terminal/render.py           MODIFIED  + KarenPrinter
  cli.py                       MODIFIED  --karen-model, builds Karen
tests/karen/                   NEW       mirrors the above
tests/trial/{cases,score}.py   NEW       the trial set, run by hand with a real model
README.md, docs/call-tree.md   MODIFIED
```

**Dependencies:** `terminal -> karen -> codeact, agent, sandbox, router/choose (the Exchange type), tools/web_search (the SearchClient type), workspace`. Nothing below knows about `karen`.

## 3. Types and signatures

```python
# karen/changes.py
@dataclass(frozen=True)
class FileNote:
    size: int
    modified_ns: int
    text: str | None  # None when binary, unreadable or over 200,000 characters


Snapshot = dict[str, FileNote]


@dataclass(frozen=True)
class Change:
    path: str
    kind: Literal["added", "changed", "deleted"]
    diff: str | None  # None when the text is not known


def take_snapshot(root: Path) -> Snapshot: ...
def find_changes(before: Snapshot, after: Snapshot) -> list[Change]: ...


# karen/report.py
class Item(BaseModel):
    requirement: str
    status: Literal["proven", "not_proven", "contradicted"]
    evidence: str


class Report(BaseModel):
    items: list[Item]
    unrequested: list[str] = []


def read_report(final: str | None) -> Report | None: ...
def is_go(report: Report) -> bool: ...
def findings(report: Report) -> str: ...  # the message for the working model


# karen/inspect.py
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


class Karen:  # an Inspector
    def __init__(
        self,
        root: Path,
        image: str,
        network: bool,
        model: Model,
        search: SearchClient,
        progress: Progress,
    ) -> None: ...


# karen/check.py
class Verdicts(Protocol):
    """Told how the check goes, to show it."""

    def checking(self, changes: list[Change]) -> None: ...
    def judged(self, inspection: Inspection) -> None: ...
    def sent_back(self) -> None: ...
    def not_checked(self, reason: str) -> None: ...


def check_work(
    root: Path,
    before: Snapshot,
    request: str,
    earlier: Exchange | None,
    answer: Callable[[], str | None],  # the loop's last answer, None if it has none
    send: Callable[[str], None],  # gives the loop another message
    inspector: Inspector,
    verdicts: Verdicts,
) -> None: ...


# terminal/chat.py
def run_turn(conversation: Conversation, text: str, work: Workbench) -> None: ...
```

`Workbench` is a small dataclass with the workspace root, the inspector and the printer, so `run_turn` and `chat` take one argument more and not three.

## 4. Pseudocode

**`take_snapshot`**
```
walk the workspace without following links or junctions
skip .mini-harness, __pycache__, .pytest_cache, .ruff_cache, .mypy_cache, .venv, node_modules
for each file: size, time; its text if it is at most 200,000 characters of UTF-8
a file that vanishes or can't be read while walking -> noted without text
```
Two notes are the same if both have text and it is equal, or if neither has and size and time match.

**`Karen.inspect`**
```
twice at most:
  copy the workspace to a temporary folder (no links, no .mini-harness)
  run the CodeAct loop on the copy; keep what FINAL was given, on its own
  a valid report -> return it
return an Inspection without a report
always: container and copy removed
```

**`check_work`**
```
for attempt 1, 2:
  no changes             -> attempt 1: return; attempt 2: not_checked("the second attempt left every file as it was"); return
  no answer (or blank)   -> not_checked("the turn ended without an answer"); return
  inspection = inspect(request, earlier, answer, changes since `before`)
  judged(inspection)
  no report, no items, go, or attempt 2 -> return
  sent_back(); send(findings(report))
```

**Her prompt** starts from the one tested in the design's section 5, plus: the diff is made by the harness and is right about what the files held before.

## 5. Long-term cost

- **Likely next changes:** a second kind of check, such as running the project's own tests. It would be another `Inspector`. Also checking answers that changed no files, which only touches `check_work`.
- **Quicker option rejected:** telling the working model to check itself in its prompt. It can skip that, and it marks its own homework.
- **Refactor needed first:** splitting `run_turn` into sending and finishing.
- **Debt accepted:** the whole workspace is copied for each inspection. On Linux, files she creates belong to root, so parts of the temporary copy can stay behind until the system clears them.

## 6. Slices

Estimates include comments and docstrings. My earlier ones were about half of what it took, so these are doubled.

Run after every slice: `uv run pytest`, `uv run pytest -m docker`, `uv run pyrefly check`, `uv run ruff check .`, `uv run ruff format --check .`

### Slice 1: Karen gives a verdict (~350 lines)
Over your 200-line guide: noticing changes, the inspection and the verdict are the least that runs end to end.
- [ ] `changes` tests: added, changed, deleted, put back; binary, huge, unreadable; caches and saved outputs ignored; links not followed.
- [ ] `report` tests: the decision rule with no items, one `not_proven`, blank evidence, unrequested only; malformed and missing reports.
- [ ] Loop tests with a scripted Karen: no change means she is never called; a go and a no are shown; the retry after a bad report; what she is sent holds the request, the last exchange, the diff and the answer, and nothing else.
- [ ] Docker tests: what she writes or deletes never reaches the workspace; copy and container are gone afterwards, also after Ctrl+C.
- [ ] **Verify live:** ask for `slug.py` with tests; she inspects it. Ask a question; she stays quiet.

### Slice 2: one more attempt (~80 lines)
- [ ] Tests: the findings go to the loop that did the work, without routing; the second judgement uses the original request and snapshot; a second no stops; a second attempt that ends without an answer, or undoes everything; the other mode gets your question and the last answer only.
- [ ] **Verify live:** a request the model tends to get wrong, to see a no turn into a go.

**Stop here and show the diff.**

### Slice 3: the trial, and docs (~40 source lines, plus the trial)
- [ ] `tests/trial/`: the nine cases, with the ambiguous FizzBuzz request fixed, plus six harder ones: a multi-file change, a follow-up message, a false claim in the answer, a file with instructions aimed at her, a big file, and a deleted file. Three runs each.
- [ ] **Targets:** no bad change passed, and at most 1 in 10 correct ones stopped. If she misses them, I change the prompt and rerun, and report both results.
- [ ] README and call tree. Copy the design, this plan and the large-outputs plan into `mini-harness/docs/`.

**Stop here: final report, then you decide about the PR.**

Built as before: Sonnet writes, Opus reviews, commits stay local until you say otherwise.
