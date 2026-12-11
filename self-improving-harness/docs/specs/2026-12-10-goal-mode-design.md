# Goal mode with plan approval (component 15)

Addendum to [the v1 design](2026-11-26-v1-terminal-codeact-design.md). Row 15 of [components.md](../components.md).

## Why
Today the agent does one message's worth of work and waits. Goal mode takes a goal and works until a check passes. The benchmark (row 21) will later run on the same loop, and self-improvement depends on the benchmark.

## Goals / non-goals
- **Goals:** `/goal <text>` in the chat: the agent looks at the project, proposes a plan and a check, you approve, it works in rounds until the harness sees the check pass or a limit is reached.
- **Non-goals:** running without a terminal (`sih run`), auto-approval, a model that judges the work, the protected judge (row 22), context management (row 17), subagents, resuming a goal after leaving the chat, setting limits from the command line.
- **Anti-goals:** a goal reported done without the check passing; the agent changing its own goal or check; spending without a cap; the plan step changing files; today's chat behaving differently (one accepted exception: the agent's tool list gains `ask_user`, because tools are fixed when the agent is built).

## Decided by the owner
- Plan first: nothing is worked on until the plan is approved.
- If the plan turns out wrong mid-run, the agent adjusts its steps and carries on. It stops to ask only if the goal or the check would have to change.
- The harness runs the loop (approach A below).
- **Open for extension, closed for modification:** a new check, limit, approver or command is new code plus one registry line, and every unit is testable on its own.

## Approaches
| | How | Trade-off | |
|---|---|---|---|
| A | Our code runs the loop around the chat session | the harness owns the check, the approval and the limits; testable with fakes; we write the loop | **picked** |
| B | ADK's `LoopAgent` with a checker sub-agent | looping is built in; approval, check and limits would live inside ADK's run, harder to protect and to test | |
| C | One long turn with a "check if done" tool | least code; the model decides when to check and stop | |

## What the user sees
```text
> /goal make the failing tests pass
sih: looking at the project (read-only)...
  [proposal panel: understanding, steps, findings]
  [check panel: pytest -q]
sih: the harness runs the check; exit code 0 means done
sih: limits: 5 rounds, $0.25, 15 minutes
sih: approve? y = start, n = cancel, "check <command>" = other check, or say what to change
> y
sih: the check fails now, before any work (exit 1) - as expected
sih: round 1
  [the agent works, as in chat]
sih: check failed (exit 1)
sih: round 2
  ...
sih: check passed
sih: goal done: 2 rounds, $0.006, 48s
sih: test files changed: tests/test_calc.py - read the diff before /apply
sih: 2 files changed - /diff, /apply
```

## How it works

### 1. Look and propose
- A **second, throwaway sandbox** mounts the same copy **read-only**, so the operating system refuses writes. It has its own agent with its own history: tools `bash`, `python`, `recall`, `web_search` (when available) and `propose`. No plan gate. At most 15 model calls.
- `propose(understanding, steps, check, findings)`: `check` is one shell command; `findings` is what the agent learned and the worker should not have to rediscover (at most 2,000 characters).
- If the agent ends without calling `propose`, the goal ends with a line saying so. After a comment, the previous proposal stays instead.
- Its steps go through the same meter and trace as a chat turn, so planning spend counts toward the limit and `/usage`.

### 2. Approve
- Shows the plan, the check, the limits and the existing cost estimate. The harness asks for the estimate with the proposal's steps (today it is only triggered by a `plan` call).
- `y` starts. `n` or Ctrl+C cancels. `check <command>` replaces the check and asks again. Any other text goes back to the planning agent as a comment, and it proposes again.
- An empty check is not approvable: the user types one or cancels.
- After approval the harness runs the check once. If it already passes: `the check already passes, so it may not test your goal. start anyway? [y/N]`.
- The read-only sandbox is removed.
- The chat's old plan is cleared and replaced by the approved steps, so `/plan`, `plan.md` and what the agent is shown all match what you approved.

### 3. Rounds
```text
repeat:
    if a limit is reached: stop
    send the round's message to the chat session
    if the turn failed (not the call limit): stop
    if the agent called ask_user: ask you; stop unless you say to continue
    run the check in the sandbox
    if it passed: done
```
- A **round** is one ordinary chat turn: same sandbox, same history, plan gate, memory notes, 30 model calls, 3 searches. Hitting the 30 calls ends the round, not the goal.
- Round 1 message: the goal, the approved steps, the findings, the check. Later rounds: the check failed, with its exit code and the last 4,000 characters of its output.
- The agent updates its steps with `plan` as it does now; each update is shown. That is "adjust and carry on".
- **The goal and the check are held by the harness.** No tool can change them. The only way is `ask_user(reason, new_check=None)`. A tool cannot end a turn, so it only records the question and answers "stop now; the user will be asked". When the turn ends, the harness sees the record, runs no check, and shows you the reason and any proposed check. `y` continues (with the new check, if one was given), `n` stops, any other text continues with the **old** check and passes your words to the agent. Outside a goal the tool answers that it only works in goal mode.
- The check has a 10 minute timeout. A timeout counts as a failure.

