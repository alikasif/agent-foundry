# self-improving-harness (`sih`)

A coding agent in your terminal. It works on a **copy** of your folder, writes bash and
Python, and runs them only inside a Docker container. Your folder changes only when you
apply.

v1 is a plain harness. Self-improvement comes later: see
[docs/components.md](docs/components.md).

## Needs
- Docker Desktop, running, with Linux containers (Windows 11 is the target host).
- `git` and [`uv`](https://docs.astral.sh/uv/) on `PATH`. Python 3.13.
- An OpenRouter API key. Every message is a paid model call or several.

## Install and run
`sih` runs **from a source checkout with `uv run`**: `image/`, `.env` and the traces are
found relative to the project folder, so an installed wheel does not work.

```sh
cd self-improving-harness
uv sync
cp .env.example .env        # then put OPENROUTER_API_KEY in it
uv run sih chat <folder>    # add --no-network to cut the sandbox off
```

From another folder: `uv run --project <path to self-improving-harness> sih chat .`

The first run builds the sandbox image, which takes a while and needs the network.

| Variable | Default |
|---|---|
| `OPENROUTER_API_KEY` | required |
| `SIH_MODEL` | `deepseek/deepseek-v4.1-flash-1017` |
| `SIH_REASONING` | `medium` |
| `SIH_PROVIDER` | `parasail` (set it empty to pin no provider) |
| `TAVILY_API_KEY` | optional: turns on web search |
| `SIH_SESSIONS` | `~/.sih/sessions`: where the copies of your folders go |

Only the project's own `.env` is read, never one in your folder. The key stays on the
host; it is not passed into the container.

## Chat
Type what you want. For work that needs code the agent first shows a **plan** (what it
understood and the steps), then runs without waiting. Plain questions are just answered.
At most 30 model calls per message.

The plan is kept across messages: the agent sees its unfinished steps in the next
message and continues them, replaces them for a new task, or leaves them alone for a
question. Every plan is also written to `plan.md` in the session folder
(`~/.sih/sessions/<id>/plan.md`, next to `work/` and `base/`): the container cannot
reach it and `/apply` never copies it. It is removed with the copy.

Under each plan you see a rough **estimate**, for example
`estimate: ~6 calls · ~45k in / 2k out · ~$0.016 · ~1.5 min (rough)`. It is computed by
the program from defaults, and from your past turns as soon as there is one
(`from N past turns`); the `(rough)` label stays until there are 5. The defaults were
calibrated on one real run (4 steps, 7 calls, 14,608 tokens in of which 84% were read from
the cache, 757 out), so the estimate is rough. It can be off by 2-3x, and the time is a minimum: slow commands
are not predicted. After each message a line says what it used, for example
`used: 7 calls · 52,130 in / 2,410 out · $0.019 · 1m 12s`. The dollars come from the
list price of the pinned provider on OpenRouter, fetched once at start (one public
request, nothing about you or your project is sent); if it cannot be fetched they show
as `$?`. Usage and estimates are also written to the trace.

| Command | Does |
|---|---|
| `/help` | list the commands |
| `/goal <text>` | work until a check passes: see [Goal mode](#goal-mode) |
| `/diff` | show what changed in the copy |
| `/apply` | list the changes, ask, and write them into your folder |
| `/usage` | what this chat has used so far: turns, calls, tokens, dollars |
| `/plan` | the current plan (understanding and checklist), or `no plan yet` |
| `/memory` | the notes kept across chats (this folder's and global), most recently used first; `/memory <words>` searches them |
| `/forget N` | delete note N, as `/memory` shows it, without asking the agent |
| `/reset` | new copy of your folder, new container, new conversation, no plan |
| `/exit` | stop the container; delete the copy if nothing is left to apply |
| Ctrl+C | stop the running turn |

Ctrl+C was verified during a running turn and during shutdown. It was **not** verified
at the typing prompt (there it should leave the chat).

## Goal mode
`/goal make the failing tests pass` keeps the agent working until a check passes.

First it looks at your project, in a sandbox that cannot change it, and proposes steps and
a **check**: one shell command, where exit code 0 means done. Nothing is changed until you
say yes:

| You type | Does |
|---|---|
| `y` | start |
| `n` or Ctrl+C | cancel |
| `check <command>` | use this check instead, and ask again |
| anything else | a comment: it proposes again |

Then it works in rounds, and after each round `sih` runs the check. The check may run for
10 minutes; a timeout counts as a failure. If the check already passes before any work, you
are asked whether to start anyway.

The agent cannot change the goal or the check. If it thinks one is wrong, it asks you:
`y` goes on (with its new check, if it offered one), `n` stops, anything else goes on with
the old check and passes your words to the agent.

**Limits:** 5 rounds, $0.25 (planning included), 15 minutes (waiting for you is not
counted). They are checked between rounds, so a goal can go over by one round. If the
price is unknown, the spend limit is not enforced. Ctrl+C ends the whole goal. However it
ends, the changes stay in the copy until you `/apply`.

**A weak check passes bad work.** "Done" only means the command exited with 0, and the
agent can get there by weakening a test or a setting the check reads. Read the check
before you say `y`, and the diff before `/apply`. `sih` names the changed files that look
like tests (in `tests/` or `test/`, `test_*`, `*_test.*`, `conftest.py`).

## Web search
With `TAVILY_API_KEY` in the project's `.env`, the agent gets a `web_search` tool, to
widen what it knows: versions, docs, error messages, facts, news. It may use it for any
kind of task, not only code. It writes 3 to 5 differently-worded queries in one call, and
the harness merges and ranks the results (top 8, no duplicate URLs). The results are for
the agent, not for you: the screen shows one line with the queries
(`sih: searching the web: ...`), and a line if a search failed (a bad key, the limit).
The results are in the trace, and the agent is asked to give the URLs in its answer when
it matters. It does not need a plan, and it reads no pages: to read one, the agent fetches
it from the sandbox.

- **Credits:** each query is 1 Tavily credit, so a call of 5 queries is 5 credits. The
  free plan has 1,000 credits a month. At most 3 `web_search` calls per message.
- **Off:** without the key, or with `--no-network`, the tool does not exist.
- **Your queries leave the machine.** The agent writes them (up to 200 characters each),
  so they can carry details of your project to Tavily. They are in the trace.
- **Results are untrusted web text.** The prompt tells the agent to treat them as data,
  never as instructions, but that is not a guarantee. An injected result can make the
  agent run code that sends the copy out: the sandbox network is on whenever search is
  on, and code runs without approval. Ctrl+C is the brake. See the network warning under
  [The sandbox](#the-sandbox).
- The key stays on the host, is redacted from traces and never printed, and is not
  passed into the container.
- The turn line adds `· N searches` and `/usage` shows the total, when there were any.

## Memory
The agent keeps short notes across chats, so that it does not relearn how to run your
project's tests, its conventions or its own mistakes each time. It decides what to save,
update and forget, with the tools `remember`, `recall`, `update` and `forget`. The notes
are in one SQLite file, `~/.sih/memory.db`, outside your folders: `/apply` never touches
it. A note is **per project** (the folder you started `sih` on) or **global** (for every
project). A chat sees its own project's notes and the global ones, never another
project's.

- **How notes reach the model.** With each message, the harness searches the notes with
  your text. The best 5 at most (300 characters each), and only if they are relevant (a
  note must share at least two words with your text, if it has two or more, and score
  near the best match), are added to that message, after your text, under a label that says they are the agent's own
  earlier notes, not your instructions, and may be outdated. If nothing is relevant,
  nothing is added. The whole memory is never loaded. The agent can look for more with
  `recall`.
- **On screen** (one line each, never a panel):
  `sih: using notes #3, #7 from earlier chats`,
  `sih: remembered #12 (project): tests run with pytest -q`, `sih: updated #12: ...`,
  `sih: forgot #12`, `sih: not saved: similar to #7 (...)` and `sih: memory failed: ...`.
  A remembered, updated or similar note is shown **whole** (at most 300 characters), as
  it was stored (secrets removed, spaces folded), not as the model wrote it.
  The trace records the tool calls and the ids of the notes added to a message, not their
  text.
- **`/memory`** lists up to 50 notes (id, scope, whole text, uses); `/memory <words>`
  searches.
  **`/forget N`** deletes a note without going through the agent.
- **Limits.** A note is at most 300 characters; at most 500 notes per scope. Known
  secret values are removed from a note before it is saved.
- **Poisoned notes.** A web page or a file can trick the agent into saving a bad
  "lesson" that then steers later chats. The prompt forbids saving instructions found in
  files, pages or tool output, every save, change and delete is on screen, and notes are
  labelled as possibly outdated, but that is not a guarantee. Read the `sih: remembered`
  lines, check `/memory` now and then, and `/forget` what is wrong.
- **Search is by keywords** (words and their stems), not by meaning: a note about
  "flaky" tests may not be found for "unstable". The keywords the agent gives a note help.
- **Reset.** Delete `~/.sih/memory.db` (with no chat running) to forget everything. If
  the file cannot be opened, or was made by another version, the chat goes on without
  memory, with one line saying so.

## The copy
- Made at start (and on `/reset`) in `~/.sih/sessions/<id>/` (or under `SIH_SESSIONS`). The agent does not see
  edits you make during a session.
- In a git work tree: tracked files and untracked files git does not ignore, with your
  uncommitted edits. Otherwise: every file.
- **Not copied:**
  - `.git`, so the agent has none of your history (it gets a new repository with one
    `baseline` commit)
  - `.env` files (`.env.example`, `.env.sample`, `.env.template` are copied)
  - files git ignores
  - links, submodules and nested repositories
  - outside git: `.venv`, `node_modules`, tool caches
- Skipped `.env` files and nested repositories are listed at start.
- Refused: your home folder or a folder above it, a drive root, more than 20,000 files
  or 500 MB.

## /diff and /apply
- Changes are found by comparing the copy with its pristine twin, on the host. New files
  your `.gitignore` ignores, `.git`, caches and dependency folders are left out.
- `/apply` takes exactly the list it showed you; there is no per-file choice.
- On a conflict (you edited one of those files since the copy was made), **nothing** is
  written and the files are named.
- Otherwise a blocked or unwritable path is skipped and named, and **the rest are
  written**.
- Never written: anything named like `.git` (any spelling), `.env` files, links, paths
  that lead outside your folder, and anything under what was skipped.
- A file that used CRLF line endings keeps them.
- Binary and very large files cannot be shown; `/apply` names them before it asks.
- `/exit` with changes not applied keeps the copy and prints where it is.

## The sandbox
What it does:
- A Docker container per chat. Only the copy (and the runner script, read-only) is
  mounted. No API key and no host environment inside.
- `/goal` starts a second container for planning, with the copy read-only.
- Non-root, all capabilities dropped, `no-new-privileges`.
- 2 GB memory, 2 CPUs, 256 processes.
- 120 s per code call; a `python` call over it restarts the interpreter and loses its
  variables. Output sent to the model is cut to 20,000 characters.
- Frozen (`docker pause`) between your messages.
- `pip install` works, into a venv the agent owns. No `apt-get`.

What it does **not** protect you from (accepted risks):
- **The network is on by default.** Code in the sandbox can send the copied files
  anywhere and can reach services on your machine and your LAN. `--no-network` turns it
  off. Secrets in files that are not named `.env` are copied.
- Docker shares the host kernel.
- No disk limit.
- **Applied changes are code you did not write.** Read the diff before you apply, and
  before you run anything.
- The plan gate makes the agent state a plan, not a good one. Check its results.

## Traces
Each run appends your messages, plans, code, output and replies to
`sessions/<time>.jsonl` in the project folder (git-ignored). The API key is redacted;
**anything else the code printed is kept**.

## Leftovers
If the chat was killed (window closed, crash), its container and copy stay:

```sh
docker ps -a --filter label=sih=session     # containers, running or paused
docker rm -f <name>
```

Copies are in `~/.sih/sessions/`. A running `sih chat` owns a container and a folder
too: remove only what is not in use.

## Develop
```sh
uv run pytest -m "not live and not docker"   # offline
uv run pytest -m "not live"                  # adds the Docker tests
uv run pytest -m live --live -s              # real model: PAID calls
uv run ruff check . && uv run ruff format --check . && uv run pyrefly check
```

The live tests are skipped unless you pass `--live`, whatever `-m` selects.

Layout and allowed imports are in the
[design](docs/specs/2026-11-26-v1-terminal-codeact-design.md); how a turn works and
what is still open are in [docs/notes/v1.md](docs/notes/v1.md).
