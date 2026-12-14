# mini-harness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A small terminal agent with a hand-written ReAct loop, six tools and OpenRouter models.

**Architecture:** A LangGraph `StateGraph` with two nodes (model, tools) and two routing functions. Tools are LangChain tools built from a registry. `bash` runs in a per-session Docker container with the workspace mounted.

**Tech Stack:** Python 3.13, uv, langgraph 1.3, langchain-openrouter 0.3, tavily-python 0.8, pytest, pyright, ruff, Docker CLI.

**Spec:** `docs/superpowers/specs/2026-12-14-mini-harness-design.md`

**Status:** built 2026-12-14, all 5 slices, on branch `feat/mini-harness`. Approved the same day. Size: **Large**.

## Global Constraints

- Code lives in `agent-foundry/mini-harness/`, on a worktree and branch `feat/mini-harness`.
- src layout, absolute imports, `__init__.py` in every package (tests too), tests mirror the source.
- Dependencies: `cli` imports anything; `terminal -> agent`; `tools -> sandbox/base, workspace`; `agent -> tools/errors` only; `model`, `sandbox`, `workspace` import nothing internal.
- Default 30 model calls per user message. Image `python:3.13-slim`. Network off unless `--network`.
- Keys come from host environment variables and never enter the container.
- Offline tests need no keys and no Docker. Docker tests carry the `docker` marker and are excluded by default.
- Every slice ends with `uv run pytest`, `uv run pyright` and `uv run ruff check` all clean, then a commit.

## Review Focus

Likely problems the spec doesn't spell out. Each has a test in the slice named.

1. Agent reads a binary file or a folder: error result, no crash (slice 2).
2. Output is piped to a file on Windows and the reply has an emoji: no encoding crash (slice 1).
3. Model returns an empty reply: you see `(no reply)`, not silence (slice 1).
4. A command prints endlessly: output is capped and the harness stays responsive (slice 4).
5. A command leaves a background process running: `bash` returns straight away (slice 4).

## Change from the approved design

- **`agent/state.py` is dropped.** LangGraph's built-in `MessagesState` is enough. The step count is worked out from the messages since your last one, so it resets by itself. Approved 2026-12-14; the spec is updated.

## Changes made during the build

- **Streaming:** tokens come from a callback instead of the `"messages"` stream mode, which blocked Ctrl+C.
- **`--model`** defaults to the `MODEL` environment variable.
- **Bash commands** go to the container on stdin, because Windows rejects very long command lines.
- **Leftover processes** are stopped when each command ends. A background server can't outlive its command.
- **Docker** is looked up once, in absolute PATH folders only, so a planted `docker.exe` is never run.
- **API keys** are stripped at start-up, and `requests` errors reach the model by type name only, so a key can't leak through an error.
- **Cut-off replies:** if the model hits its output limit, none of that reply's tool calls run.
- **File tools** refuse every absolute path before touching it, because resolving a network path contacts that server.
- **Missing call ids** are filled in by `model_step`.
- **Screen output:** results show as one line joined with ` | `. The prompt is `> `, and the final answer has no step number.
- **Helpers not in the signatures below:** `TokenPrinter`, `refuse_folder`, `find_docker`, `start_container`, `call_tool`, `describe`, `error_result`, `fill_in_missing_call_fields`, `strip_api_keys`.
- **Extra test files:** prompt, model, renderer, registry, and Docker lookup without Docker.

## Facts checked in a scratch environment

- `ChatOpenRouter` sends `invalid_tool_calls` back to the provider as tool calls, so each one needs a result. Valid calls go first, then invalid ones.
- Bad arguments make `tool.invoke` raise pydantic's `ValidationError`.
- Tokens are printed from a LangChain callback (`on_llm_new_token`), with the model built with `streaming=True` and the graph streamed in `"updates"` mode only.
  - Changed during slice 1: the `"messages"` mode first planned runs the model on a worker thread, so Ctrl+C waited for the whole reply (8s in a test). With the callback it took 1.2s.
- In the container: start takes 0.3s, a hung command is killed on timeout (even one ignoring the normal stop signal), background processes don't block, and endless output stops at the 10 MB cap.
- Tavily's errors share no base class, so they have to be listed. Connection failures surface as `requests` errors, so `requests` is a direct dependency.

---

# Program design

## Call-stack tree

Everything is new.

