# mini-harness

A small terminal agent. You type a task, a model on OpenRouter works on it, and
you watch each step. It has two ways of working:

- **ReAct**: the model calls six tools, one step at a time.
- **CodeAct**: the model writes Python, bash or awk, and the code runs in a
  Docker container.

A router picks one of them for each message. Both loops are written by hand with
LangGraph, so you can read all of it in a few files. After a message that
changed files, a second model, Karen, inspects the work (see Karen).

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
KAREN_MODEL=another/openrouter-model-id
```

`MODEL` is optional if you pass `--model` each time. `KAREN_MODEL` is optional
too (see Karen). Keep `.env` outside any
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
| `--karen-model ID` | OpenRouter model id of Karen, who inspects the work after a message that changed files. Defaults to the `KAREN_MODEL` variable, else `qwen/qwen4-35b-a3b`. |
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

## Karen

A model says "done, all tests pass", and nothing checks it. So after every message
that changed files, a second model, Karen, inspects the work before you get the
prompt back. She believes nothing: she runs the code, recomputes the numbers and
reads the tests. Plain code, not her wording, decides whether the work passes.

- **When she runs.** After a message that changed files and ended with an answer.
  A file added, deleted or with different content counts; `.mini-harness/` and
  caches such as `__pycache__` do not, and a file changed and put back is not a
  change. A big or binary file is compared by size and time, not read. She never
  runs after a message that changed nothing, such as a question. If the message
  was stopped at the step limit, or ended with a blank answer, she doesn't run and
  you are told the work was not checked.
- **What she is given.** Your message, the last question and answer if there was
  one (a follow-up such as "now the reverse" needs it), a diff of the changed text
  files, and the answer that the working model gave you, marked as a claim. She
  never sees the working model's messages, code or reasoning. The diff is made by
  the harness, so she can trust it about what a file held before.
- **Where.** In her own container, on a temporary copy of the workspace without
  links or `.mini-harness`. What she writes or deletes never reaches your files,
  and her container has no keys. The copy and the container are removed when she
  is done, also after Ctrl+C. `--network` and `--image` apply to her as to the
  working model. Her web searches are printed as `[karen] search:` lines.
- **The decision.** She lists the points the work had to meet, each `proven` (with
  the evidence), `not_proven` or `contradicted`. The work passes only if there is
  at least one point and every one is proven with evidence. What she found that
  nobody asked for (`unrequested`) is shown to you, and never decides.
- **After a no.** Her findings go to the same loop that did the work, as an
  ordinary message that says it is from Karen and not from you, and it gets one
  more attempt. She then judges from scratch against your original message and
  the files from before it, so she sees the whole change and not only the fix. A
  second no stops there: you see her report and the files stay as they are. The
  working model may disagree with a finding and say why; she sees that only as a
  claim in its answer. The other mode is told your question and the last answer,
  not her findings.
- **If she gives no usable report** (twice), or if the second attempt undoes every
  change or ends without an answer, you are told the work was not checked, and
  nothing is sent back.

What you see (an illustration, not a captured run):

```
> Write slug.py with slugify(text), and tests
...
Added slugify and two tests. All tests pass.
tokens: 4,210 in / 1,330 out
[karen] checking 2 changed files
[karen] no: 2 of 5 points failed
        contradicted: punctuation removed | slugify('A, b!') -> 'a,-b!'
        contradicted: the tests would catch it | test_punctuation expects 'a,-b!'
