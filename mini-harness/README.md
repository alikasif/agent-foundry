# mini-harness

A small terminal agent. You type a task, a model on OpenRouter works on it with
six tools, and you watch each step. The loop is written by hand with LangGraph,
so you can read all of it in a few files.

The agent can read, write and edit files in one folder (the workspace), run
shell commands in a Docker container, and search the web.

## What you need

- [uv](https://docs.astral.sh/uv/) and Python 3.13
- Docker, running (commands run in a `python:3.13-slim` container)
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
| `--max-steps N` | Most model calls per message. Default 30. |
| `--network` | Let shell commands use the network. Default off, which also means no `pip install`. Web search works either way. |
| `--image NAME` | Docker image for commands. Default `python:3.13-slim`. |
| `task` | One task to run, then exit. Without it you get a chat. |

## The six tools

| Tool | What it does |
|---|---|
| `read_file` | Read a text file. |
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

## How the loop works

Read these in order, in `src/mini_harness/`:

1. `cli.py`: reads the flags and keys, starts the container, wires everything.
2. `terminal/chat.py`: sends your message to the agent and prints what happens.
   `terminal/render.py` does the printing: streamed text, steps, token totals.
3. `agent/graph.py`: the loop itself. Two nodes, model and tools, joined by routing.
4. `agent/steps.py`: what each node does. The model replies; if it asked for
   tools they run and the model is called again; otherwise the turn ends.
   It also holds the step limit and the cap on result size.
5. `agent/prompt.py`: the system prompt. `model/openrouter.py`: the model, with
   the tools bound to it.
6. `tools/registry.py`: the list of tools the model is given.
7. `tools/<name>/`: the code of each tool (`read_file`, `write_file` and
   `list_files` share `tools/filesystem/`). `tools/errors.py` has `ToolError`,
   the failure the model is allowed to see.
8. `sandbox/docker/container.py`: the container behind `bash`.

## Add a tool

1. Make a folder `src/mini_harness/tools/<name>/` with an `__init__.py` and a
   `tool.py`. In it, write a function that returns a LangChain tool (see
   `tools/bash/tool.py` for a short one). Raise `ToolError` for failures the
   model can act on; let real bugs propagate.
2. Add one line to `build_tools` in `tools/registry.py`.
3. If the tool needs something new from outside (a client, a folder), add a
   field to `ToolContext` in the same file and pass it in from `cli.py`.
4. Add tests under `tests/tools/<name>/`, which mirror the source.

## Add a sandbox

`bash` only needs a `Sandbox` (see `sandbox/base.py`): a class with
`run(command, timeout)` that returns a `CommandResult`. Put yours in its own
folder under `sandbox/`, then use it in `cli.py` in place of `docker_sandbox`.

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
  spellings such as `.git.` and `.git::$DATA`.
- The check runs once, at start-up. `bash` can create a `.git` during a session
  (for example with `git init`). Look for one before you run git in the
  workspace, because the agent could have set up `core.fsmonitor` or a hook in it.
- Any file the agent reads is sent to the model provider. Keep secrets out of
  the workspace.
- `web_search` queries leave your machine even when `--network` is off, so a
  query can carry anything the agent has read from the workspace.
- Code the agent writes is isolated only while it runs in the container. Review
  it before running it on your machine.
- Tool use varies by model. Pick one that OpenRouter lists as supporting tools.
- Long sessions can outgrow the model's context, because there is no
  compaction.
- Memory is kept only while the program runs. When you exit, the conversation
  is gone.
- Background processes started by a command are stopped when that command ends.
- The container is removed when the program ends. A second Ctrl+C during that
  clean-up, or closing the window, can leave it running. List it with
  `docker ps -a --filter label=mini-harness` and remove it with
  `docker rm -f NAME`.
- Tool calls run only when the reply's finish reason is `tool_calls` or `stop`.
  A reply cut off by the output limit, or ended any other way, gets an error
  result for each call instead. Only a provider that wrongly reports one of those
  two reasons for an unfinished reply still gets its half-written call run.
- In a file with mixed line endings (some `\n`, some `\r\n`), an `edit_file`
  that spans several lines fails with "found 0 matches" when the lines it
  matches end in a plain `\n`, instead of changing the wrong thing.