```
cli.main(argv)
├─ + parse_args(argv)                         checks workspace and API keys
├─ + docker_sandbox(workspace, image, network)   removes container on any exit
├─ + build_tools(ToolContext)
│    ├─ + filesystem_tools(workspace)         read_file, write_file, list_files
│    ├─ + edit_file_tool(workspace)
│    ├─ + bash_tool(sandbox)
│    └─ + web_search_tool(search_client)
├─ + openrouter_model(model_id, tools)
├─ + build_agent(model, tools, system_prompt(network), max_steps)
│    └─ graph: model_step -> after_model -> tool_step -> after_tools
│                                            └─ + run_call(call, tools)
└─ + chat(agent)  or  run_turn(agent, task)
     └─ + Renderer                            prints tokens, calls, results, usage
```

## File tree

All NEW, under `agent-foundry/mini-harness/`. Each package also has an `__init__.py`.

```
pyproject.toml                              dependencies, pytest/pyright/ruff config
README.md                                   setup, usage, how to add a tool, risks
src/mini_harness/
  cli.py                                    flags, wiring, start
  agent/prompt.py                           system_prompt
  agent/steps.py                            model step, tool step, routing
  agent/graph.py                            connects the steps
  model/openrouter.py                       ChatOpenRouter with tools bound
  tools/errors.py                           ToolError, file_errors
  tools/registry.py                         ToolContext, build_tools
  tools/filesystem/tools.py                 read_file, write_file, list_files
  tools/file_edit/tool.py                   edit_file
  tools/bash/tool.py                        bash
  tools/web_search/tool.py                  web_search using Tavily
  sandbox/base.py                           Sandbox, CommandResult
  sandbox/docker/container.py               Docker implementation
  workspace/paths.py                        Workspace
  terminal/chat.py                          chat loop, one turn
  terminal/render.py                        Renderer
tests/
  fakes.py                                  ScriptedModel, FakeSandbox, FakeSearch
  test_cli.py
  agent/test_loop.py
  terminal/test_chat.py
  tools/filesystem/test_tools.py
  tools/file_edit/test_tool.py
  tools/bash/test_tool.py
  tools/web_search/test_tool.py
  sandbox/docker/test_container.py          marked docker
  workspace/test_paths.py
```

## Types and signatures

```python
# agent/steps.py
class Model(Protocol):
    def invoke(self, messages: list[BaseMessage], /) -> AIMessage: ...

StateUpdate = dict[str, list[BaseMessage]]

def model_step(state: MessagesState, model: Model, prompt: str) -> StateUpdate: ...
def tool_step(state: MessagesState, tools: Mapping[str, BaseTool]) -> StateUpdate: ...
def run_call(call: ToolCall, tools: Mapping[str, BaseTool]) -> ToolMessage: ...
def after_model(state: MessagesState) -> Literal["tools", "__end__"]: ...
def after_tools(state: MessagesState, max_steps: int) -> Literal["model", "__end__"]: ...
def shorten(text: str, limit: int = 20_000) -> str: ...   # keeps start and end, notes the cut

# agent/graph.py
def build_agent(model: Model, tools: Sequence[BaseTool], prompt: str, max_steps: int = 30) -> CompiledStateGraph: ...

# agent/prompt.py
def system_prompt(network: bool) -> str: ...

# model/openrouter.py
def openrouter_model(model_id: str, tools: Sequence[BaseTool]) -> Runnable[LanguageModelInput, AIMessage]: ...

# workspace/paths.py
class OutsideWorkspaceError(OSError): ...
class Workspace:
    root: Path
    def __init__(self, root: Path) -> None: ...
    def resolve(self, path: str) -> Path: ...             # raises OutsideWorkspaceError

# sandbox/base.py
@dataclass(frozen=True)
class CommandResult:
    exit_code: int
    output: str
    timed_out: bool

class Sandbox(Protocol):
    def run(self, command: str, timeout: int) -> CommandResult: ...

# sandbox/docker/container.py
class SandboxStartError(RuntimeError): ...                # carries docker's own message
@dataclass(frozen=True)
class DockerSandbox:                                      # implements Sandbox
    container: str
    docker: str                                           # full path of the docker program
    def run(self, command: str, timeout: int) -> CommandResult: ...

@contextmanager
def docker_sandbox(workspace: Path, image: str, network: bool) -> Iterator[DockerSandbox]: ...

# tools/errors.py
class ToolError(Exception): ...                           # a failure the model should see
@contextmanager
def file_errors(path: str) -> Iterator[None]: ...                  # OSError, UnicodeDecodeError -> ToolError

# tools/registry.py
@dataclass(frozen=True)
class ToolContext:
    workspace: Workspace
    sandbox: Sandbox
    search: SearchClient
def build_tools(context: ToolContext) -> list[BaseTool]: ...

# tools/*/
def filesystem_tools(workspace: Workspace) -> list[BaseTool]: ...
def edit_file_tool(workspace: Workspace) -> BaseTool: ...
def replace_once(text: str, old: str, new: str) -> str: ...   # raises ToolError
def bash_tool(sandbox: Sandbox) -> BaseTool: ...
class SearchClient(Protocol):
    def search(self, query: str, *, max_results: int) -> dict[str, Any]: ...
def web_search_tool(client: SearchClient) -> BaseTool: ...

# terminal/
def run_turn(agent: CompiledStateGraph, text: str) -> None: ...
def chat(agent: CompiledStateGraph) -> None: ...          # until "exit" or end of input
class Renderer:
    def token(self, text: str) -> None: ...
    def model_done(self, message: AIMessage) -> None: ...   # tool calls, "(no reply)"
    def tool_result(self, message: ToolMessage) -> None: ...
    def turn_done(self, stopped_at_limit: bool) -> None: ...   # limit notice, token totals
```

