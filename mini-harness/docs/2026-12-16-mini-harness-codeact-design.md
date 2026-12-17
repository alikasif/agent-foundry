# mini-harness CodeAct: design

**Status:** version 3, approved 2026-12-16, built 2026-12-17. Details adjusted while planning, listed in the plan `2026-12-16-mini-harness-codeact.md`. No code is written until the plan is approved.
**Size:** Large. It adds a second agent loop, a router, a container session and a message protocol.
**Reference:** Kasif's article, https://alikasif.substack.com/p/codeact-why-the-best-action-space (called "the article" below).
**Builds on:** `2026-12-14-mini-harness-design.md`, and agent-foundry `main` at 79e3486.

**What changed**
- **Version 1** added a tool, `run_python`. The article says to "stop treating code as one tool among many".
- **Version 2** made code the only action, in a separate mode turned on with `--codeact`.
- **Version 3** keeps that mode, but the harness decides for each message whether to use it.

## 1. Product brief

**Problem.** In the current ReAct mode the model acts through JSON tool calls. Calls can't be combined, looped or passed data without going back through the model, and nothing but files is kept between commands.

**What we add**
- **CodeAct mode:** the model acts only by writing code, which runs in a session that keeps its variables.
- **A router:** for each message you send, one short model call picks ReAct or CodeAct. The choice is shown.
- **`--mode auto|react|codeact`:** `auto` is the default. The other two force a mode, so the same task can be compared in both, as the article does.

````
> Find the three most expensive orders in each region
[mode] codeact
thinking... (dim)
I'll load the export and take the top three per region.
```python run
import csv
...
```
[run] python, 6 lines
      stdout: region  order_id  total | East  13219  8995.48 | ...
<the answer>
tokens: ...
````

**Success**
- Every row in the table in section 2 is built and has a check.
- The article's opening task works in one or two actions, and the 5,000 rows never enter the conversation.
- Simple tasks go to ReAct, and tasks that need computing or combining go to CodeAct, without you saying so.
- `--mode react` behaves as before.

**Out of scope**
- Part 2 of the article (Recursive Language Models): `context`, `llm_query` and sub-agents.
- Training or fine-tuning a model.

## 2. The article, point by point

| The article says | This design |
|---|---|
| Code is the unified action space, not one tool among many | CodeAct mode gives the model no JSON tools. Its only action is a code block |
| The action is a fenced code block; no JSON schema | Same, with one addition: the block is marked `run` (section 4, deviation 1) |
| One persistent namespace for the session | Python variables, imports and functions are kept between blocks and between your messages |
| Composition and control flow in one action | Plain Python. `web_search(...)` is a function that code can call in loops |
| The software ecosystem is the toolset | Whatever the image holds, plus anything the code installs when `--network` is on. The model decides what a task needs; mini-harness names no library |
| Python, Bash and Awk, from a registry; Python keeps state, the others are one-shot | Same. Adding a language is one entry in the driver's table, plus its name in `blocks.py`, the prompt and the help text |
| An unregistered language gives an error listing what is available | Same |
| Observation holds stdout, stderr and the exception, each capped at 4,000 characters, keeping head and tail | Same format and cap |
| Self-debug: the traceback is the next observation | Same |
| `FINAL(answer)` ends the turn, takes any object, and can't be caught by `except Exception` | Same |
| No code in the reply means it is the final answer | Same, for blocks marked `run` |
| Show reasoning as it streams, and never extract code from it | While the model reasons, one `thinking...` line is shown, as the full text was too long in practice. Only the reply text is searched for code |
| A cap on turns | `--max-steps`, as now |
| Production use needs real isolation | Already better than the article's version: code runs in a container, with no network by default and no keys |

## 3. Architecture

### Choosing the mode

```
your message
└─ router: one short model call, sees the message and the last question and answer
   ├─ "tools" -> ReAct loop    (JSON tools, as today)
   └─ "code"  -> CodeAct loop  (run blocks only)
```

- **The choice lasts for one message.** The next message is routed again.
- **A wrong choice is not fatal.** ReAct can still run scripts through `bash`, and CodeAct can read, write and search.
- **Any other reply from the router** means ReAct.
- **Each loop keeps its own conversation.** After a turn, your question and the final answer are copied to the other loop, without the tool calls or code. This is required: with JSON tool calls in the history, the model stopped writing run blocks (section 7).
- **Python's variables survive** a ReAct turn in between.

**Other ways considered, both tested and rejected**

| Option | Result |
|---|---|
| One loop with all JSON tools plus run blocks; the model picks at each step | It never picked code: 0 of 7 runs on tasks suited to code. It used `bash` every time |
| The same, without the JSON `bash` tool | It kept calling file tools: 1 of 6 such runs was right, using up to 232,000 input tokens |

### The CodeAct loop