### 4. Limits
| Limit | Default | Note |
|---|---|---|
| rounds | 5 | |
| spend | $0.25 | planning included; if the price is unknown it cannot be enforced, and the harness says so before you approve |
| time | 15 minutes | time spent waiting for your answers is not counted |

Limits are checked between rounds, so a goal can go over by at most one round.

### 5. End
- Outcomes: `done`, `limit` (says which), `cancelled`, `stopped` (you said no to `ask_user`), `failed` (a model or sandbox error).
- Changes stay in the copy whatever the outcome. Nothing is applied without `/apply`.
- If any changed file looks like a test (`tests/` folder, `test_*`, `*_test.*`, `conftest.py`), one line says so: the agent can make a check pass by weakening it.
- Ctrl+C ends the whole goal, not only the round. The chat goes on.
- The trace gets `goal` records: proposal, approval, each check's result, the outcome. Rounds are traced and metered like turns.

## Layout
```text
src/harness/
  goal/
    runner.py            the loop; knows only ports.py
    model.py             Proposal, Round, CheckResult, Progress, Outcome
    ports.py             Planner, Worker, Check, Approver, Limit, Reporter
    planning/            planner.py: read-only sandbox + planning agent
    checks/              registry.py, command/
    limits/              registry.py, rounds/, spend/, elapsed/
    approval/            terminal/: asks through two functions it is given
  tools/
    propose/             tool.py
    ask/                 tool.py
  chat/
    commands/            registry.py, info.py, files.py, memory.py, goal.py
  prompts/               + planner_prompt.md
```
- **Dependencies:** `chat` → `goal` → `agent`, `tools`, `sandbox`, `metering`, `workspace`. `goal` never imports `chat`; `agent` and `tools` never import `goal`. Only `cli` imports everything.
- `runner.py` is tested with fake ports: no Docker, no model.
- `chat/commands/goal.py` implements `Worker` and `Reporter` over the chat session and the screen.

### Extension points
| To add | You write | Core edits |
|---|---|---|
| a check (judge model, benchmark grader) | a folder in `goal/checks/`, one registry line | none |
| a limit (tokens, files changed) | a folder in `goal/limits/`, one registry line | none |
| an approver (auto-approve for the benchmark) | a class with the `Approver` methods | none |
| a chat command | a class, one registry line | none |

## Changes to existing code (made once, to open these seams)
1. `chat/terminal.py`: the `if/elif` chain over commands becomes the command registry. Behaviour unchanged; existing tests stay green. **Done first.**
2. `sandbox/container.py`: `ContainerSpec` can mount the workspace read-only.
3. `tools/registry.py`: takes extra tools as a dict.
4. `agent/build.py`: the plan gate can be left out.
5. `agent/session.py`: `ChatSession` can run one command in its sandbox (unpause, run, pause).

## Build order
1. Command registry (change 1).
2. Plan mode: read-only look, `propose`, approval.
3. Run loop: rounds, check, limits, `ask_user`, end report.

## My calls (not discussed; correct any)
- Planning runs in a second sandbox with the copy read-only.
- Limits: 5 rounds, $0.25, 15 minutes. Planning agent: 15 model calls.
- Check: 10 minute timeout; the agent sees the last 4,000 characters of its output.
- `findings` passed from planner to worker: 2,000 characters.
- A question if the check already passes before any work.
- A warning when test files changed.
- The `ask_user` tool as the only way to change the check.

## Left to the builder
- Wording of prompts, tool descriptions and screen lines.
- Exact signatures of the ports.
- Whether the interpreter and `git` need anything extra to work on a read-only mount.

## Done when
- On a demo project with a failing test, with the real model: `/goal` looks, proposes, waits, and reaches `done`.
- A write attempted while planning fails (checked with Docker).
- With fakes: nothing runs before approval; each limit stops the loop; the goal is never `done` unless the check passed; only a user answer changes the check.
- A fake check and a fake limit plug in without touching `runner.py`.
- Ctrl+C at approval and mid-round ends the goal and leaves a working chat.
- All existing tests pass.

## Risks
- **A weak check** passes bad work. You approve it, the already-passes question catches the emptiest ones, and changed tests are flagged. The agent can still bend config the check reads; the protected judge (row 22) is the real answer.
- **Longer unattended runs** in a sandbox with network on, steered by whatever the agent reads. The limits and Ctrl+C are the brakes.
- **History grows** over rounds until context management (row 17) exists. Five rounds keeps it bounded.
- **The planning agent's history is separate**, so the worker may reread files. `findings` reduces this.