**What the model sees**

| Tool | Arguments | Success result |
|---|---|---|
| `read_file` | `path` | file text |
| `write_file` | `path`, `content` | `Wrote N lines to PATH`; creates parent folders |
| `list_files` | `path="."` | one level, sorted, folders end in `/` |
| `edit_file` | `path`, `old_text`, `new_text` | `Edited PATH` |
| `bash` | `command`, `timeout_seconds=60` (1 to 600) | `exit code: N`, then output |
| `web_search` | `query`, `max_results=5` (1 to 10) | title, URL and snippet per result |

## Pseudocode

**Loop**
```
model_step:  reply = model.invoke([system prompt] + messages); append reply

after_model: last message has tool_calls or invalid_tool_calls -> "tools", else end

tool_step:
  for call in tool_calls, in order:    append run_call(call)
  for call in invalid_tool_calls:      append error result "arguments were not valid JSON"

run_call:
  name not in tools        -> error result listing the tool names
  tool.invoke(call)
    ToolError, ValidationError -> error result with the message
    any other exception        -> propagates (a bug)
  shorten the result text

after_tools: AI messages since the last human message >= max_steps -> end, else "model"
```
`build_agent` sets LangGraph's `recursion_limit` to `2 * max_steps + 5`.

**`edit_file`**
```
read the file without translating line endings
eol = "\r\n" if the file contains it, else "\n"
convert old_text and new_text to eol
matches = number of positions where old_text starts, overlaps included
  empty old_text -> ToolError
  not exactly 1  -> ToolError "found N matches, need exactly 1"
replace, write back without translating (untouched lines stay as they were)
```

**Docker**
```
start:
  docker run -d --rm --name mini-harness-<random> --label mini-harness
    --memory 1g --cpus 2 --pids-limit 256 --tmpfs /output:size=10m
    --mount type=bind,"source=<workspace>",target=/workspace --workdir /workspace
    [--network none] <image> bash -c "while true; do sleep infinity; done"
  failure -> SandboxStartError with docker's message
  yield; finally: docker rm -f <name>

run: docker exec -i <name> bash -c SCRIPT bash <timeout>, with the command sent on stdin
  SCRIPT:
    find /output -mindepth 1 -delete
    cat >/output/command || exit 1
    timeout -k 2 "$1" bash /output/command >/output/result 2>&1 </dev/null
    code=$?
    kill -9 -1          # stop everything the command left running
    cat /output/result
    exit $code
  decode as UTF-8, replacing bad bytes
  timed_out = exit code is 124 or 137, and at least <timeout> seconds passed
  not timed out -> add docker's own stderr, so a dead container is visible
```
Output goes to a small in-memory disk first. That caps endless output and stops background processes from blocking.
Anything a command leaves running is stopped when it ends, so a noisy or stubborn process can't break later commands. The container's main process is a bash loop, because PID 1 survives `kill -9 -1`.
Docker's absolute path is looked up once, in absolute PATH folders only, skipping the current folder. Otherwise a command could plant a `docker.exe` in the workspace that Windows would run on the host.
The command goes through stdin because Windows rejects command lines over about 32,000 characters (tested: 200 KB works this way).

---

# Slices

Each slice runs end to end. Write the tests first, see them fail, then implement.
**Build slices 1 to 3, stop and show you the diff. Then 4 and 5, and stop again.**

## Task 1: slice 1, chat with a model (about 200 lines)

**Files:** `pyproject.toml`, `cli.py`, `agent/*`, `model/openrouter.py`, `terminal/*`, `tests/fakes.py`, `tests/test_cli.py`, `tests/agent/test_loop.py`, `tests/terminal/test_chat.py`

