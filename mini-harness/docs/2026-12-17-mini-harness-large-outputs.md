# mini-harness large outputs: plan

**Status:** approved 2026-12-17, being built.
**Size:** Medium, so design and slices are in this one document.
**Base:** agent-foundry `main` at 91c2e60. Branch `feat/mini-harness-large-outputs`.

## What and why

Today a long result keeps its start and end, and the middle is gone. The model can't get it back except by running the same thing again.

- **Long results are saved to a file**, and the model sees the start, the end and the path:
  `... [48,210 characters cut; saved in .mini-harness/outputs/3.txt] ...`
- **`read_file` can read part of a file**, with a start line and a line count. Today a big file always comes back with its middle missing.
- Both modes can then look at just the part they need, with tools or with code.

**Out of scope:** removing old results from the conversation (compaction).

## Behaviour

| | ReAct | CodeAct |
|---|---|---|
| Saved when longer than | 20,000 characters, as cut today | 4,000 per stream, as cut today |
| What is saved | The whole result | Up to 200,000 characters per stream, which is all the container sends |

- **Where:** `.mini-harness/outputs/` in the workspace, the only place both modes can read. Numbered files.
- **Clean-up:** deleted at exit, and at start-up if a crash left them behind. Nothing else in `.mini-harness/` is touched.
- **`read_file`:** a file that fits is returned exactly as today. A bigger one comes in parts of whole lines, ending in `[lines 1 to 812 of 5,000; go on with start_line=813]`. Each part stays under the 20,000 limit, so it is never saved again. A single line that is longer than that is cut by characters, and the note says to use `bash` for it.
- **If saving fails** (full disk, no permission), the result is cut as today, without a path.

**Other ways considered:** keeping the file in the container (ReAct's file tools can't reach it), or summarising with the model (costs a call, and can drop the detail that matters).

## Call tree

```
open_conversation                              cli.py
└─ + saved_outputs(workspace)                  clears, yields the store, clears again
tool_step -> run_call
└─ + cut(text, limit, store.save)              was shorten(text)
code_step -> observation(results, + store.save)
└─ + cut(part, limit, store.save)              was shorten(part, limit)
read_file(path, + start_line, + max_lines)
└─ + read_part(text, start_line, max_lines)
```

## File-tree diff

```
src/mini_harness/
  workspace/outputs.py            NEW       saves long results, clears them
  agent/steps.py                  MODIFIED  + cut; run_call uses it
  agent/graph.py                  MODIFIED  passes the store on
  codeact/observation.py          MODIFIED  uses cut
  codeact/steps.py, graph.py      MODIFIED  pass the store on
  tools/filesystem/tools.py       MODIFIED  read_file in parts
  cli.py                          MODIFIED  opens the store
tests/                            mirrors the above
README.md, docs/call-tree.md      MODIFIED
```

Dependencies stay as they are: `agent` and `codeact` receive a function, and only `cli` knows the store.

## Signatures

```python
# workspace/outputs.py
class OutputStore:
    def save(
        self, text: str
    ) -> str: ...  # path relative to the workspace; OSError if it fails


@contextmanager
def saved_outputs(workspace: Workspace) -> Iterator[OutputStore]: ...


# agent/steps.py
Save = Callable[[str], str]


def cut(text: str, limit: int, save: Save) -> str: ...


# tools/filesystem/tools.py
def read_file(path: str, start_line: int = 1, max_lines: int | None = None) -> str: ...
```

## Pseudocode

```
cut(text, limit, save):
  fits -> return text
  path = save(text); on OSError -> shorten(text, limit), as today
  return start + "[N characters cut; saved in PATH]" + end

save(text):
  target = workspace.resolve(".mini-harness/outputs/N.txt")   <- every time
  create it, never overwrite                              <- a planted file or link makes it fail
```

`resolve` matters: code in the container could replace the folder with a link that points elsewhere on your machine. `resolve` refuses that, and clearing checks the same way. One gap is accepted: on Linux, hostile code that swaps in a link between the check and the use can still get a numbered file written outside, or a file outside deleted. `write_file` already has the same gap. On Windows such links could not be followed.

## Long-term cost

- **Likely next change:** compaction, which can save what it removes through the same store.
- **Quicker option rejected:** raising the limits. It costs tokens on every later call and only moves the problem.
- **Refactor needed first:** none.
- **Debt accepted:** above 200,000 characters, CodeAct still loses the middle. Code that expects that much should write to a file itself.

## Slices

My last estimates were too low, so these include comments and docstrings.

### Slice 1: ReAct (~130 source lines)
- Tests: a 50,000-character result is saved whole, and the message names the file; a short one is unchanged and saves nothing; a failed save cuts as today; `read_file` returns a small file exactly as today; reading a big file part by part gives back every line once; a start line past the end, and one single huge line; a linked `outputs` folder is refused when saving and when clearing; leftovers are removed at start-up; `.mini-harness/` content that isn't ours stays.
- **Verify live:** a command that prints 100,000 characters with one odd line in the middle. The model must find that line without running the command again.

### Slice 2: CodeAct and docs (~40 source lines)
- Tests: stdout, stderr and the exception are each saved on their own; the `FINAL` answer too; a file saved in one mode can be read in the other.
- **Verify live:** the same task with `--mode codeact`.
- README and call tree.

**Stop after slice 2 and show the diff.**

Built as before: Sonnet writes, Opus reviews, commits stay local until you say otherwise.

## Live result, 2026-12-17

A job printed 2,600 lines, with one warning in the middle, and couldn't be run again. The model was then asked about that warning. Six runs each, with the real model:

| | With the saved file | Without it |
|---|---|---|
| ReAct | 6 of 6 right | 0 of 6 |
| CodeAct | 6 of 6 right | 0 of 6 |

- Without the file it said that it couldn't know, and didn't guess.
- The checks planned above turned out too easy: when the model can foresee a long output, it sends it to a file of its own. So the feature matters for results that come as a surprise.
