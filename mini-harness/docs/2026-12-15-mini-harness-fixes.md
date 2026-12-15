# mini-harness fixes: .git, lone surrogates, unreported cut-offs

**Size:** Medium, so this is one plan covering program design and slices. **Status:** approved 2026-12-15. Built and reviewed 2026-12-15. The last section lists what changed.
**Base:** agent-foundry `main` at 5f0b3b3. Work happens in worktree `D:/GitHub/agent-foundry-mh-fixes`, on branch `fix/mini-harness-git-and-cutoff`.
**Spec:** `docs/superpowers/specs/2026-12-14-mini-harness-design.md`. This plan changes it in the places listed under "Design changes" below.

## Findings

1. **`.git`:** the agent can write `.git/config` and `.git/hooks`, and git then runs them on the host. It can do this in two ways:
   - through the file tools, which run on the host;
   - through `bash`, because the container mounts the same folder with write access.
   A fix in the file tools alone would leave the second way open.
2. **Lone surrogate:** checked offline with a local fake server.
   - The OpenRouter client sends a lone surrogate escaped as `\ud800`, so nothing crashes on our side.
   - The open risk is OpenRouter or the provider rejecting that escape, which strict JSON parsers do. The client returns that as an error, and the error ends the session.
   - The character can arrive in two places:
     - the model's own reply, in its text or its call arguments;
     - a tool result, for example Tavily JSON or a file name.
   - Both get stored in history and sent again on every later request.
3. **Unreported cut-off:** OpenRouter's docs say `finish_reason` always takes one of five values (`tool_calls`, `stop`, `length`, `content_filter`, `error`) and that every stream ends with one.
   - So an "unreported" cut-off means the reason is missing (a dropped stream) or one of `error` or `content_filter`.
   - Today only `length` stops the calls from running. Any other value lets calls run on arguments that LangChain may have quietly closed. The raw argument text is gone after the chunks are merged, so the arguments can't be checked again.

## Design changes

- **File tools** refuse any path with a `.git` part, matched without regard to case and checked after resolving. That covers reading, writing, editing, listing and creating it.
- **Container:** if `<workspace>/.git` exists, it is mounted again **read-only** at `/workspace/.git`, so `bash` can read it but can't change it.
  - ⚠️ **Effect on git:** `git status`, `git log` and `git diff` keep working inside the container. `git commit`, `git add` and `git checkout` don't, because they need to write to `.git`.
- **Tool calls run** only when `finish_reason` is `tool_calls` or `stop`.
  - For `length`, every call gets the existing `CUT_OFF` result.
  - For anything else, including a missing reason, every call gets a new `ENDED_EARLY` result that names the reason.
- **Lone surrogates** are replaced with `U+FFFD` (�) before anything is stored:
  - in the reply's text and call arguments, in `model_step`;
  - in each tool result, in `run_call`.
- **Remaining gaps, to note in the README:**
  - `bash` can create a `.git` in a workspace that has none, or a nested one in a subfolder.
  - A `.git` that is a pointer file (a worktree or submodule) is protected, but the repository folder it points to is not mounted, so it is out of reach anyway.

## Call tree

```
cli.main
└─ docker_sandbox(workspace, image, network)
   └─ start_container(...)
      └─ + git_mount(workspace) -> list[str]        # [] or ["--mount", ...readonly]
agent graph
├─ model_step
│  ├─ fill_in_missing_call_fields(reply)
│  └─ + replace_lone_surrogates_in_reply(reply)
└─ tool_step
   ├─ ~ finish_reason check: run only for "tool_calls" / "stop"
   └─ run_call
      └─ ~ result.content = shorten(clean_text(result.text))
Workspace.resolve
└─ + refuse if any resolved part relative to root is ".git" (casefold)
```

## File tree diff

```
src/mini_harness/workspace/paths.py               MODIFIED  refuse .git
src/mini_harness/sandbox/docker/container.py      MODIFIED  read-only .git mount
src/mini_harness/agent/steps.py                   MODIFIED  finish_reason rule, ENDED_EARLY, surrogate cleaning
src/mini_harness/agent/text.py                    NEW       clean_text (a small pure function, so steps.py stays about the loop)
README.md                                         MODIFIED  risks: .git protection and its gaps
tests/workspace/test_paths.py                     MODIFIED
tests/sandbox/docker/test_container.py            MODIFIED  (docker marker)
tests/agent/test_loop.py                          MODIFIED
tests/agent/test_text.py                          NEW
```

## Signatures