**Produces:** `Model`, `model_step`, `build_agent(model, prompt)`, `system_prompt()`, `openrouter_model(model_id)`, `run_turn`, `chat`, `Renderer`, `ScriptedModel(replies)` which records the messages it receives. Slice 2 adds the `tools` and `max_steps` parameters; slice 4 adds `network` to `system_prompt`.

- [x] Create the worktree and project. Add the `docker` pytest marker with `addopts = "-m 'not docker'"`.
- [x] Write failing tests:
  - `test_direct_answer_ends_turn`: one reply `"hi"`; the last message is `"hi"` and the model was called once.
  - `test_system_prompt_is_sent_first`: the first message received is the prompt given to `build_agent`, and it isn't stored in the state.
  - `test_memory_across_turns`: the second turn's input contains the first question and answer.
  - `test_empty_reply_is_reported`: reply `""`; output contains `(no reply)`.
  - `test_chat_stops_on_exit_and_end_of_input`
  - `test_missing_workspace_is_rejected` and `test_missing_openrouter_key_is_rejected`: exit code 2, and the message names the folder or variable.
  - `test_piped_output_accepts_emoji`: run as a subprocess with stdout piped and `PYTHONIOENCODING=cp1252`; printing an emoji after `cli.use_utf8_output()` exits 0.
- [x] Implement. `cli` flags: `--workspace` (required), `--model` (required unless the `MODEL` environment variable is set), `--max-steps 30`, `--network`, `--image python:3.13-slim`, optional `task`. Add each flag in the slice that first uses it. Ctrl+C exits with code 130 and no traceback.
- [x] **Verify live:** `uv run mini-harness --workspace ./demo --model <id> "say hello"` streams a reply and prints token counts.
- [x] Commit: `feat(mini-harness): chat with an OpenRouter model`

## Task 2: slice 2, the ReAct loop, with read-only file tools (about 200 lines)

**Files:** `agent/steps.py`, `agent/graph.py`, `model/openrouter.py`, `cli.py`, `terminal/render.py` (all modified); `workspace/paths.py`, `tools/errors.py`, `tools/registry.py`, `tools/filesystem/tools.py` (new); matching tests

**Produces:** `tool_step`, `run_call`, `after_model`, `after_tools`, `shorten`, `Workspace`, `ToolError`, `file_errors`, `ToolContext(workspace)`, `build_tools`. Slices 4 and 5 add fields to `ToolContext`.

- [x] Write failing loop tests, using `ScriptedModel` and small test tools:
  - `test_tool_result_goes_back_to_model`: call, then answer; the model's second input ends with the tool result.
  - `test_calls_run_in_order`: two calls in one reply give two results, in the same order.
  - `test_model_recovers_from_tool_error`: a `ToolError` becomes a result with `status="error"`, and the loop continues.
  - `test_unknown_tool`, `test_arguments_fail_validation`, `test_malformed_json_arguments`: each call gets exactly one error result with its id.
  - `test_bug_in_tool_propagates`: a `KeyError` inside a tool is raised.
  - `test_step_limit_stops_after_tool_results`: `max_steps=2` with endless calls gives 2 model calls; the last message is a tool result, and the output says the limit was hit.
  - `test_step_limit_resets_each_message`
  - `test_long_result_is_shortened`: 50,000 characters in; result is near 20,000, keeps the start and end, and includes a note.
- [x] Write failing file tests on a temp folder:
  - `test_resolve_rejects_escapes`: `../x`, an absolute path outside, and a symlink pointing outside all raise `OutsideWorkspaceError`. Skip the symlink case only if Windows refuses to create one.
  - `test_read_file`, `test_list_files_marks_folders`
  - `test_unreadable_files_are_tool_errors`: missing file, folder and binary file each raise `ToolError`.
- [x] Implement.
- [x] **Verify live:** put a text file in `./demo` and ask "what files are here and what do they say?". `list_files` and `read_file` show as steps before the answer.
- [x] Commit: `feat(mini-harness): ReAct loop with read-only file tools`

## Task 3: slice 3, write and edit files (about 120 lines)

**Files:** `tools/filesystem/tools.py`, `tools/registry.py` (modified); `tools/file_edit/tool.py` (new); matching tests

**Consumes:** `Workspace.resolve`, `file_errors`, `ToolError`. **Produces:** `write_file`, `edit_file_tool`, `replace_once`.

