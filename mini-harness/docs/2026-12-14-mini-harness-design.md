# mini-harness: design

**Status:** approved and built 2026-12-14. Changes made during the build are listed in the plan. Size: **Large**.

**Once approved**
1. Save this as `docs/superpowers/specs/2026-12-14-mini-harness-design.md` in agent-home.
2. Write the program design (call tree, file list, signatures, pseudocode) and vertical slices in `docs/superpowers/plans/2026-12-14-mini-harness.md`.
3. Stop for your approval of that plan. Coding starts only after it.

You asked for design, then plan, so this document combines the product brief and architecture, and the plan combines program design and slices. That's two approvals instead of four.

## 1. Context

- **Problem:** you want to understand and own how an agent harness works. Ready-made harnesses hide the loop.
- **Outcome:** a small terminal agent whose every step you can read, run, test and extend.
- **Success**
  - The whole ReAct loop reads top to bottom in one small package (`agent/`).
  - Adding a tool means one new folder plus one registry line, with no change to the loop.
  - The loop and every tool can be tested offline, without API keys.
  - It finishes a real task: search the web, write a script, run it, fix it, report back.

**In scope**
- ReAct loop, OpenRouter models, streamed output
- Six tools: `web_search`, `read_file`, `write_file`, `list_files`, `edit_file`, `bash`
- Interactive chat and one-shot runs, with conversation memory within a session

**Out of scope for v1**
- Saved sessions, context compaction, subagents, MCP, planning, approval prompts, web UI

## 2. Decisions

| Topic | Choice | Why | Decided by |
|---|---|---|---|
| Loop | Hand-written LangGraph `StateGraph` | Every step visible; streaming and checkpoints come free | You |
| Bash | Docker container, workspace mounted | Commands can't reach the rest of the disk | You |
| Web search | Own tool using Tavily | Visible in the loop, swappable | You |
| Language | Python 3.13, uv | Installed; LangGraph needs 3.11+ | My call |
| Model client | `langchain-openrouter` (`ChatOpenRouter`) | LangChain docs say to use a provider package for OpenRouter, because `ChatOpenAI` drops its non-standard fields | My call |
| Tool step | Own code, not LangGraph's `ToolNode` | It's half of the loop you want to learn | My call |
| Container network | Off by default, `--network` turns it on | Limits what a bad command can send out. Cost: no `pip install` unless enabled | My call |
| Code location | `agent-foundry/mini-harness/` | Your new-repo rule; the name is free | My call |

**Loop approaches considered**
- **Hand-written LangGraph:** picked.
- **LangChain `create_agent`:** least code, but hides the loop.
- **Plain Python:** most transparent, but streaming and checkpoints would be ours to build.

`langgraph-sdk` is only a client for LangGraph's server, so we use the `langgraph` library.

## 3. Structure

```
mini-harness/
  pyproject.toml
  README.md
  src/mini_harness/
    cli.py                entry point: parse flags, wire the parts, start
    agent/                the ReAct loop
      prompt.py           system prompt
      steps.py            model step, tool step, routing
      graph.py            connects the steps into a graph
    model/
      openrouter.py       builds ChatOpenRouter with tools bound
    tools/
      registry.py         the list of available tools
      errors.py           ToolError: a failure the model should see
      web_search/         Tavily
      filesystem/         read_file, write_file, list_files
      file_edit/          edit_file
      bash/               runs a command through a Sandbox
    sandbox/
      base.py             Sandbox interface, CommandResult
      docker/             container implementation
    workspace/
      paths.py            keeps every path inside the workspace
    terminal/
      chat.py             chat loop and one-shot run
      render.py           prints tokens, tool calls and results
  tests/                  mirrors src/mini_harness/
```

**Allowed dependencies (no cycles)**
```
cli       -> everything
terminal  -> agent
tools     -> sandbox/base, workspace
agent     -> tools/errors only
model, sandbox, workspace -> nothing internal
```

**Where it extends**
- **New tool:** new folder under `tools/`, one line in `registry.py`.
- **New sandbox** (local, remote): new folder under `sandbox/` implementing `Sandbox`.
- **New model:** pass another OpenRouter model id. No code.

## 4. How it works

```
START -> model step -> tool calls? -- no --> END
             ^              | yes
             |              v
             +--- no --- tool step -> step limit reached? -- yes --> END
```

