# mini-harness CodeAct Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan slice by slice. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** approved 2026-12-16, with the pandas image removed. Slices 1 to 3 built and reviewed 2026-12-17; Kasif approved building slices 4 to 6 the same day. All six slices built, reviewed and checked live on 2026-12-17; waiting for his decision on the PR.

**Goal:** add a CodeAct loop, where code is the model's only action, and a router that picks ReAct or CodeAct for each message.

**Architecture:** `codeact/` is a second LangGraph loop beside `agent/`. It runs code through a `CodeSession`: a small driver program that stays alive in its own container. `router/` picks a loop per message and copies each question and answer to the other loop.

**Tech stack:** as today. Python 3.13, uv, langgraph, langchain-openrouter, pydantic, pytest, pyrefly, ruff, Docker. No new Python dependency.

**Spec:** `docs/superpowers/specs/2026-12-16-mini-harness-codeact-design.md` (version 3, approved 2026-12-16).

**Base:** agent-foundry `main` at b950b4a. Branch `feat/mini-harness-codeact`, worktree `D:/GitHub/agent-foundry-codeact`.

## Changes to the approved design

Found while planning. The spec has been updated to match.

1. **Each loop keeps its own conversation.** After a turn, the question and answer are copied to the other loop. The design had one shared history with two filtered views. The model sees the same thing, but `router/history.py` is not needed and `agent/` doesn't change at all.
2. **Code is shown in full as the model writes it**, then `[run] python, 12 lines` when it starts. The design's one-line summary would have repeated code already on screen.
3. **"Shown in full" means up to 200,000 characters** per stream, so a runaway print can't flood the terminal.
4. **Results of several blocks in one reply go back as one message**, with one `<execution>` per block, because some providers reject consecutive user messages.

5. **No image of our own, and nothing task-specific** (Kasif, 2026-12-16). All modes use `python:3.13-slim`. The prompt states facts about the environment, never a library or a kind of task, and the model decides what each task needs.

## Changes found while building

1. **The model invents results** (slice 2, 2026-12-16). In a live run it wrote a block, then its own `<execution>` text, then more blocks based on it. Without a stop sequence this happened in 6 of 32 replies, with one in 0 of 32.
   - The request now carries the stop sequence `\n<execution>`, so `openrouter_model` gains a `stop` parameter.
   - For providers that ignore it, `find_blocks` runs nothing after an invented result.
2. **Code that closes its own output keeps working** (slice 3). The plan had it restart the session.
3. **`Progress` has a `refused(reason)` method** (slice 2), shown as `[not run] ...`, so a block that was not run can't look like the previous one failed.
4. **Ctrl+C while a container is being removed** (slice 3) runs the removal again. This is in `running_container`, so ReAct gets it too.
5. **Reasoning is shown as one `thinking...` line** (slice 4), not in full. Kasif's choice, 2026-12-17: the full text ran to dozens of lines.
6. **Time spent searching doesn't count towards a block's limit** (slice 4). Twenty slow searches would otherwise cost the model its variables.
7. **`web_search` works from threads, not from other processes** (slice 4), which can't share the link safely. They get a clear error.
8. **A forgotten `run` marker gets one note** (slice 4). In a live run the model ended with an unmarked `bash` block, so the turn ended without an answer. The block is still never run. The note is only sent when the model was already running code, so an answer that just shows an example is left alone.
9. **Web lookups go to ReAct** (slice 5). On a live task, ReAct got 15 of 15 versions right and CodeAct 8 of 15.
10. **A sentence in the system prompt, only in `auto`** (slice 5). After a CodeAct turn, ReAct saw an answer without any steps and told the user that its correct figures were made up (10 of 12 runs in a test). The sentence says the work was really done in another mode. With it: 0 of 24.
11. **An empty CodeAct reply gets one note** (slice 5), as about 1 in 25 replies came back empty and ended the turn.
12. **The router sees at most 1,000 characters** each of the last question and answer (slice 5).
13. **My line estimates were too low.** Slices 1 to 3 came to far more than the 550 lines planned, mostly in `driver.py` and `session.py`.

## Global Constraints

