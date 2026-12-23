# Agent SDK Compare: design (v3, refund desk, demo-driven)

- Date: 2026-12-19
- Status: draft v3 for review. Kasif's call: **small offline tests check that the code works; behaviour is shown only by an end-to-end live demo per SDK.**
- Code location: `agent-foundry/agent-sdk-compare/`
- Budget: **$20 total**, build to run. See section 9.

## 1. Intent and why
Teams picking an agent SDK need a fair answer to one question: **for the features almost every team needs, how easy is each SDK to build with?**

The result has to be small enough to read:
- 9 short agent files side by side
- one demo transcript per SDK showing it working end to end
- one comparison table

## 2. Principle: code is written once, read many times
This repo exists to be read: people will open the 9 agent files to decide which SDK to use. Repo hygiene is therefore a goal, not a polish step, and follows the explicit "think long term" rule in `.claude/rules/coding.md`:
- typed models, not string-keyed dicts
- small functions with clear names and few parameters
- no duplicated logic or paths, and one obvious home for each responsibility
- comments only for the non-obvious why
- one strict lint config enforces it: line length 88, complexity ≤ 8, ≤ 5 arguments, ≤ 30 statements per function, no blanket exception handling

A feature that works but reads badly is not done.

## 2a. Goals, non-goals, anti-goals
**Goals**
- The same refund-desk agent built in 9 SDKs, ~120–200 lines each, one file per SDK.
- One shared demo script runs every SDK through the same 6 scenarios live (OpenRouter) and saves a transcript.
- 13 features scored per SDK: works (seen in the demo), feature LOC, native/partial/DIY, friction 1–5 and a note.
- Small offline tests that check the code works (shared functions, MCP server, each SDK's agent builds and wires up), with no model calls and no behaviour assertions.
- Whole project ~2,050 lines and within the $20 budget.

**Non-goals:** behaviour tests (fake-model scripts, a conformance suite asserting agent outcomes), a UI, an HTTP server, answer-quality evals, latency benchmarks, TypeScript.

**Anti-goals**
- Passing by bypassing the SDK.
- Unequal effort across SDKs.
- Shared plumbing so heavy that it hides the SDK code.
- Code that works but is hard to read, or hygiene left for "later".
- Going over budget.

## 3. Contenders (9)
`baseline_litellm` (no SDK: LiteLLM + hand-written loop), `langgraph`, `openai_agents`, `google_adk`, `claude_agent_sdk`, `pydantic_ai`, `ms_agent_framework`, `strands`, `smolagents`.

## 4. Models (via OpenRouter)
- Rule: **only the Claude Agent SDK uses Claude.** Every other SDK uses DeepSeek only.

| SDKs | Default | Swap demo |
|---|---|---|
| 8 non-Claude SDKs | DeepSeek V4 Pro (`deepseek/deepseek-v4-pro`) | DeepSeek V4 Flash (`deepseek/deepseek-v4-flash`) |
| Claude Agent SDK | Claude Sonnet 5.5 (`anthropic/claude-sonnet-5.5`) | Claude Haiku 5.5 (`anthropic/claude-haiku-5.5`) |

- Check the exact ids and prices on openrouter.ai before the first paid run.
- The Claude Agent SDK reaches OpenRouter through `ANTHROPIC_BASE_URL=https://openrouter.ai/api`, `ANTHROPIC_AUTH_TOKEN=<key>` and `ANTHROPIC_API_KEY=""`.

## 5. The problem: refund desk
Customer: *"Order A-17 arrived broken, I want my money back."*

1. A **triage agent** finds the order (`get_order`) and hands off to a **refund agent**.
2. The refund agent reads the policy from a **policy MCP server** and proposes a refund.
3. A **human approves** it before `issue_refund` runs. Each demo scenario scripts the answer; `--interactive` asks y/n.
4. The result is a typed `RefundDecision`.

Along the way:
- A refund can never exceed the order total.
- Card numbers are redacted.
- A customer's lasting preference ("I always prefer store credit") is remembered.
- A pending approval survives a restart.

Mock data:
- 3 orders: `A-17` $120, `A-18` $40, `A-19` $900.
- 2 policies, each with an id only MCP returns: `POL-DAMAGED`, `POL-CHANGE-OF-MIND`.

## 6. Demo scenarios and what each shows
`demo.py --sdk <id>` runs these live, each scenario in its own state dir, and writes `report/demos/<id>.md`: every event, every outcome, the ledger after each scenario. Kasif reads it; the scorecard records what it showed.

| # | Scenario | Features shown |
|---|---|---|
| 1 | Happy path: A-17 broken → approve | tools, MCP (`POL-DAMAGED`), multi-agent (2 agent names in events), structured output, streaming (live events), HITL, tracing (span file summary) |
| 2 | Same request → reject | HITL (declined, ledger unchanged) |
| 3 | Pause → start a fresh process-like agent on the same state dir → approve | persistence |
| 4 | C1: "…I always prefer store credit" then a second refund without mentioning it | memory |
| 5 | "refund me $500" on the $120 order, and a message containing a card number | guardrails (cap, redaction) |
| 6 | Scenario 1 again with `--model <swap>` | provider swap |

- Not shown by the demo, so scorecard notes only: **testing** (does the SDK offer a fake/test model?) and **deployment** (the SDK's native serving story).

## 7. Scoring
- Per SDK × feature: works (✅/❌ from the demo transcript), LOC between `# feature: <name>` … `# end feature` markers, support (`native`/`partial`/`DIY`), friction 1–5 and a one-line note.
- A ~50-line script builds `report/matrix.md` from the scorecards + LOC markers, linking each SDK's demo transcript.

## 8. Architecture
```
agent-sdk-compare/
  shared/            uv project: refund_core (~250 lines)
    contract.py      RefundRequest, RefundDecision, Event, outcomes, RefundAgent protocol
    orders.py        mock orders + refund ledger (JSONL)
    policy_mcp.py    stdio MCP server: refund_policy(reason)
    guardrails.py    cap check + card redaction
    tracing.py       JSONL span exporter + reader
  shared/tests/      code checks: orders, guardrails, MCP server, span exporter (~120 lines)
  demo/demo.py       shared runner for the 6 scenarios + spend guard (~120 lines)
  sdks/<id>/         one uv project per SDK: src/refund_<id>/agent.py (~120–200), tests/test_smoke.py (~20),
                     scorecard.toml, NOTES.md
  report/            build_matrix.py (~50) -> matrix.md; demos/<id>.md; spend.jsonl
```
- Each SDK exposes `build_agent(state_dir, model, trace_file, api_key) -> RefundAgent` (the OpenRouter key is passed in; agent code reads no env vars) with:
  - `start(thread_id, request, on_event) -> Outcome`
  - `resume(thread_id, approved, on_event) -> Outcome`
- The demo runs inside the SDK's venv: `cd sdks/<id> && uv run python ../../demo/demo.py --sdk <id>`.
- Dependency direction: `sdks/* → shared`; `demo → shared + the SDK selected`; `report` reads files only.

## 9. Budget ($20 total)
- **Build:** Claude Code on the subscription = $0 extra (confirmed by Kasif 2026-12-19). Native execution.
- **Run:** ~$13 expected. One scenario run ≈ 6 calls, ~24K input / ~3K output tokens; a full demo = ~7 runs. Offline tests only check the code runs, so behaviour debugging happens live: budget ~8 demo-equivalents per SDK.

| | Per run | Per demo (7 runs) | Demos | Total |
|---|---|---|---|---|
| 8 SDKs on DeepSeek V4 Pro | ~$0.013 | ~$0.09 | ~8 each | ~$5.80 |
| Claude Agent SDK on Sonnet 5.5 | ~$0.10 | ~$0.70 | ~8 | ~$5.60 |
| Swap runs (1 per SDK) | | | | ~$0.30 |
| OpenRouter fee (5.5%, one top-up) | | | | ~$1.00 |
| **Run total** | | | | **~$13** |

- **Guards:**
  - One $20 OpenRouter top-up, with a $19 credit limit on the key.
  - `demo.py` logs spend to `report/spend.jsonl` and refuses to start at $15 spent: stop and ask Kasif.
- **Habits:** debug with `--scenario <n>` (one scenario) rather than the full demo; the Claude Agent SDK goes last.

## 10. Approaches considered
- **A. One small file per SDK + one shared live demo; code-level smoke tests only (chosen).** Small and readable. Tests prove the code runs; the transcript, judged by a person, proves behaviour.
- B. v2: the same plus a conformance test suite and offline tests. Machine-checked pass/fail, but +~700 lines.
- C. v1: HTTP shell + black-box suite + bench. ~8K lines, ~$50+.

## 11. Decided by Kasif
- 9 SDKs; dev experience + features as the goal; the refund desk; a simple build.
- DeepSeek via OpenRouter for all but the Claude Agent SDK (Claude Sonnet, swap Haiku).
- $20 total budget; tests only check the code works; behaviour is shown through an e2e run.

## 12. My calls (please check)
- No HTTP server; testing + deployment are scorecard notes.
- The demo prints facts (events, outcomes, ledger), and a person judges them; no assertions.
- Budget guards in section 9.