```
host (CodeAct mode)                              container (no network by default)
model step   -> reply with ```python run
code step
├─ find the run blocks
├─ session.run(language, code)  -- run ------->  driver.py
│                               <- search -----    code calls web_search(...)
│    search with Tavily         -- result ---->    code carries on
│                               <- done -------  stdout, stderr, exception, final
└─ observation -> back to the model step, or end on FINAL
```

- **`driver.py`** is a small program that stays running in the container. It holds the Python variables and the language registry, and starts `bash` and `awk` as one-shot programs.
- **The link** is its stdin and stdout through `docker exec -i`, one JSON message per line. No port is opened.
- **CodeAct gets its own container**, started the first time it is needed. It can't share ReAct's, because the `bash` tool kills every process in its container after each command. Both see the same workspace files.

```
src/mini_harness/
  codeact/                      NEW   the second loop, next to agent/
    blocks.py                         find the run blocks in a reply
    observation.py                    build the <execution> text
    prompt.py                         system prompt
    search.py                         search for one block, with its limit
    steps.py                          code step and routing
    graph.py                          connects the steps
  router/                       NEW   picks the loop for each message
    choose.py                         the routing call
    conversation.py                   holds the loops, copies each turn to the other
  sandbox/
    base.py                     ~     + CodeSession interface
    docker/container.py         ~     starting a container is shared
    docker/session.py           NEW   talks to the driver, enforces the time limit
    docker/driver.py            NEW   runs in the container, standard library only
  tools/web_search/tool.py      ~     the search itself split out, so code gets structured results
  terminal/                     ~     shows the mode, code steps, searches and reasoning
  cli.py                        ~     + --mode
```

- **Dependencies:** `codeact` uses `agent` (model step, text helpers) and `sandbox/base`. `router` uses both loops, and neither knows about the other or the router. No cycles.
- **Sharing:** the model step, cleaning of replies, memory, chat loop and cut-off rule are the ones ReAct uses.

## 4. Where it differs from the article

1. **Blocks must be marked `run`** (` ```python run `). In the article every tagged block is executed. In a live test, example code the model only meant to *show* was executed in 2 of 2 runs, although the user had asked for it not to be. With the marker, 3 of 3 runs showed it without running it, and the model marked its real actions correctly every time. Without the marker an example `rm` in an answer would run.
2. **Longer fences are allowed**, so code can itself contain ` ``` `. Without that, writing a markdown file failed on the first try in 2 of 2 runs; with it, 0 of 3.
3. **An `awk` block names its input** on its first line, `# input: access.log`. In the article's repo `awk` gets empty input, so its own `{ total += $10 }` example could not read a file.
4. **The exception text is capped too**, so a huge traceback can't flood the conversation.
5. **Output printed in the block that calls `FINAL` is shown to you**, above the answer. In the article's loop only the `FINAL` value is returned. In one live run the model printed the correct table and then called `FINAL` with just the summary, so the table was lost.

## 5. Behaviour

- **Several blocks in one reply** run in order, each with its own result. The results go back in one message. `FINAL` skips the rest.
- **`FINAL`:** the value, and anything that block printed, are shown to you in full, up to 200,000 characters each. The conversation keeps a shortened copy of both.
- **`web_search(query, max_results=5)`** returns a list of dicts with `title`, `url` and `content`. A failed search raises an error the code can catch. A query may be at most 1,000 characters. At most 20 searches per block, because each costs Tavily credit and `--max-steps` doesn't limit a loop inside the code.
  - Time spent searching doesn't count towards the block's limit.
  - It works from threads, but not from other processes.