- Blocks run only when the fence is marked `run`. Languages: `python`, `bash`, `awk`.
- Time limit: 60 s by default, 1 to 600 with `timeout=N`.
- Each stream and the exception are capped at 4,000 characters in the conversation, keeping head and tail. The driver sends at most 200,000 per field. The host accepts lines up to 10 MB.
- At most 20 searches per block. `max_results` is 1 to 10, default 5.
- Code container: same limits as today's (1 GB memory, 2 CPUs, 256 processes, 10 MB `/output`), no network unless `--network`, no API keys.
- Default image in every mode: `python:3.13-slim`. `--image` overrides it, as today.
- No prompt, code or default names a third-party library or a kind of task. Tests and by-hand checks may use concrete tasks.
- `--mode react` behaves as today: same output, prompt and container.
- `driver.py` uses the standard library only and imports nothing from `mini_harness`.
- Every function has type hints, public ones a docstring. Lines are at most 88 characters. No blanket `except` outside the driver's one around the model's code.
- Never open, print or copy `.env`. Load it only with `uv run --env-file D:/GitHub/agent-foundry/mini-harness/.env`.

## Review Focus

Cases most likely to bite, each pinned by a test in the slice that owns the code:

1. **A `run` block shown inside a longer fence**, such as a markdown example, must not run (slice 1).
2. **A fence indented in a list** must run with the indent removed (slice 1).
3. **Code that kills or crashes its own session** (`kill -9 -1`, out of memory) gets a message, not a traceback, and the next block works, also when the failure only shows on the next write (slice 3).
4. **Searches from several threads at once** must each get their own answer (slice 4).
5. **A turn that ends at the step limit** must not leave the other loop with a question and no answer (slice 5).

## 1. Call tree

```
main(argv)
├─ parse_args                                         + --mode
└─ + open_conversation(args, workspace)
   ├─ + react_agent(...)      docker_sandbox, build_tools, openrouter_model, build_agent
   └─ + codeact_agent(...)    docker_code_session, openrouter_model, build_code_agent
run_turn(+ conversation, text)                        was run_turn(agent, text)
├─ + Conversation.pick(text)
│  └─ + choose_mode(model, text, last)                one short model call, only in auto
├─ agent.stream(...)
│  ├─ [react]    model_step <-> tool_step             unchanged
│  └─ + [codeact] model_step <-> code_step
│     └─ + code_step
│        ├─ + find_blocks(reply)
│        ├─ + CodeSession.run(language, code, timeout, search)
│        │  ├─ + start container and driver, if not running
│        │  ├─ + BlockSearch(query, max_results)     when the code searches
│        │  │  └─ + search_web(client, ...)          shared with the web_search tool
│        │  └─ + restart on timeout or a dead session
│        └─ + observation(results)  or  final answer
└─ + Conversation.finish(mode, text)                  copies question and answer across
```

## 2. File-tree diff

```
src/mini_harness/
  codeact/__init__.py             NEW
  codeact/blocks.py               NEW       find the run blocks in a reply
  codeact/observation.py          NEW       build the <execution> text, tag it, cap it
  codeact/prompt.py               NEW       system prompt
  codeact/search.py               NEW       search for one block: limit, errors, display
  codeact/steps.py                NEW       code step and routing
  codeact/graph.py                NEW       connects the steps
  router/__init__.py              NEW
  router/choose.py                NEW       the routing call
  router/conversation.py          NEW       holds the loops, copies turns across
  sandbox/base.py                 MODIFIED  + CodeSession, CodeResult, search types
  sandbox/docker/container.py     MODIFIED  running_container split out of docker_sandbox
  sandbox/docker/session.py       NEW       talks to the driver; time limit; restart
  sandbox/docker/driver.py        NEW       runs in the container
  agent/steps.py                  MODIFIED  cut-off text split out, so both loops use it
  model/openrouter.py             MODIFIED  no bind_tools when there are no tools; stop sequences
  tools/web_search/tool.py        MODIFIED  search_web split out
  terminal/render.py              MODIFIED  + CodePrinter, mode line, dim reasoning
  terminal/chat.py                MODIFIED  run_turn and chat take a Conversation
  cli.py                          MODIFIED  --mode, wiring
tests/                            mirrors the above
README.md, docs/call-tree.md      MODIFIED
```

**Dependencies, no cycles**
```
cli      -> everything
terminal -> agent, router, sandbox/base (the CodeResult type)
router   -> agent/steps (the Model type and text helpers)
codeact  -> agent, sandbox/base, tools/web_search, tools/errors
sandbox  -> nothing internal
```
`cli.py` passes the two loops to the router, so `router` imports neither. `agent` is unaware of both.

## 3. Types and signatures

