# mini-harness

A small terminal agent. You type a task, a model on OpenRouter works on it, and
you watch each step. It has two ways of working:

- **ReAct**: the model calls six tools, one step at a time.
- **CodeAct**: the model writes Python, bash or awk, and the code runs in a
  Docker container.

A router picks one of them for each message. Both loops are written by hand with
LangGraph, so you can read all of it in a few files.

The agent can read, write and edit files in one folder (the workspace), run
shell commands or code in a Docker container, and search the web.

## What you need

- [uv](https://docs.astral.sh/uv/) and Python 3.13
- Docker, running (commands and code run in a `python:3.13-slim` container)
- An [OpenRouter](https://openrouter.ai) API key, and a model it lists as
  supporting tools
- A [Tavily](https://tavily.com) API key, for web search

## Setup

From this folder, create a file named `.env` (it is git-ignored):

```
OPENROUTER_API_KEY=your-openrouter-key
TAVILY_API_KEY=your-tavily-key
MODEL=an/openrouter-model-id
```

`MODEL` is optional if you pass `--model` each time. Keep `.env` outside any
folder you give the agent, because the agent can read the whole workspace and
everything it reads goes to the model provider.

```
uv sync
uv run --env-file .env mini-harness --workspace path/to/folder
```

The folder must not contain a `.git` anywhere inside it (see Risks and limits).
This starts a chat. Type a message, and type `exit` (or end the input) to leave.
Ctrl+C stops the current reply and exits. To run one task and exit, add it at
the end:

```
uv run --env-file .env mini-harness --workspace path/to/folder "list the files here"
```

## Options

| Flag | What it does |
|---|---|
| `--workspace FOLDER` | The folder the agent works in. Required. |
| `--model ID` | OpenRouter model id. Defaults to the `MODEL` variable. |
| `--max-steps N` | Most model calls per message. Default 30. The routing call is not counted. |
| `--mode MODE` | `auto`, `react` or `codeact`. Default `auto`: the model picks ReAct or CodeAct for each message. The other two always use that loop. |
| `--network` | Let shell commands and code use the network. Default off, which also means no `pip install`. Web search works either way, in both modes. |
| `--image NAME` | Docker image for commands and code. Default `python:3.13-slim`. For CodeAct it needs `python3`, plus `bash` and `awk` for blocks in those languages. |
| `task` | One task to run, then exit. Without it you get a chat. |

## Modes

- **ReAct** is good at one action at a time: reading or editing a file, running
  one command, looking things up on the web, answering a question.
- **CodeAct** is good at work a program does well: calculating, going through
  data or many files, combining results. One block can loop and keep data in
  variables, so the data need not pass through the model.
- **auto** (the default): before each message, one short call to the same model
  reads it, and the last question and answer, and replies `tools` or `code`. Any
  other reply means ReAct. `--mode react` or `--mode codeact` skips the call and
  always uses that loop.

The choice lasts one message; the next is routed again. A wrong choice is not
fatal: ReAct can run scripts through `bash`, and CodeAct can read, write and
search. Each loop keeps its own history. After a message, the question and the
final answer are copied to the other loop, without tool calls, code or results.
In auto, both prompts also say that some earlier answers were worked out in the
other mode, so the model relies on them. If a message is stopped at the step
limit, the other loop is told there was no answer.

Each message in auto costs one extra short call, even a greeting. A task cannot
switch mode halfway.

Measured on 2026-12-17 with one model, three runs each (token figures are
averages per run):

| Task | Mode | Right | Input tokens | Output tokens |
|---|---|---|---|---|
| Top three orders per region, 5,000-row CSV | ReAct | 36 of 36 orders | 11,088 | 1,322 |
| | CodeAct | 36 of 36 orders | 2,280 | 509 |
| Latest versions of five libraries, checked against PyPI | ReAct | 15 of 15 | 52,032 | 2,139 |
| | CodeAct | 14 of 15 | 64,907 | 3,887 |

- Computing: CodeAct gave the same answers for about a fifth of the input tokens.
- Web lookups: ReAct did better. It made 9 to 15 searches per run, CodeAct 26 to
  42. So the router sends lookups to ReAct.
- In auto, five chats of four messages (edit, compute, look up, compute again)
  went to the expected mode and gave the right answer in 20 of 20 turns.
- These are small samples on tasks the author chose, with one model. Treat them
  as a hint.

What you see:

````
> Find the three most expensive orders in each region
[mode] codeact
thinking...
I'll load the export and take the top three per region.
```python run
import csv
...
```
[run] python, 6 lines
      stdout: region  order_id  total | East  13219  8995.48 | ...
The three largest orders in each region are: ...
tokens: ...
````

- `[mode] react` or `[mode] codeact`: the router's choice. Only in auto.
- `thinking...`: the model is reasoning before its reply (CodeAct only). The
  reasoning is not shown. Dim in a terminal.
- `[run] python, 6 lines`: a block starts. Below it come `stdout:`, `stderr:`
  and `exception:` (the last line of the traceback), each cut to 80 characters,
  or `(no output)`.
- `search: query`: the code made a web search.
- `[not run] reason`: a block was not run, or a reply ran nothing, with the
  reason.
- A block that calls `FINAL` shows the answer in place of those lines.
- The last line, `tokens: N in / N out`, includes the routing call.

## The six tools (ReAct)

| Tool | What it does |
|---|---|
| `read_file` | Read a text file, or part of one: `start_line` (from 1) and `max_lines`. |
| `write_file` | Create a file or replace it; makes missing folders. |
| `list_files` | List one folder. |
| `edit_file` | Replace one piece of text that appears exactly once. |
| `bash` | Run a shell command in the container; the workspace is `/workspace`. |
| `web_search` | Search the web through Tavily: title, URL and snippet per result. |

File tools only reach inside the workspace, and take paths relative to it: a
path with a drive or root (`C:\x`, `\\server\share`, `/x`) is refused. A tool
failure (a missing file, a timeout, a search limit) goes back to the model as a
result, so it can try something else. A rejected OpenRouter or Tavily key is
different: the model can't fix it, so the session ends with the error.

## Long results

A long result is not lost. The model is shown its start and its end, and the
text is saved to a file in the workspace:

```
... [48,210 characters cut; saved in .mini-harness/outputs/3.txt] ...
```

- **When.** A ReAct tool result over 20,000 characters, a CodeAct answer over
  20,000, and each of a CodeAct block's `stdout`, `stderr` and exception over
  4,000. The container sends at most 200,000 characters of each, so above that
  CodeAct still loses the middle: code that expects more should write a file.
- **Reading it back.** Both loops use the same folder and numbering (1, 2, 3...
  for each run), so either can read what the other saved. ReAct calls
  `read_file` with the path, CodeAct code or `bash` opens it. The model sees the
  path in the note.
- **`read_file` in parts.** `start_line` (the first line is 1) and `max_lines`
  (at least 1, optional) choose the lines. A file that fits in 20,000 characters
  is returned whole, as before. A bigger one comes in parts of whole lines, each
  ending in `[lines 1 to 812 of 5,000; go on with start_line=813]`. A part never
  exceeds the limit, so it is never saved again. A start line past the end is an
  error that gives the number of lines. A single line longer than a part is cut
  by characters, and its note points to `bash`.
- **Where, and when it is deleted.** In `.mini-harness/outputs/`, which is
  deleted when the program exits and at start-up (a crash can leave files
  behind). `.mini-harness/` goes too if that leaves it empty; anything else in it
  stays. Links are refused: if `.mini-harness` or `outputs` is a link, or
  something else that stops it being cleared, the program does not start and says
  why. If clearing fails at exit, it prints a warning and exits as usual. Files
  the container made there can block the next start, and on Linux removing them
  may need `sudo`.
- **A gap on Linux.** The check for a link and the write or delete that follows
  are two steps. Hostile code in the container that swaps in a link at the right
  moment can still get a numbered file written, or a file deleted, outside the
  workspace. `write_file` has the same gap. It needs code that keeps running
  after its block, or a container that outlives the program.
- **If saving fails** (full disk, no permission, a file or link in the way), the
  result is cut as before, with no path.

## How a CodeAct block works

The model writes a fenced block whose first line is ` ```python run `,
` ```bash run ` or ` ```awk run `.

- **The `run` marker.** Only blocks marked `run` are executed. Any other block is
  an example. A longer fence (four backticks, or `~~~`) lets code contain
  ` ``` `. A reply with no `run` block is the final answer.
- **Several blocks in one reply** run in order. Their results go back to the
  model in one message.
- **What the model sees** is the `stdout`, `stderr` and exception of each block,
  each cut to 4,000 characters (the start and the end are kept, and the text
  is saved: see Long results).
- **Variables.** Python keeps its variables, imports and functions between blocks
  and between your messages, until the session is restarted or the program ends.
  bash and awk start fresh each time; files in `/workspace` stay. Code starts in
  `/workspace` and reads and writes it directly: the file tools are not used.
- **`FINAL(answer)`** is a Python function. It ends the block, skips the blocks
  after it, and makes `answer` the answer to you. What the block printed is shown
  above the answer. `except Exception` cannot catch it. You see both in full (up
  to 200,000 characters each); the conversation keeps a copy cut to about 20,000,
  and the whole answer is saved.
- **`web_search(query, max_results=5)`** is a Python function. It returns a list
  of dicts with `title`, `url` and `content`. `max_results` is 1 to 10, and a
  query is at most 1,000 characters. It raises `SearchError` if the search fails
  or a limit is broken. At most 20 searches per block. It works with the network
  on or off, and from threads, but not from other processes (a `Pool` worker
  gets a `SearchError`). The time a search takes does not count towards the
  block's time limit.
- **Time limit.** A block may run 60 seconds. Add `timeout=N` to the first line,
  as in ` ```bash run timeout=300 `, for up to 600. A bash or awk block that
  runs over is stopped, the result says so, and Python's variables stay. A
  Python block that runs over cannot be stopped from inside, so the container
  is removed: variables and installed packages are gone, and the result says
  so. The next block starts a new container. The same happens if the session
  dies, for example from running out of memory. Files in the workspace stay.
- **awk** gets no input unless its first line names a file, relative to the
  workspace: `# input: data.txt`.
- **Blocks that are not run.** A block that is not closed, or has an unknown
  option, is not run, and a cut-off reply runs nothing. The model is told why. It
  also gets one note after an empty reply, or after a reply that ends with an
  unmarked block just after code was run. The request stops the reply at
  `<execution>`, so the model cannot invent a result; if a provider ignores that,
  blocks after an invented result are not run.
- **The container.** CodeAct has its own container, started at the first block,
  with the same mount, limits, `--network` and `--image` as ReAct's, which starts
  at start-up. In auto both exist and share files, not processes.

## How the loop works

Read these in order, in `src/mini_harness/`. `docs/call-tree.md` shows who calls
what, with line numbers.

1. `cli.py`: reads the flags and keys, opens the loops the mode needs, wires
   everything.
2. `terminal/chat.py`: sends your message to a loop and prints what happens.
   `terminal/render.py` does the printing: streamed text, steps, code blocks,
   token totals.
3. `router/conversation.py`: holds the loops, picks one for each message, and
   copies the question and answer to the other. `router/choose.py` is the routing
   call.
4. `agent/graph.py`: the ReAct loop itself. Two nodes, model and tools, joined by
   routing.
5. `agent/steps.py`: what each node does. The model replies; if it asked for
   tools they run and the model is called again; otherwise the turn ends.
   It also holds the step limit and the cap on result size, which saves what it
   cuts. The model step is shared with CodeAct.
6. `agent/prompt.py`: the ReAct system prompt. `model/openrouter.py`: the model,
   with the tools bound to it, or a stop sequence.
7. `tools/registry.py`: the list of tools the model is given.
8. `tools/<name>/`: the code of each tool (`read_file`, `write_file` and
   `list_files` share `tools/filesystem/`). `tools/errors.py` has `ToolError`,
   the failure the model is allowed to see. `workspace/outputs.py` saves the long
   results and deletes them at exit.
9. `sandbox/docker/container.py`: the container behind `bash`.
10. `codeact/graph.py`: the CodeAct loop. Two nodes, model and code.
    `codeact/steps.py`: the code step runs the blocks in a reply and the loop goes
    on or ends. `codeact/blocks.py` finds the `run` blocks, `codeact/observation.py`
    builds what the model sees, `codeact/search.py` limits the searches of one
    block, and `codeact/prompt.py` is the system prompt.
11. `sandbox/base.py` has the `CodeSession` interface. `sandbox/docker/session.py`
    starts the container and the driver, sends blocks, answers searches, keeps the
    time limit and restarts the session. `sandbox/docker/driver.py` runs inside the
    container and runs each block.

## Add a tool

This is for ReAct. CodeAct has no tools: its code does the work itself.

1. Make a folder `src/mini_harness/tools/<name>/` with an `__init__.py` and a
   `tool.py`. In it, write a function that returns a LangChain tool (see
   `tools/bash/tool.py` for a short one). Raise `ToolError` for failures the
   model can act on; let real bugs propagate.
2. Add one line to `build_tools` in `tools/registry.py`.
3. If the tool needs something new from outside (a client, a folder), add a
   field to `ToolContext` in the same file and pass it in from `react_agent` in
   `cli.py`.
4. Add tests under `tests/tools/<name>/`, which mirror the source.

## Add a sandbox

`bash` only needs a `Sandbox` (see `sandbox/base.py`): a class with
`run(command, timeout)` that returns a `CommandResult`. Put yours in its own
folder under `sandbox/`, then use it in `react_agent` in `cli.py` in place of
`docker_sandbox`.

CodeAct needs a `CodeSession` instead: a class with `run(language, code, timeout,
search)` that returns a `CodeResult`, and keeps Python's variables between calls.
Use yours in `codeact_agent` in place of `docker_code_session`.

## Add a language

For CodeAct. Say the language is `lua`.

1. `sandbox/docker/driver.py`: write `run_lua(code, timeout) -> Outcome` and add
   it to `RUNNERS`. `run_bash` is the pattern for a program that runs once:
   `write_script`, then `run_program`.
2. `codeact/blocks.py`: add `"lua"` to `LANGUAGES`. It is used only to notice a
   block that was not marked `run`. A block marked `run` is passed on whatever
   its language.
3. `codeact/prompt.py`: name it in the sentence that lists the languages, and say
   whether it keeps state. The model knows only what the prompt says.
4. `cli.py`: the `--mode` help text names the languages.
5. `sandbox/docker/session.py`: no change for a language run with `run_program`.
   A language that runs inside the driver, as Python does, cannot be stopped by
   it, so `DockerCodeSession.run` would need to give it no grace period, like
   `python` (`grace = 0 if language == "python"`).
6. The image must hold the program, and the tests need cases in
   `tests/codeact/test_blocks.py`, `tests/codeact/test_prompt.py` and
   `tests/sandbox/docker/test_session.py` (needs Docker).

## Tests and checks

Run these from this folder:

```
uv run pytest              # offline: no keys, no Docker
uv run pytest -m docker    # needs Docker running; starts real containers
uv run pyrefly check       # types
uv run ruff check .        # lint
uv run ruff format .       # formatting
```

## Risks and limits

- There are no approval prompts. The agent can change or delete anything inside
  the workspace, so point it at a scratch folder or a copy.
- mini-harness refuses to start when the workspace holds a `.git` at any depth
  (a folder or a pointer file, any case), or when the workspace is itself
  inside a `.git` folder. It exits with an error that names the
  path it found, and starts no container. The reason: git runs what
  `.git/config` and `.git/hooks` name on your machine (`core.fsmonitor` is one
  way), and the agent's commands could change or delete those. Use a folder
  without `.git`, or a copy of the project with `.git` removed. It also refuses
  to start if a folder cannot be read, because it could not check it.
  Links and junctions are not followed, so a repository they point to outside
  the workspace is not looked for, and the container cannot reach it either.
- The check misses a bare repository (a folder such as `x.git/`, with no `.git`
  inside), and on Windows a repository in a folder whose name ends in a dot or a
  space.
- The file tools also refuse any path with a `.git` part, including Windows
  spellings such as `.git.` and `.git::$DATA`. CodeAct code writes workspace files
  directly, so this refusal does not apply to it.
- The check runs once, at start-up. `bash`, or CodeAct code, can create a `.git`
  during a session (for example with `git init`). Look for one before you run git
  in the workspace, because the agent could have set up `core.fsmonitor` or a hook
  in it.
- Any file the agent reads is sent to the model provider. Keep secrets out of
  the workspace.
- `web_search` queries leave your machine even when `--network` is off, so a
  query can carry anything the agent has read from the workspace. Code can search
  in a loop without the model writing each query, so it can carry workspace text
  out in many. Each query is printed as a `search:` line.
- Code the agent writes is isolated only while it runs in the container. Review
  it before running it on your machine.
- Tool use varies by model. Pick one that OpenRouter lists as supporting tools.
- Long sessions can outgrow the model's context, because there is no
  compaction.
- Long results are saved as files in the workspace, in `.mini-harness/outputs/`,
  until the program exits. Anything else that can read the workspace can read
  them, and a crash or a kill leaves them there until the next start.
- Memory is kept only while the program runs. When you exit, the conversation
  and Python's variables are gone.
- CodeAct depends on how well the model writes code. It was tried with one model.
  Printing too much still fills the conversation: each part of a result is cut to
  4,000 characters (the whole is saved to a file), but many blocks add up.
- Background processes started by a ReAct `bash` command are stopped when that
  command ends.
- In CodeAct, the programs a bash or awk block started are stopped when it ends,
  except one that calls `setsid`, which can outlive the block. Threads and
  programs started from Python are not stopped: they run until the session is
  restarted or the program ends. Output from a thread left running can appear in
  the output of the next block.
- Programs started by Python code keep running until the session ends, also
  during ReAct turns, and can change workspace files meanwhile.
- The containers are removed when the program ends. Pressing Ctrl+C twice in quick
  succession while one is being removed, or closing the window, can leave it
  running. List it with `docker ps -a --filter label=mini-harness` and remove it
  with `docker rm -f NAME`.
- Ctrl+C while code waits for a web search takes effect only when the search
  ends.
- Tool calls and code blocks run only when the reply's finish reason is
  `tool_calls` or `stop`. A reply cut off by the output limit, or ended any other
  way, gets an error result instead (for each call, or for the whole reply in
  CodeAct). Only a provider that wrongly reports one of those two reasons for an
  unfinished reply still gets its half-written call or block run.
- In a file with mixed line endings (some `\n`, some `\r\n`), an `edit_file`
  that spans several lines fails with "found 0 matches" when the lines it
  matches end in a plain `\n`, instead of changing the wrong thing.
