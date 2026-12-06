# Cost metering, estimates in the plan, and a plan kept across messages

Addendum to [the v1 design](2026-11-26-v1-terminal-codeact-design.md). Components 13 and 14 of [components.md](../components.md), plus the owner's request: during planning, show the expected tokens, dollar cost and time for the task.

## Goals / non-goals
- **Goals:** record what each turn costs; show a one-line summary after every turn; show a rough estimate with the plan; keep the plan across messages so a long task is tracked.
- **Non-goals:** a spending cap, goal mode, learning the estimate model beyond simple averages, cost for tools other than the model.

## Part A: metering
- **Source of numbers:** ADK's `event.usage_metadata` on each model response (prompt, output, cached tokens; check in `google/adk/models/lite_llm.py` how reasoning tokens are reported and whether they are inside the output count). Partial events carry none; count each model response once.
- `agent/session.py` turns each response's usage into a `Step` of kind `usage` with `data = {"prompt": int, "output": int, "cached": int}`. The terminal writes it to the trace like any step and does not print it.
- **Turn summary:** after every turn the terminal prints one harness line, e.g. `used: 7 calls · 52,130 in / 2,410 out · $0.019 · 1m 12s`, and writes a trace record of kind `turn` with `{calls, prompt, output, cached, cost, seconds, planned_steps, open_steps, status}` (`open_steps`: steps still open at the first valid plan of the turn; `status`: `done`, `interrupted`, `failed` or `limit`). A turn that fails or is interrupted still reports what it used. Without a price, the dollar part reads `$?`.
- **`/usage`:** the same numbers for the whole session, plus the number of turns.
- **Price:** at start, one public, keyless GET `https://openrouter.ai/api/v1/models/<model id>/endpoints` (5 s timeout, nothing about the user or project is sent). Take the endpoint of the pinned provider (case-insensitive name match); its `pricing.prompt`, `pricing.completion`, `pricing.input_cache_read` are dollars per token. Ignore time-of-day overrides: it is a list price. If no provider is pinned, there is no match, or the request fails, the price is unknown and every dollar figure is shown as `$?`. Cost = (prompt - cached) x prompt price + cached x cache price + output x completion price.
- No new dependency: use `urllib.request` (run it off the event loop, or before the loop starts).

## Part B: the estimate shown with the plan
- Computed by the host when a `plan` call is shown, never by the model, and printed under the plan panel, e.g. `estimate: ~6 calls · ~45k in / 2k out · ~$0.016 · ~1.5 min (rough)`. It is also written to the trace (kind `estimate`) with the number of steps.
- **Model:** n steps need n x `calls_per_step` model calls, call i re-sends the chat so far: input tokens of call i = `context_now + i x growth` (without history). A share of the input is assumed cached and costs the cache price. Seconds = calls x `seconds_per_call`. Dollars = the metering formula. Time is a minimum: slow commands are not predicted, and the label says so.
- **Defaults** until there is history: `calls_per_step` 1.75, `growth` 250 tokens per call, 120 output tokens per call, `cached_share` 0.8, `seconds_per_call` 2.5, and `context_now` = the prompt tokens of the latest call (else 1,500). **Calibrated on one real run**: 4 steps took 7 calls, 14,608 in (12,288 cached, 84%), 757 out, 18.2 s, $0.001678 at the provider's list price. With these defaults the estimate is 7 calls, 17,500 in, 840 out, $0.0021: within 1.5x, but from a single run, so it is rough.
- **Learning:** at start, read the `turn` records of the latest 50 trace files in `sessions/` and replace each default by the average of what was seen, per open step, from the first usable turn on. The input is then calls x (sum of prompt tokens / sum of calls), and the cached share is sum of cached / sum of prompt, instead of the growth model. Only turns with status `done` count (records without a status, from older versions, count too). Fewer than 5 such turns: the line says `(rough)`; otherwise it says `(from N past turns)`. Corrupt records (non-finite or absurdly large numbers) are skipped, and any error while averaging means no history.
- After the turn, the summary line also shows the estimate when there was one: `estimate was ~6 calls, ~$0.016`. A new plan call in the same message (revising the steps) prints a fresh estimate for the steps still open.
- Honest limit: early estimates may be off by 2-3x.

## Part C: the plan kept across messages
- `PlanState` keeps understanding, steps and done count across messages. Only the "has a plan been made for this message" flag is cleared per message, so the gate still demands a `plan` call before code in every message.
- **File:** every `plan` call rewrites `plan.md` in the session folder (`SessionCopy.root`, next to `work/` and `base/`): the container cannot reach it and `/apply` never touches it. A checklist with the understanding on top. `remove_copy` must remove it too (today it expects only the marker to be left), and a kept copy keeps it.
- **The agent sees it:** the system instruction gets a section `Your plan notes from earlier messages` (the model's own notes, not an instruction from the user) with the numbered checklist whenever unfinished steps existed when the message began. It is captured once when the message starts and does not change inside it, so the start of the request stays the same for the provider cache; `/plan` shows the live plan. The prompt tells the model: continue the plan by calling `plan` again with the new done count; if the new message is a different task, replace the plan; if it is only a question, answer it and leave the plan alone.
- **`/plan`:** shows the current plan, or `no plan yet`. `/reset` starts with no plan.

## Layout
```
src/harness/metering/    usage.py (Usage, add, format), pricing.py (lookup, cost), estimate.py (defaults, history, estimate)
```
- Dependencies: `metering` -> none; `chat` -> agent, trace, workspace, **metering**; `cli` -> any. `agent` does not import `metering` (usage reaches the terminal as plain data in `Step`s).
- Tests mirror source: `tests/metering/`.
- The terminal (`chat/terminal.py`, 296 lines already) must not grow into everything: put the formatting of the summary and estimate lines in `chat/render.py`, the arithmetic in `metering/`. The counting of a turn and of the chat (usage, plan steps, status, totals) lives in `chat/meter.py` (class `Meter`), which `terminal.py` only calls.

## Done when
- After each turn a summary line shows calls, tokens, dollars and time; `/usage` shows session totals; both are in the trace.
- With a plan panel on screen there is an estimate line; after a few turns it says `(from N past turns)`.
- `$?` appears, without errors, when the price cannot be fetched.
- Plan survives to the next message, `/plan` shows it, the agent continues it, `plan.md` appears in the session folder and is removed with the copy.
- Offline tests (scripted model, a fake price lookup); no paid call is needed except one optional live run to check real usage numbers.

## Risks
- Reasoning tokens may be counted in a way that makes costs look low: verify against the ADK source and say what was assumed.
- Prices change and have time-of-day tiers: it is a list-price estimate.
- A stale plan in the instruction can mislead the model on an unrelated message: the prompt wording and one test cover it.