```python
# sandbox/base.py
@dataclass(frozen=True)
class CodeResult:
    stdout: str
    stderr: str
    exception: str | None  # traceback, "exit code 2", "timed out after 60s", ...
    final: str | None  # what FINAL was called with


@dataclass(frozen=True)
class SearchReply:
    results: list[dict[str, str]]
    error: str | None = None


Search = Callable[[str, int], SearchReply]


class CodeSession(Protocol):
    """Runs code and keeps Python's variables between calls."""

    def run(
        self, language: str, code: str, timeout: int, search: Search
    ) -> CodeResult: ...


# sandbox/docker/container.py
@contextmanager
def running_container(
    docker: str, workspace: Path, image: str, network: bool
) -> Iterator[str]: ...


# sandbox/docker/session.py
@contextmanager
def docker_code_session(
    workspace: Path, image: str, network: bool
) -> Iterator[CodeSession]: ...


# codeact/blocks.py
@dataclass(frozen=True)
class Block:
    language: str
    code: str
    timeout: int
    problem: str | None = None  # set when the block must not run


def find_blocks(reply: str) -> list[Block]: ...


# codeact/observation.py
def observation(results: Sequence[CodeResult]) -> HumanMessage: ...
def is_observation(message: BaseMessage) -> bool: ...


# codeact/search.py
class BlockSearch:
    def __init__(
        self, client: SearchClient, searched: Callable[[str], None]
    ) -> None: ...
    def __call__(self, query: str, max_results: int) -> SearchReply: ...


# codeact/steps.py
class Progress(Protocol):
    """Told what the code step is doing, as it happens."""

    def started(self, language: str, code: str) -> None: ...
    def searched(self, query: str) -> None: ...
    def finished(self, result: CodeResult) -> None: ...
    def answered(self, text: str) -> None: ...


def code_step(
    state, session: CodeSession, client: SearchClient, progress: Progress
) -> StateUpdate: ...
def after_model(state: MessagesState) -> Literal["code", "__end__"]: ...
def after_code(state: MessagesState, max_steps: int) -> Literal["model", "__end__"]: ...


# codeact/graph.py, codeact/prompt.py
def build_code_agent(
    model, session, client, progress, prompt, max_steps=30
) -> CompiledStateGraph: ...
def code_prompt(network: bool) -> str: ...


# agent/steps.py
def unfinished(reply: AIMessage) -> str | None: ...  # why nothing may run, or None


# tools/web_search/tool.py
def search_web(
    client: SearchClient, query: str, max_results: int
) -> list[dict[str, str]]: ...  # raises ToolError


# router/choose.py
Mode = Literal["react", "codeact"]


@dataclass(frozen=True)
class Exchange:
    question: str
    answer: str


@dataclass(frozen=True)
class Choice:
    mode: Mode
    usage: UsageMetadata | None = None


def choose_mode(model: Model, question: str, last: Exchange | None) -> Choice: ...


# router/conversation.py
class Conversation:
    def __init__(
        self, agents: Mapping[Mode, CompiledStateGraph], router: Model | None = None
    ) -> None: ...
    def pick(self, question: str) -> Choice: ...
    def finish(self, mode: Mode, question: str) -> None: ...


# terminal
def run_turn(conversation: Conversation, text: str) -> None: ...
def chat(conversation: Conversation) -> None: ...


class CodePrinter: ...  # satisfies Progress
```

## 4. Pseudocode

**Messages on the link**, one JSON object per line
```
host -> driver   {"language", "code", "timeout"}          run a block
driver -> host   {"type": "ready"}                        once, at start
driver -> host   {"type": "search", "query", "max_results"}
host -> driver   {"results", "error"}
driver -> host   {"type": "done", "stdout", "stderr", "exception", "final"}
```
The host parses driver messages with pydantic. A line that doesn't fit, or is over 10 MB, counts as a dead session.

**`find_blocks`**: walk the lines, not one regex over the text
```
at a line opening a fence (3+ backticks or tildes, any indent):
  skip to a closing line: same character, at least as long
  if the opening line is "<language> run [timeout=N]": add a Block, indent removed
  otherwise ignore everything inside it        <- an example inside is never run
  run block never closed        -> problem "the block was not closed"
  unknown option, N not 1..600  -> problem naming it
```

**`code_step`**
```
if unfinished(reply): return observation(that reason)
for block in find_blocks(reply):
  if block.problem: result = that problem, nothing runs
  else: result = session.run(..., BlockSearch(client, progress.searched))
  if result.final is not None:
    full = stdout + final;  progress.answered(full)
    return [observation(results so far, this one included), AIMessage(shorten(full))]
return observation(results)
```