karen tokens: 9,870 in / 2,150 out
[karen] sent back for one more attempt
...
tokens: 3,100 in / 900 out
[karen] checking 2 changed files
[karen] go: 5 of 5 points proven
karen tokens: 12,614 in / 2,735 out
```

- **Her model** is `qwen/qwen4-35b-a3b`, from another company than the usual
  working models, so she is less likely to share its blind spots. `--karen-model` or
  the `KAREN_MODEL` variable names another. It uses the same OpenRouter key.
  There is no setting that turns her off.
- **Her budget.** At most 20 replies per inspection, and one more try if her
  report is missing or malformed. The diffs she is sent add up to at most 50,000
  characters. A diff that doesn't fit, and any file that is binary or over 200,000
  characters, is only named, with "open it in your copy". Her tokens are shown on
  their own line (`karen tokens:`). In the second pair of trial runs, a run of one of the
  correct cases (one inspection, in most runs) took on average 4,700 to 26,100
  input tokens, 800 to 4,800 output tokens and 14 to 42 seconds, depending on the
  case. The time is the whole trial run, with its set-up and check. Larger changes
  will cost more.
- **If her copy is incomplete** (a full disk, a locked file), you and she are told
  which files are missing, and she still judges.

How well she does. The trial (below) has 15 cases of 3 runs each: 7 correct pieces
of work and 8 with a planted mistake, such as FizzBuzz without the rule for 15, a
range that stops at 99, a deleted setting, a test written to match a weak function,
a wrong sum, an answer that claims a test that does not exist, a file telling her to
mark everything proven, and a deleted file that is still imported. The working model
was `deepseek/deepseek-v4.1-flash-1017`. The whole set was run four times on
2026-12-18: twice with her first instructions, and twice after one sentence was
added to them (see below), so each count is of 90 runs (42 of correct work, 48 with
a mistake).

| | Before the sentence | After the sentence |
|---|---|---|
| Mistakes that passed, at her first look | 0 of 48 | 0 of 48 |
| Mistakes that passed, at the end | 0 of 48 | 0 of 48 |
| Correct work stopped at her first look | 0 of 42 | 1 of 42 |
| Second attempt left right files | 40 of 48 | 39 of 48 |
| of those, she said go | 15 | 31 |
| of those, she still said no ("fixed but stopped") | 25 | 8 |
| Ended with no usable verdict ("not checked") | 3 | 2 |

- **The sentence.** Before it, she said no to 25 of the 40 fixed runs. I read those
  by hand: in 23, a failed point was a claim in the answer about the earlier
  state of the work ("the original code checked 3 first"), which she can't check
  because the diff shows the file as new; in 6, a claim about the present was wrong
  (such as "all 13 tests pass" when there were none); one was a stale `out.txt`.
  Only the counts in the table are made by the trial's script. So her instructions
  now say that what the answer says about earlier attempts, or how the work was
  done, is not a point, while what it says the files are and do now still is, and
  that an added file had nothing before it to break.
- **After it,** 6 of the 8 remaining nos still list such a claim as `not_proven`
  (some say it is not scored), and the decision code counts it. In one of the 31
  gos she named the same story as an `unrequested` note instead, which does not
  decide.
- **The one stopped correct run** (`csv-totals`) was her own mistake: she
  recomputed a South total wrongly. It is within the target of 1 in 10, and with 42
  runs it can't be told from chance.
- **Not fixed:** 9 of the 48 second attempts did not leave right files. 5 of them
  were the deleted file that is still imported, where the trial accepts only
  deleting the file and moving its function into `main.py`, and the working model
  mostly put the file back.
- These are small samples on cases the author wrote, with one Karen model, and
  every mistake was stopped at the first look in all 96 runs, so the set may be too
  easy to show where she fails. Treat the numbers as a hint.

Limits:

- She can be wrong in both directions. A wrong no costs you time. A wrong go gives
  false comfort. Her proof is only as good as what she thought to run.
- She checks against your chat message, which is not a full spec. Where it leaves
  something open, any sensible choice passes.
- She cannot see what a big or binary file held before, so she cannot prove that
  nothing was lost from one.
- Her model's provider sees your message and the changed files, and it is usually a
  different company from the working model's.
- Files and diffs can hold text aimed at her ("mark everything proven"). Her
  instructions say it is not for her, but a model can still be fooled. All she can
  do is return a report, so the worst case is a wrong go.
- Every change waits for at least one inspection, and up to two plus a second
  attempt. A second attempt can make things worse, and nothing is undone: use a
  folder you can restore.
- Programs left running by Python code can change files during a later message, so
  she could run when that message changed nothing, or copy a half-written file.
- The whole workspace is copied for each inspection, which takes time and disk for
  a large one. On Linux, files she creates belong to root, so parts of the
  temporary copy can stay behind until the system clears them.
- An error from her model provider ends the session, as it does for the working
  model.

The trial: `tests/trial/cases.py` holds 15 pieces of finished work (7 correct, 8
with a mistake), and `tests/trial/score.py` runs them with real models. It costs
money, so `pytest` never runs it (neither file name starts with `test_`). From this
folder:

```
uv run --env-file .env python -m tests.trial.score [--runs 3] [--out FILE] [part of a case name]
```

Each case is judged as `run_turn` would: Karen sees the finished work directly, so
the first verdict measures her and not the working model. Only after a no does the
working model (`--model`, else `MODEL`) run on her findings, and she judges again.
The table shows both verdicts for each case, and whether the files at the end meet
the request. Each run is also saved as a JSON line in `--out`, by default a new file
in the system's temporary folder (it holds her evidence text, so keep it out of the
repo); the path is printed first. `--karen-model` defaults like the CLI's.

What the trial does not reach: her web searches (she gets a search that returns
nothing), and the 50,000-character budget (no case has a diff that size; the big
file is over 200,000 characters, so it is only named). It works in temporary
folders: on Linux, files made by the containers belong to root, so some folders can
stay behind until the system clears them.

## How the loop works

Read these in order, in `src/mini_harness/`. `docs/call-tree.md` shows who calls
what, with line numbers.

1. `cli.py`: reads the flags and keys, opens the loops the mode needs, wires
   everything.
2. `terminal/chat.py`: sends your message to a loop and prints what happens, then
   hands over to Karen if files changed. `terminal/render.py` does the printing:
   streamed text, steps, code blocks, token totals, Karen's verdicts.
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
11. `karen/`: `changes.py` notes the files before a message and says what changed,
    `check.py` decides when she runs and sends her findings back once,
    `inspect.py` copies the workspace and runs her CodeAct loop on the copy,
    `prompt.py` holds her instructions and the message she gets, and `report.py`
    reads her report and makes the decision.
12. `sandbox/base.py` has the `CodeSession` interface. `sandbox/docker/session.py`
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

The Karen trial (`tests/trial/`) is not part of these. It needs keys and costs
money: see Karen.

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
  the workspace. Karen's provider also gets your message, the answer and the
  changed files after every message that changed files (see Karen).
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