1. `cli` starts the container, builds the tools, binds them to the model and builds the graph.
2. Your message is added to the state.
3. **Model step:** sends system prompt + conversation to OpenRouter, appends the reply.
4. **Routing:** no tool calls means the turn is finished.
5. **Tool step:** runs the calls one at a time, in order, and appends one result per call.
6. Back to step 3 until the model answers or the step limit is hit.
7. On exit, the container is removed.

**What you see**
```
$ mini-harness --workspace ./demo --model <openrouter-model-id>
you> write fizzbuzz and run it
[step 1] write_file  path=fizzbuzz.py
         ok, 9 lines written
[step 2] bash  python fizzbuzz.py
         exit 0 | 1 2 Fizz 4 Buzz ...
[step 3] Done. fizzbuzz.py prints 1 to 100.
         tokens: 2,310 in / 184 out
you>
```
Adding a task in quotes at the end runs it once and exits.

**Interfaces** (exact signatures come in the plan)
- **Model:** anything that takes messages and returns an AI message. Tests pass in a scripted one.
- **Tool:** a standard LangChain tool, so argument schemas come from type hints.
- **Sandbox:** `run(command, timeout) -> CommandResult(exit_code, output, timed_out)`.

## 5. Behaviour

**Loop**
- Default limit: 30 model calls per user message. The count resets with each new message. It's checked only after the tool step, so no tool call is left without a result (providers reject such a history). You're told when the limit is hit.
- LangGraph's own recursion limit is set above ours, so ours always applies first.
- Memory uses LangGraph's `InMemorySaver`, and is lost on exit.

**Errors**
- **Expected tool failures** (file missing, no edit match, bad arguments, search failure, command timeout) go back to the model as error results, so it can correct itself.
- **Bad tool calls** also get an error result each: unknown tool name, arguments that fail validation, and malformed JSON. LangChain lists malformed calls separately (`invalid_tool_calls`), so routing must treat them as calls too. How `ChatOpenRouter` sends them back gets checked in the plan step.
- **A non-zero exit code** is a normal `bash` result, not an error.
- **Bugs in our code** are not caught. They surface with a traceback.
- **Model errors** are retried by the client, then end the session with the error. Ctrl+C also ends it.

**File tools**
- They run on the host but accept only paths relative to the workspace. Paths are fully resolved first, so `..`, absolute paths and symlinks can't escape.
- `edit_file` replaces exact text that must occur exactly once. Otherwise it fails and says how many matches it found.
- Windows line endings are matched as `\n` and restored on save. New files use `\n`, so scripts run in Linux.

**Bash**
- One container per session, with the workspace mounted at `/workspace`. Every command starts there, so relative paths mean the same thing to `bash` and the file tools. The system prompt tells the model this.
- The container is removed on normal exit, on Ctrl+C and after a crash.
- Files persist between commands; `cd` and shell variables do not.
- Default image `python:3.13-slim`, with memory, CPU and process limits.
- The timeout is enforced inside the container, so a hung command really is killed.
- Searching files is done with `grep` through `bash`, so there's no separate search tool.

**Output size:** long tool results are cut to a fixed size, with a note saying so.

**Secrets:** `OPENROUTER_API_KEY` and `TAVILY_API_KEY` come from environment variables on the host and are never passed to the container.

## 6. Risks to know about

- ⚠️ There are no approval prompts. The agent can change or delete anything **inside** the workspace, so point it at a scratch folder or a copy. It refuses to start in a folder that holds a `.git`.
- ⚠️ Any file the agent reads is sent to the model provider. Keep secrets out of the workspace.
- ⚠️ Code it writes is isolated only while it runs in the container. Review it before running it on your machine.
- Long sessions can outgrow the model's context, because v1 has no compaction.
- Tool use varies by model, so pick one that OpenRouter lists as supporting tools.

## 7. Verification

**Offline, no keys**
- Loop, with a scripted model: direct answer, one tool call, several calls in order, tool error then recovery, unknown tool, bad and malformed arguments, step limit and its reset, memory across turns.
- File tools, on a temp folder: path escapes, zero/one/many edit matches, Windows line endings.
- `bash` with a fake sandbox; `web_search` with a fake Tavily client.

**Needs Docker** (separately marked tests)
- Exit codes, timeout kills the process, files visible on both sides, no network by default, container removed after a normal exit and after an error.

**Live, by hand**
- One task that uses search, write, run and edit, with a real model.

**Needed from you before the live check**
- `OPENROUTER_API_KEY` (not visible in my shell) and `TAVILY_API_KEY` (not checked)
- Docker Desktop running