- **Files:** code works on `/workspace` directly. The ReAct file tools are not needed here.
- **Time limit:** 60 seconds per block. The model can ask for more, up to 600, in the marker: ` ```python run timeout=300 `.
  - `bash` and `awk` are stopped and Python's variables are kept.
  - Python that runs too long means a new container. The model is told its variables are gone.
- **A session that dies**, for example from running out of memory, is handled the same way.
- **A forgotten marker:** if the model was running code and then ends a reply with a python, bash or awk block that isn't marked `run`, it gets one note saying so. The block is not run.
- **An empty reply**, or one that only holds an invented result, also gets one note instead of ending the turn.
- **In `auto`**, both system prompts say from the start that some earlier answers were really worked out in the other mode. Without it the model apologised for correct answers as if it had made them up.
- **Invented results:** the model sometimes writes its own `<execution>` text after a block and carries on from it (6 of 32 replies in a live test). A stop sequence ends the reply there, which brought it to 0 of 32. If a provider ignores that, blocks after an invented result are not run.
- **A reply cut off by the output limit** runs nothing, as in ReAct mode.
- **Image:** every mode uses `python:3.13-slim`, as today. `--image` overrides it. There is nothing to build.
- **Step limit:** `--max-steps` counts replies within one message, as now. The routing call is not counted.
- **A turn stopped by the step limit** has no final answer, so the other mode sees a note saying it was stopped.
- **Exit and Ctrl+C:** both containers are removed.

## 6. Security

- **Code is not trusted.** It can find the link and send its own messages. The host accepts only the messages above, checks each field and limits line length. Anything else restarts the session, so the code loses its variables. The most a forged message can do is search or give a false result, which the code can do anyway.
- **No new access to your machine:** same mount, same network setting, no keys in the container.
- ⚠️ **Searches from code can carry workspace text to Tavily** without the model writing each query. Each one is shown in the terminal as it happens.
- ⚠️ **The file tools' `.git` refusal doesn't apply**, because code writes files directly. The start-up check still refuses a workspace holding a `.git`, but code can create a new one, as `bash` can today.

## 7. What was tested

Throwaway versions, run on 2026-12-16 with the current `.env` model.

**The session, without a model**

| Checked | Result |
|---|---|
| Variables kept between blocks, also after an error | Yes |
| 50 searches from one block, with fake instant results | 0.06 s |
| Accents and emoji | Intact |
| Endless loop with a 3 s limit | Stopped after 3.1 s; a new container took about 0.3 s |
| Output of programs started from Python | Lost. The real driver must capture it |

**The article's opening task** (5,000-row CSV, top three per region), three runs each. Pandas was installed only for the last row:

| | Model replies | Input tokens | Output tokens | Right orders |
|---|---|---|---|---|
| ReAct mode today | 6, 6, 6 | 13,045 | 2,289 | 12, 12, 12 of 12 |
| Code-only, as in the article | 5, 4, 4 | 2,968 | 1,264 | 12, 12, 12 of 12 |
| Code-only, with the `run` marker | 7, 6, 6 | 6,325 | 1,678 | 12, 12, 11 of 12 |
| Code-only, with the marker and pandas | 5, 5, 4 | 3,612 | 1,034 | 12, 12, 7 of 12 |

Token figures are averages. How to read them:
- It's a small sample on one task, so the sizes are only a hint. Every code-only run used fewer tokens than every ReAct run.
- ReAct does well here because it also has `bash`, unlike the ReAct agent in the article.
- The marker runs without pandas each lost a step trying `import pandas`. Kasif decided against a pandas image on 2026-12-16: it fits one kind of task, and the model should decide what each task needs.
- **11 of 12:** the model garbled one order id when retyping it in its answer. `FINAL` with a value computed by the code avoids that.
- **7 of 12:** the code had all 12 right, but the table was printed in the `FINAL` block and dropped. Deviation 5 fixes this.

**Choosing the mode**

| Checked | Result |
|---|---|
| Router alone: 7 clear tasks, three times each | 20 of 21 as expected; one invalid reply (`agent`), which would fall back to ReAct |
| Four-message conversation (edit, compute, look up, "now do the same but the cheapest"), full history sent to both loops | CodeAct turns ran no code at all, 0 of 6 |
| The same, with other-mode turns sent as question and answer only | Right mode and right answer in 20 of 20 turns |

- The routing call took about 1 to 2 seconds.
- I chose the tasks and the expected modes, and tried only your current model, so treat this as a good sign, not proof.
- Without recent context, "now do the same for last year" got mixed choices. That is why the router sees the last question and answer.
- ReAct also got the two computing tasks right in all 7 runs, through `bash`. CodeAct's gain there is fewer tokens, not more right answers.

### The finished version, 2026-12-17

Run with the real model. Token figures are averages per run.

| Task, three runs each | Mode | Right | Input tokens | Output tokens |
|---|---|---|---|---|
| Top three orders per region, 5,000-row CSV | ReAct | 36 of 36 orders | 11,088 | 1,322 |
| | CodeAct | 36 of 36 orders | 2,280 | 509 |
| Latest versions of five libraries, checked against PyPI | ReAct | 15 of 15 | 52,032 | 2,139 |
| | CodeAct | 14 of 15 | 64,907 | 3,887 |

- **Computing:** CodeAct gave the same answers for about a fifth of the input tokens.
- **Web lookups:** ReAct did better. It made 9 to 15 searches per run, CodeAct 26 to 42. So the router sends lookups to ReAct.
- **`auto`:** five chats of four messages (edit, compute, look up, compute again) went to the expected mode and gave the right answer in 20 of 20 turns.
- These are small samples on tasks I chose, with one model.

## 8. Verification

- **Offline:** block finding (marker, nested fences, unfinished block, unknown language), observation format and caps, the loop with a scripted model (self-debug, `FINAL`, no code, step limit, memory across turns), and the real driver run as a local process.
- **Router, offline:** each choice, an invalid reply, forced modes, and what each loop sees of earlier turns.
- **Docker:** variables kept, each language, both kinds of timeout, output of started programs, large output, no network, container removed after exit and Ctrl+C.
- **Live, by hand:** the article's task and a multi-topic web search, each in both forced modes, comparing steps, tokens and answers. Then the four-message conversation in `auto`.

## 9. Risks

- The router can pick the less suitable mode. You see the choice, and `--mode` overrides it for the session.
- Every message costs one more short call, even a greeting.
- The task can't switch mode halfway through.
- After a switch, the model no longer sees the details of the other mode's steps, only its answer.
- The result depends on how well the model codes, as the article says. This is only tried with your current model.
- Printing too much still fills the conversation. The cap limits the damage but doesn't solve it.
- With the network off, which is the default, code can't install packages. It has to manage with what the image holds.