- [x] Write failing tests:
  - `test_write_creates_folders_and_uses_unix_newlines`: the bytes on disk contain no `\r`.
  - `test_write_outside_workspace_is_tool_error`
  - `test_edit_replaces_single_match`
  - `test_edit_needs_exactly_one_match`: 0 and 2 matches raise `ToolError` naming the count, and the file is unchanged.
  - `test_edit_rejects_empty_old_text`
  - `test_edit_keeps_windows_newlines`: a multi-line `old_text` with `\n` matches a `\r\n` file, and the result is still `\r\n`.
  - `test_edit_leaves_other_lines_alone`: in a file with mixed line endings, the untouched lines are byte-identical.
- [x] Implement.
- [x] **Verify live:** ask it to create `notes.md` with three bullets, then change the second one.
- [x] Commit: `feat(mini-harness): write and edit files`
- [x] **STOP: show the diff and wait for your review.**

## Task 4: slice 4, bash in Docker (about 200 lines)

**Files:** `sandbox/base.py`, `sandbox/docker/container.py`, `tools/bash/tool.py` (new); `tools/registry.py`, `agent/prompt.py`, `cli.py`, `tests/fakes.py` (modified); matching tests

**Produces:** `Sandbox`, `CommandResult`, `docker_sandbox`, `bash_tool`, `FakeSandbox(result)`, `ToolContext.sandbox`.

- [x] First, in its own commit, fix the leftovers from the slice 3 review: overlapping matches in `replace_once`, and a clear "is a folder" error in `write_file` and `edit_file`.
- [x] Write failing offline tests:
  - `test_bash_reports_exit_code_and_output`: exit code 3 is a normal result, not an error.
  - `test_bash_timeout_is_tool_error`: includes the output so far.
  - `test_bash_rejects_timeout_out_of_range`: 0 and 601 fail validation.
- [x] Write failing Docker tests:
  - `test_files_are_shared_both_ways`, `test_starts_in_workspace`, `test_exit_code`
  - `test_timeout_kills_command`: `sleep 60` with a 2s timeout returns within 10s with `timed_out`, as does a command that ignores the normal stop signal.
  - `test_endless_output_is_capped`: `yes` returns at most 10 MB, and the next command works.
  - `test_very_long_command_runs`: a 100,000-character command works.
  - `test_background_process_does_not_block`: `sleep 30 & echo started` returns within 5s.
  - `test_no_network_by_default`
  - `test_host_keys_are_not_visible`: set `OPENROUTER_API_KEY` on the host; `env` in the container doesn't show it.
  - `test_container_removed_after_exit_and_after_error`
  - `test_bad_image_reports_docker_message`
- [x] Implement. The prompt tells the model that commands start in `/workspace`, file tools use paths relative to it, `cd` doesn't persist, and whether network is on.
- [x] **Verify:** `uv run pytest -m docker`. Live: "write fizzbuzz.py, run it, and fix any errors". Afterwards, `docker ps -a --filter label=mini-harness` is empty.
- [x] Commit: `feat(mini-harness): run bash in a Docker container`

## Task 5: slice 5, web search and README (about 120 lines)

**Files:** `tools/web_search/tool.py`, `README.md` (new); `tools/registry.py`, `cli.py`, `tests/fakes.py` (modified); matching tests

**Produces:** `SearchClient`, `web_search_tool`, `FakeSearch(response or error)`, `ToolContext.search`.

- [x] Write failing tests:
  - `test_results_show_title_url_and_snippet`, `test_max_results_is_passed_on`
  - `test_no_results_says_so`
  - `test_search_failures_are_tool_errors`: usage limit, bad request, forbidden, Tavily's own `TimeoutError`, and `requests.RequestException`.
  - `test_invalid_key_propagates`: the model can't fix a wrong key, so the session ends with the error.
  - `test_missing_tavily_key_is_rejected`: checked at start-up.
- [x] Implement.
- [x] Write the README: setup, flags, a map of the loop, how to add a tool, and the risks from spec section 6.
- [x] **Verify live, the full task:** "Search for the latest Python release, write a script that prints its version and release date, run it, then edit it to print in upper case and run it again."
- [x] Copy the spec and this plan into `mini-harness/docs/`.
- [x] Commit: `feat(mini-harness): web search and README`
- [x] **STOP: final report (CLAUDE.md section 8) and diff.**

---

## Spec coverage

| Spec section | Slice |
|---|---|
| Loop, limit, memory, bad tool calls, output size | 1, 2 |
| Streamed output, chat and one-shot | 1 |
| File tools, path safety, line endings | 2, 3 |
| Bash, container lifecycle, network, secrets | 4 |
| Web search | 5 |
| Full live task | 5 |

## Open risk

- After a malformed tool call, the bad JSON stays in the history that goes back to the provider. Some providers may reject it. Offline tests can't show this, so if it happens live, the session ends with the provider's error and we decide on a fix then.