An observation always sits between the reply and the answer. Otherwise two assistant messages would follow each other, which some providers may reject. My test did that and passed, but only with one model.

**`after_code`**: last message is an answer -> end. Otherwise count replies since the last message you typed. Observations are user messages too, so they carry a tag in `additional_kwargs` and are skipped. (Checked: the tag is never sent to the provider.)

**`session.run`**
```
start the container and driver if they are not running, and wait for its "ready" line
  no "ready" (say, a custom --image without python3) -> SandboxStartError with docker's message
send the block
until the deadline:
  line from a reader thread, waiting 0.2 s at a time    <- Ctrl+C works on Windows
  search -> call search, send the reply
  done   -> return the result, surrogates cleaned
deadline passed, bad line, end of output, or OSError while writing:    <- Windows raises
                                        a plain OSError here, not BrokenPipeError
  remove the container; the next run starts a new one
  return exception "... The session was restarted: variables and installed packages are gone."
```
Deadline is `timeout` for Python, and `timeout + 10` for `bash` and `awk`, which the driver stops itself.

**`code_prompt`**: what it says about packages, and nothing more specific
```
network on:  "Use whatever the task needs; you can install packages."
network off: "Use whatever the task needs from what is installed; nothing can be downloaded."
```

**`driver.py`** is sent as `docker exec -i <container> python3 -c <source>`, so it works with any image that has Python. Windows limits a command line to about 32,000 characters, so a test keeps the file under 20,000.
```
keep private copies of stdin and stdout for the link; point stdin at /dev/null
for each block:
  point stdout and stderr at files in /output    <- also catches output of child programs
  python: run in the kept namespace; FINAL raises a BaseException
  bash, awk: own process group; wait up to timeout; then kill the group
  flush, read the files, keep head and tail, send "done"
web_search(): one at a time behind a lock; raises SearchError on an error reply
```

**`Conversation.finish`**
```
answer = last message if it is the model's, else "(stopped at the step limit, no answer)"
an empty answer becomes "(no reply)"
for every other loop: update_state(question, answer; as_node="model")
remember the exchange for the router
```

## 5. Long-term cost

- **Likely next changes:**
  - A language: the driver's table, `blocks.py`, the prompt and the help text.
  - A function callable from code: one message type, one host function, and the `run` signature and its callers.
  - A third loop: one entry in `AGENT_OPENERS`, the `Mode` type, and `choose_mode` with its prompt.
- **Quicker option rejected:** a `mode` flag inside the ReAct loop. Every later change would then have to work for both.
- **Refactor needed first:** three small splits (`running_container`, `unfinished`, `search_web`), each in the slice that needs it.
- **Debt accepted:** two containers run when both modes are used. The router's quality rests on a small test with one model.

## 6. Slices

Run after every slice, all must pass:
```
uv run pytest && uv run pytest -m docker && uv run pyrefly check && uv run ruff check . && uv run ruff format --check .
```
Line counts are source only; tests come on top. Slice 1 goes over your 200-line guide, because a loop, a session and a driver are the least that runs end to end. Each step writes the failing tests first.

### Slice 1: Python code runs and keeps its variables (~260 lines)

`--mode react|codeact`, default still `react`, on the `python:3.13-slim` image.

**Files:** `codeact/{blocks,observation,prompt,steps,graph}.py`, `sandbox/base.py`, `sandbox/docker/{container,session,driver}.py`, `agent/steps.py`, `model/openrouter.py`, `cli.py`
**Left for later:** `FINAL`, `bash`, `awk`, time limits (`Block.timeout`), restarting a dead session, search. Until slice 3, an endless loop has to be stopped with Ctrl+C.