```python
# workspace/paths.py
class GitFolderError(OutsideWorkspaceError): ...   # message: ".git is off limits"

# sandbox/docker/container.py
def git_mount(workspace: Path) -> list[str]:
    """Return a read-only bind mount for <workspace>/.git, or [] when there is none."""

# agent/text.py
def clean_text(text: str) -> str:
    """Replace lone surrogates with U+FFFD, so the text is valid UTF-8."""
    # text.encode("utf-8", "replace") would give "?", so use "surrogatepass" then decode with "replace".

# agent/steps.py
ENDED_EARLY = "your reply ended unexpectedly (finish reason: {reason}), so nothing was run; send the calls again"
RUNNABLE = {"tool_calls", "stop"}
def clean_reply(reply: AIMessage) -> None:   # cleans content (str or text blocks) and call args, recursively
```

## Slices

**Slice 1: `.git` protection.** About 80 lines.
- `test_paths`: refuses each of these:
  - `.git/config`
  - `.GIT/hooks/x`
  - `sub/.git/x`
  - `.git` itself
  - a symlink or junction that leads into `.git`
- `test_paths`: allows `.gitignore` and `x.git`.
- Docker test: `echo x > .git/config` from `bash` fails, `cat .git/HEAD` works, and the host file is unchanged.
- Docker test: a workspace without `.git` starts fine.
- README risk section updated.
- **Verify:** run `pytest`, then `pytest -m docker`, then a live run asking the agent to edit `.git/config`; it should be refused in both ways.

**Slice 2: cut-off rule and surrogates.** About 80 lines.
- `test_loop`:
  - a reply with `finish_reason` set to `None`, `error` or `content_filter` runs no tool, and each call gets `ENDED_EARLY` with the reason;
  - `stop` with tool calls still runs them;
  - `length` still gives `CUT_OFF`.
- `test_text`:
  - a lone surrogate becomes `U+FFFD`;
  - an emoji or other valid pair is unchanged.
- `test_loop`: a scripted reply with a surrogate in its text and arguments, plus a tool returning one, leaves every stored message encodable with `.encode("utf-8")` under the strict default.
- **Verify:** run `pytest`, then a live chat turn (search, write, run). Optionally, send one live request whose history holds a raw `\ud800`, to see whether OpenRouter rejects it. That shows whether this was a real crash.

**Then:** final review on Opus, PR, and copy this plan into `mini-harness/docs/`.

## Owner decisions

1. Is it OK that `git commit` doesn't work inside the container? My recommendation: yes. The agent's job is to code and run code; you commit.
2. Is it OK to block calls when the finish reason is missing or `error`? My recommendation: yes. OpenRouter always reports one, so a missing reason means a broken stream.

## Changes made during the build

Where this section differs from the text above, this section is right.

- **`.git` and `bash`, decided 2026-12-15:** the read-only mount is dropped. On a Windows host `bash` gets past it with `.GIT` or `GIT~1`, because the mount covers only the exact name, and an existing nested `.git` was exposed too.
  - Instead, mini-harness refuses to start when there is a `.git` (folder or pointer file) anywhere in the workspace. It exits with code 1 and a message that names the path, the reason and what to use instead.
  - New: `find_git(root: Path) -> Path | None` in `workspace/paths.py`, checked by `git_problem` in `cli.py` before the container starts. Removed: `git_mount`.
  - It also refuses a workspace that is itself inside a `.git` folder, with its own message.
  - Not detected: a bare repository (`x.git/`), and on Windows a repository in a folder whose name ends in a dot or space.
  - Remaining gap: `bash` can still create a new `.git` during a session. The README warns about it.
- **File tools:** they also refuse the Windows spellings `.git.`, `.git ` and `.git::$DATA`, even when no `.git` exists (`is_git_name` in `workspace/paths.py`).
- **Surrogates, finding 2 corrected:** a lone surrogate in the name of a tool argument does crash our side, in LangGraph's in-memory store. In text, argument values and tool results it does not. Whether OpenRouter rejects it is untested.
- **`clean_text`** goes through UTF-16, not UTF-8, so each lone surrogate becomes exactly one `U+FFFD`.
- **`clean_reply`** also cleans `additional_kwargs` and `response_metadata`, where reasoning text is kept. It uses a new helper, `clean_nested`.
- **Test files also changed:** `tests/test_cli.py`, `tests/fakes.py`, `tests/model/test_openrouter.py`, `tests/tools/filesystem/test_tools.py`, `tests/tools/file_edit/test_tool.py`.
- **Known gaps:**
  - Text the user types is not cleaned.
  - An unfinished call still runs if the provider reports `tool_calls` or `stop` for it.