- [x] Split `running_container` and `unfinished` out. Existing tests pass unchanged.
- [x] `find_blocks` tests: marked block found; unmarked ignored; `run` block inside a four-backtick example ignored; indented block has its indent removed; code holding ` ``` ` in a longer fence; an unclosed block and an unknown option each give a problem.
- [x] Loop tests, scripted model and fake session: no block ends the turn; a traceback goes back to the model; step limit counts replies, not observations; a reply with finish reason `length` runs nothing.
- [x] Test: the driver source is under 20,000 characters. Docker test: an image without `python3` gives a clear start error.
- [x] Docker tests: `x = 5` then `print(x)`; a variable survives an error; output of a child program is captured; no network; container removed on exit.
- [x] **Verify by hand:** `--mode codeact "compute 2**100, then in a second step print its digit count"`.

### Slice 2: `FINAL` and readable progress (~110 lines)

**Files:** `driver.py`, `codeact/{steps,observation,prompt}.py`, `terminal/{render,chat}.py`

- [x] Tests: `FINAL({"a": 1})` gives `{'a': 1}`; `except Exception` doesn't catch it; later blocks are skipped; `FINAL` in the first block leaves no two assistant messages in a row; text printed in that block is shown above the answer; a 30,000-character answer is shown whole and stored shortened.
- [x] Observation cap test: 10,000 characters become head and tail with a note, for stdout, stderr and the exception separately.
- [x] Reasoning is printed dim in a terminal and plain when piped, only in CodeAct. A `run` block inside reasoning is never run.
- [x] **Verify by hand:** the article's CSV task prints its table and answer.

### Slice 3: `bash`, `awk` and time limits (~180 lines)

**Files:** `driver.py`, `session.py`, `codeact/{blocks,steps,prompt}.py`, `sandbox/base.py`

- [x] `find_blocks` tests: `timeout=300` is read; `0`, `601` and `x` each give a problem.
- [x] Docker tests:
  - `bash` exit code is reported; background jobs are stopped.
  - `awk` reads its `# input:` file, and works without one.
  - An unknown language lists the three available.
  - A `bash` timeout keeps Python's variables. A Python timeout restarts the session and says so.
  - `kill -9 -1` and a 3 GB allocation: message returned, next block works.
  - 20 MB printed: capped, session still usable.
- [x] Session tests against a local driver process: a forged or oversized line restarts the session.
- [x] **Verify by hand:** Ctrl+C during `while True: pass` exits with 130 and leaves no container.

**Stop here and show the diff.**

### Slice 4: `web_search` from code (~110 lines)

**Files:** `tools/web_search/tool.py`, `codeact/search.py`, `session.py`, `driver.py`, `codeact/prompt.py`

- [x] Reasoning prints `thinking...` once per reply, in CodeAct only.
- [x] Split `search_web` out. The tool's tests pass unchanged.
- [x] Tests: results are a list of dicts; a failed search is catchable as `SearchError`; the 21st search fails and the next block can search again; `max_results` of 0, 11 or `"5"` is an error; 8 threads each get their own answer; a pool worker process gets an error; a thread left over from an earlier block can't disturb the next one; each query is printed.
- [x] **Verify by hand:** "find the latest stable version of these 5 libraries" in one block.

### Slice 5: the harness picks the mode (~180 lines)

`--mode auto` becomes the default.

**Files:** `router/{choose,conversation}.py`, `terminal/{chat,render}.py`, `cli.py`

- [x] `choose_mode` tests: `tools` and `code`, also with spaces or capitals; anything else gives ReAct; the last question and answer are sent, and nothing older.
- [x] `Conversation` tests with two scripted loops: the second loop sees the first's question and answer but no tool calls; the same the other way; a turn stopped at the limit; an empty answer; a forced mode makes no routing call.
- [x] `run_turn` prints `[mode] codeact` only in `auto`, and routing tokens count in the total.
- [x] CLI tests: each mode starts the right containers. Existing tests that check ReAct pass `--mode react`; their assertions don't change.
- [x] **Verify by hand:** the four-message conversation from the spec, three times.

### Slice 6: docs and live comparison

- [x] README: the modes, adding a language, the new risks. `docs/call-tree.md`: the second loop and the router.
- [x] The article's task and a multi-topic search, in both forced modes, three runs each: steps, tokens, right answers. Results go in the spec.
- [x] Copy the spec and plan into `mini-harness/docs/`.

**Stop here: final report, then you decide about the PR.**

## How it is built

- As you asked before: a Sonnet subagent writes each slice, and an Opus subagent reviews it. Final Opus review of the whole branch. Never Fable.
- Commits stay local. Pushing and the PR wait for your word.

## What was checked while planning

With a throwaway driver in a real container, and the current LangGraph:

| Checked | Result |
|---|---|
| Output of child programs is captured | Yes |
| `print` of 20 MB, and endless `yes` | Stopped at 10 MB, session usable |
| `bash` with a background `sleep 60` | Returned at once |
| `bash` timeout of 2 s | Stopped after 2.1 s, variables kept |
| `awk` with and without an input file | Both work |
| `kill -9 -1` from a block | Kills the session, so the restart is needed |
| Copying a question and answer into a loop, fresh or used | Next turn sees it in the right order |
