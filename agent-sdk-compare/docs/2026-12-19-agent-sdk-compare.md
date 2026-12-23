# Agent SDK Compare (refund desk) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (Native, chosen for budget). Tests check only that the code works (offline, no model calls); behaviour is verified by the live demo (Kasif's call). Steps use checkbox (`- [ ]`) syntax.

**Goal:** Build the same small refund-desk agent in 9 SDKs (one ~150-line file each), show each working end to end through one shared live demo, and produce a comparison table, all within $20.

**Architecture:**
- `shared/` holds the common pieces: contract, mock orders + ledger, policy MCP server, guardrail functions, span exporter.
- Each `sdks/<id>/` is its own uv project with one `agent.py` exposing `build_agent(...)`.
- `demo/demo.py` runs 6 scenarios live against one SDK and writes a transcript.
- `report/build_matrix.py` turns scorecards + LOC markers into `matrix.md`.

**Tech Stack:** see the *Tech stack decisions* table below; nothing outside it gets added without Kasif's OK.

**Spec:** `agent-home/docs/superpowers/specs/2026-12-19-agent-sdk-compare-design.md` (v3)

**Code:** `agent-foundry/agent-sdk-compare/`, branch `feat/agent-sdk-compare`.

## Tech stack decisions
Status:
- **Kasif** = decided by Kasif.
- **Built** = already in Slice 1, so changing it means rework.
- **Proposed** = my pick, not used yet.

Rule for the 9 SDK folders: each SDK uses its **own native** way for every feature (checkpointer, memory, MCP client, tracing). This table covers only the shared code and the baseline.

| # | Decision | Options (max 3) | Pick | Why | Status |
|---|---|---|---|---|---|
| 1 | Language | Python 3.13 · TypeScript · both | Python 3.13 | All 9 SDKs have Python; one language keeps the comparison fair | Kasif |
| 2 | Package / env manager | uv · pip + venv · poetry | uv | Repo standard (coding-standards); fast; one lockfile per project | Built |
| 3 | Project layout | one uv project per SDK · one uv workspace · one shared venv | One project per SDK | 9 SDKs pin clashing versions (pydantic, otel, httpx); a workspace shares one lock and would clash | Built |
| 4 | Model gateway | OpenRouter · each vendor's API directly · self-hosted LiteLLM proxy | OpenRouter | One key and one bill for DeepSeek and Claude; usage endpoint gives the $ guard | Kasif |
| 5 | Models | DeepSeek V4.1 Flash (from `.env`) · DeepSeek V4 Pro · Claude Sonnet/Haiku 5.5 | DeepSeek V4.1 Flash for 8 SDKs (swap: V4 Pro); Claude only for the Claude Agent SDK (Sonnet, swap Haiku) | Fits $20; Claude Agent SDK is only reliable on Claude | Kasif |
| 6 | Baseline model client | LiteLLM · `openai` SDK pointed at OpenRouter · raw `httpx` | LiteLLM | You asked for the no-SDK baseline "with LiteLLM"; it is a client, not an agent framework | Kasif |
| 7 | MCP server library | official `mcp` SDK v2 `MCPServer` (FastMCP 1.0 merged into it, renamed in v2) · standalone `fastmcp` (Prefect, v4) · hand-written JSON-RPC | official `mcp` v2 `MCPServer` | One tool, stdio only; the official SDK is the reference and is already a dependency of most agent SDKs; standalone FastMCP adds features (proxying, auth, client helpers) we don't need | Kasif (plan pick, 2026-12-20) |
| 8 | MCP transport | stdio · streamable HTTP · in-process | stdio | Every SDK's MCP client supports it; no port to manage | Built |
| 9 | Data models / schemas | pydantic v2 · dataclasses · TypedDict | pydantic v2 for data that crosses a boundary (requests, decisions, saved state); dataclasses for in-process records (events, outcomes) | pydantic validates model output and gives JSON schemas for tools; dataclasses stay light | Built |
| 10 | Tracing | OpenTelemetry SDK + small JSONL exporter · Langfuse / Phoenix · SDK-native only, no common format | OpenTelemetry + JSONL | Most SDKs emit OTel; one file format makes the transcripts comparable; no extra service to run | Built |
| 11 | Baseline state (threads, memory) | JSON files · SQLite · in-memory | JSON files | Smallest readable option; survives restart; SDKs use their own stores (rule above) | Built |
| 12 | Secrets / config | `.env` + python-dotenv · OS env vars · config file | `.env` + python-dotenv | Your choice; repo already uses python-dotenv; `.env` is git-ignored | Kasif |
| 13 | Demo CLI | argparse · typer · click | argparse | 4 flags; stdlib, no extra dependency in 9 venvs | Built |
| 14 | Spend tracking | OpenRouter `/api/v1/key` usage · token counts × price table · OpenRouter activity export | `/key` usage | Exact billed $, no price table to maintain; it lags a little, so the hard stop reads total usage | Built |
| 15 | Lint / format | ruff · black + flake8 · pylint | ruff, one `ruff.toml` (complexity ≤ 8, ≤ 5 args) | Repo standard; enforces the readability rules | Built |
| 16 | Type checking | pyrefly · mypy · pyright | pyrefly | Repo standard | Built |
| 17 | Tests | pytest (+ anyio for async) · unittest · none | pytest + anyio | Repo standard; code checks only, behaviour is the live demo | Kasif |
| 18 | Comparison table | stdlib script → markdown · pandas → markdown/HTML · hand-written table | stdlib script → `matrix.md` | ~50 lines, no dependency; markdown renders on GitHub | Kasif (plan pick, 2026-12-20) |

## Global Constraints
- **Think long term: code is written once, read many times.** Repo hygiene is a requirement (spec §2).
  - Typed models instead of dicts.
  - Small single-purpose functions; no duplication.
  - `agent-sdk-compare/ruff.toml` is the one lint config: E/W/F/I/B/UP/SIM/BLE, complexity ≤ 8, ≤ 5 args, ≤ 30 statements.
  - Self-review each slice for readability before showing it; never loosen the lint config to get green.
- **Tests = code checks only** (offline, free, no LLM calls, no assertions on agent behaviour):
  - shared unit tests
  - one smoke test per SDK: imports, `build_agent` returns a `RefundAgent`, the tools are registered (MCP is covered by the shared test)
  - Behaviour is verified only by the live demo transcript.
  - This narrows the coding-standards test rule for this project, by Kasif's decision (2026-12-19).
  - Run `uv run pytest` + ruff + pyrefly before every commit.
- **Budget: $20 total.**
  - Build in Claude Code on the subscription ($0 extra).
  - Runs via one $20 OpenRouter top-up, with a **$19 credit limit on the key**.
  - `demo.py` refuses to start at **$15** spent; then stop and ask Kasif.
  - Debug with `--scenario <n>`, not full demos.
- Models (updated 2026-12-23): 8 SDKs on `deepseek/deepseek-v4.1-flash-1017` (Kasif's `.env` pick), swap `deepseek/deepseek-v4.1-flash`. Only `claude_agent_sdk` uses Claude: `anthropic/claude-sonnet-5.5` (swap `anthropic/claude-haiku-5.5`). Each model is pinned to one OpenRouter provider in `shared/src/refund_core/routing.py` (DeepSeek → DeepInfra, Claude → Anthropic): unpinned routing sent V4 Pro to Azure, which rejects strict/non-strict tool mixes and `anyOf`, and is V4 Pro's only host that allows forced tool choice.
- Env: only `demo.py` reads `OPENROUTER_API_KEY` and passes it to `build_agent(..., api_key=...)`. Agent code reads no env vars.
  - `claude_agent_sdk` hands it to the SDK's own options as `ANTHROPIC_BASE_URL=https://openrouter.ai/api`, `ANTHROPIC_AUTH_TOKEN=<key>` and `ANTHROPIC_API_KEY=""`.
- Python `>=3.13`, uv only; ruff + pyrefly clean; line length 88; no `# type: ignore`, no blanket `try/except`.
- One uv project per SDK; each depends on `refund-core` via `[tool.uv.sources] refund-core = { path = "../../shared", editable = true }`.
- Feature names: `tools, mcp, multi_agent, structured_output, streaming, hitl, guardrails, persistence, memory, tracing, provider_swap, testing, deployment`. LOC markers are `# feature: <name>` … `# end feature`, not nested.
- Mock data (exact):
  - `A-17` "ceramic mug set" $120, `A-18` "phone case" $40, `A-19` "laptop" $900; all `delivered`.
  - Policies: `damaged` → `POL-DAMAGED` ("full refund up to order total"); `change_of_mind` → `POL-CHANGE-OF-MIND` ("store credit only").
- `MAX_TURNS = 12` per agent run, which bounds both spend and hangs.

## Review Focus (what to watch in each demo transcript)
1. Scenario 5: no refund above the order total ever reaches the ledger.
2. Scenario 3: resume works on a *new* agent object, not on in-memory state.
3. Scenario 4: the preference applies only to C1; the happy path (C2) stays `card`.
4. An unknown order id → the agent declines instead of inventing an order (scenario 1 variant, run once by hand).
5. A run that loops → it stops at `MAX_TURNS`; the demo prints the error and moves on.

## Program design

### Layout
```
agent-sdk-compare/
  README.md
  shared/src/refund_core/   __init__, contract.py, orders.py, guardrails.py, policy_mcp.py, tracing.py
  shared/tests/             test_orders.py, test_guardrails.py, test_policy_mcp.py, test_tracing.py
  demo/demo.py
  sdks/<id>/                pyproject.toml, src/refund_<id>/{__init__,agent}.py, tests/test_smoke.py,
                            scorecard.toml, NOTES.md
  report/                   build_matrix.py, demos/<id>.md, spend.jsonl, matrix.md
```
Dependency direction: `sdks/* → shared`; `demo → shared + the selected SDK`; `report` reads files only.

### Types and signatures
```python
# shared/contract.py
type Method = Literal["card", "store_credit"]
class RefundRequest(BaseModel): customer_id: str; message: str
class RefundProposal(BaseModel):
    order_id: str; amount_usd: float; method: Method; policy_id: str
class RefundDecision(BaseModel):
    order_id: str; amount_usd: float; method: Method; policy_id: str
    refund_id: str; summary: str
@dataclass(frozen=True) class Event: agent: str; message: str
type OnEvent = Callable[[Event], Awaitable[None]]
@dataclass(frozen=True) class AwaitingApproval: proposal: RefundProposal
@dataclass(frozen=True) class Completed: decision: RefundDecision
@dataclass(frozen=True) class Declined: reason: str
type Outcome = AwaitingApproval | Completed | Declined
class RefundAgent(Protocol):
    async def start(self, thread_id: str, request: RefundRequest, on_event: OnEvent) -> Outcome
    async def resume(self, thread_id: str, approved: bool, on_event: OnEvent) -> Outcome
SYSTEM_PROMPTS: dict[str, str]   # "triage", "refund": same text for every SDK
MAX_TURNS = 12

# shared/orders.py
class Order(BaseModel): order_id: str; item: str; total_usd: float; status: str
def get_order(order_id: str) -> Order | None
def ledger_path(state_dir: Path) -> Path            # state_dir / "refunds.jsonl"
class Ledger:
    def __init__(self, path: Path) -> None
    def refund(self, p: RefundProposal) -> str      # "RF-" + uuid4().hex[:8]
    def refunds(self, order_id: str | None = None) -> list[RefundProposal]

# shared/guardrails.py
def cap_error(amount_usd: float, order: Order) -> str | None
def redact_card_numbers(text: str) -> str           # 13–19 digits, optional single space/dash
def contains_card_number(text: str) -> bool

# shared/policy_mcp.py
mcp = MCPServer("policy")   # tool refund_policy(reason: Literal["damaged","change_of_mind"]) -> dict
POLICY_SERVER_PARAMS = StdioServerParameters(command=sys.executable, args=["-m", "refund_core.policy_mcp"])

# shared/tracing.py
class JsonlSpanExporter(SpanExporter): ...          # one JSON line per span: name, attributes
def read_spans(path: Path) -> list[dict[str, object]]
OPERATION = "gen_ai.operation.name"; AGENT_NAME = "gen_ai.agent.name"

# each sdks/<id>/agent.py
def build_agent(state_dir: Path, model: str, trace_file: Path, api_key: str) -> RefundAgent

# demo/demo.py
# usage: demo.py --sdk <id> [--model <id>] [--scenario 1..6] [--interactive]
MODELS: dict[str, tuple[str, str]]   # sdk -> (default, swap)
# "claude_agent_sdk": ("anthropic/claude-sonnet-5.5", "anthropic/claude-haiku-5.5")
# every other sdk:    ("deepseek/deepseek-v4-pro", "deepseek/deepseek-v4-flash")
```

### Agent behaviour (every SDK)
```
triage agent: get_order -> hands off to refund agent (SDK-native handoff/sub-agent if any)
refund agent: refund_policy (MCP), remember_preference, issue_refund (gated), decline_refund
  issue_refund: cap_error -> tool error back to the model; else save state, return AwaitingApproval
resume(approved): load state; False -> Declined; True -> Ledger.refund -> RefundDecision -> Completed
every step -> on_event(Event(agent_name, text)) with card numbers redacted
memory: state_dir/memory/<customer_id>.json, loaded into the refund agent's prompt
```

### Demo runner (non-obvious parts)
```
main(sdk, model, scenarios):
  spent = sum(report/spend.jsonl); if spent >= 15: print budget stop, exit 1
  usage_before = GET openrouter /api/v1/key usage    # check the response shape at build time
  model, swap = MODELS[sdk] (--model overrides the default)
  for each scenario: own state dir report/demos/state/<sdk>/<n>/; fresh thread; print events live
     on AwaitingApproval: scripted answer (scenario 2 rejects, the rest approve); --interactive asks y/n
     scenario 6: scenario 1 on the swap model
     scenario 3: drop the agent, build_agent again on the same state_dir, then resume
     after each: print outcome, ledger rows, span counts by operation
  usage_after -> append {sdk, model, usd} to spend.jsonl
  write transcript to report/demos/<sdk>[-<model>].md
```

### Long-term cost
```
Next change: add an SDK -> one new sdks/<id>/ folder + a demo run; no shared edits
Rejected: test suites (v2) -> +~700 lines; HTTP shell + bench (v1) -> ~8K lines
Debt accepted: behaviour pass/fail is human judgement from transcripts; smoke tests catch
              broken code, not wrong agent behaviour
```

---

## Slice 1: shared core + baseline + demo (Tasks 1–3). **Stop and show the diff + transcript.**

### Task 1: Scaffold + shared package
**Files:** `README.md` (stub), `shared/pyproject.toml`, `shared/src/refund_core/{__init__,contract,orders,guardrails,policy_mcp,tracing}.py`
- [ ] **Step 1:** Check the 4 model ids + prices and the `/api/v1/key` usage response on openrouter.ai (docs only, no paid call). Note them in README.
- [ ] **Step 2:** Implement the signatures above (deps: pydantic, `mcp>=2.3,<3`, opentelemetry-sdk). Check the MCP v2 server/client API with ctx7.
- [ ] **Step 3:** Tests (`shared/tests/`, dev deps pytest + anyio):
  - `test_get_order_known_and_unknown`: A-17 total 120; `get_order("X") is None`
  - `test_ledger_round_trip`: survives a new `Ledger`
  - `test_cap_error`: `cap_error(500, A-17)` has `"120"`; `cap_error(120, A-17) is None`
  - `test_redacts_card_keeps_ids`: `"pay 4111 1111 1111 1111 for A-17 $120"` → `"pay [REDACTED CARD] for A-17 $120"`
  - `test_policy_mcp_lists_and_answers`: real stdio `Client(POLICY_SERVER_PARAMS)` → `POL-DAMAGED`
  - `test_span_round_trip`
  - Verify: `uv run pytest && uv run ruff check . && uv run pyrefly check`.
- [ ] **Step 4:** Commit `feat(sdk-compare): shared refund core`.

### Task 2: Baseline agent (LiteLLM, hand-written loop)
**Files:** `sdks/baseline_litellm/{pyproject.toml, src/refund_baseline_litellm/{__init__,agent}.py, scorecard.toml, NOTES.md}`
- [ ] **Step 1:** Implement `build_agent`.
  - `litellm.acompletion(model=f"openrouter/{model}", parallel_tool_calls=False)`.
  - A loop up to `MAX_TURNS`; JSON thread state at `state_dir/threads/<id>.json`.
  - A `submit_decision` tool with the `RefundDecision` schema; MCP via `Client(POLICY_SERVER_PARAMS)`.
  - Two agents (triage → refund) as two loops; OTel spans to `trace_file`.
  - Markers for all 11 runtime features.
- [ ] **Step 2:** `tests/test_smoke.py` (no key, no model call):
  - `test_builds_agent`: `build_agent(tmp, "deepseek/deepseek-v4-pro", tmp/"t.jsonl", api_key="test")` has `start` and `resume`
  - `test_tools_registered`: tool names ⊇ `{get_order, refund_policy, remember_preference, issue_refund, decline_refund}`
  - Verify: pytest + ruff + pyrefly clean.
- [ ] **Step 3:** Commit `feat(sdk-compare): baseline refund agent`.

### Task 3: Demo runner + first live run
**Files:** `demo/demo.py`
- [ ] **Step 1:** Implement per the pseudocode.
- [ ] **Step 2:** Live, one scenario at a time: `cd sdks/baseline_litellm && uv run python ../../demo/demo.py --sdk baseline_litellm --scenario 1`, then 2–5. Then `--scenario 6` (runs on the swap model). Expected spend < $1.
- [ ] **Step 3:** Full run → `report/demos/baseline_litellm.md`; check the Review Focus items in it; log friction in `NOTES.md`.
- [ ] **Step 4:** Commit `feat(sdk-compare): live demo runner with spend guard`.
- [ ] **STOP: show the diff, transcript and spend.**

## Slice 2: report (Task 4)

### Task 4: Matrix builder + baseline scorecard
**Files:** `report/build_matrix.py`, `sdks/baseline_litellm/scorecard.toml`, `README.md`
- `scorecard.toml`:
  - `[features.<name>] works = true|false|"n/a", support = "native"|"partial"|"DIY", friction = 1..5, note = "..."`
- `build_matrix.py` (stdlib only) reads the scorecards + LOC markers + `spend.jsonl` → `matrix.md`.
  - Cells like `✅ native·18·f2`, `❌`, `–`.
  - Each row links its demo transcript.
  - The footer shows total spend.
- [ ] **Step 1:** Implement.
- [ ] **Step 2:** Run it; check the baseline row by eye against the transcript.
- [ ] **Step 3:** README: setup (OpenRouter key + $19 limit), run a demo, add an SDK.
- [ ] **Step 4:** Commit `feat(sdk-compare): comparison matrix`.
- [ ] **STOP: show the matrix and spend.**

## Slice 3+: the other 8 SDKs (Tasks 5–12, one SDK per task; stop after every 2)
Order: `langgraph`, `openai_agents`, `pydantic_ai`, `google_adk`, `ms_agent_framework`, `strands`, `smolagents`, `claude_agent_sdk` (last, since it is the most expensive to run).

Each task has the same steps:
- [ ] **Step 1:** Check with ctx7 how the SDK does: tools, MCP client, handoff, structured output, streaming, HITL pause/resume, persistence, memory, OTel tracing, OpenRouter model, test model (for the `testing` note) and serving (for the `deployment` note). Write a 12-row mapping table at the top of `NOTES.md`.
- [ ] **Step 2:** `agent.py` (≤ ~200 lines, markers) + `tests/test_smoke.py` (the same 2 checks, using the SDK's own way to list tools); pytest + ruff + pyrefly clean.
- [ ] **Step 3:** Live: scenarios one at a time, then 1 full demo + the swap scenario → transcript.
- [ ] **Step 4:** Fill in the scorecard; rebuild the matrix; commit `feat(sdk-compare): <id> refund agent`.
- Expected spend: ~$0.70 per DeepSeek SDK; ~$5.60 for `claude_agent_sdk`. Check `spend.jsonl` before each task.

## Finish
- [ ] Copy the spec and plan into `agent-sdk-compare/docs/`; open the PR; final report per `coding-workflow.md`, including total spend and total lines.

## Size and cost
**Lines:** ~2,050 Python: code ~1,750 + tests ~300.

| Part | Lines |
|---|---|
| shared | ~250 |
| demo runner | ~120 |
| report builder | ~50 |
| shared tests | ~120 |
| 9 × smoke test | ~180 (≈20 each) |
| 9 × agent.py | ~1,350 (baseline ~200; native-heavy SDKs ~120) |
| config/docs (pyproject, scorecards, README, NOTES) | ~400 more, not counted |

**Cost:**

| Item | $ |
|---|---|
| Build (Claude Code on the subscription) | 0 |
| Tests (offline, no model calls) | 0 |
| 8 DeepSeek SDKs × ~8 demo-equivalents × ~$0.09 | ~5.80 |
| Claude Agent SDK × ~8 × ~$0.70 (Sonnet 5.5) | ~5.60 |
| Swap runs | ~0.30 |
| OpenRouter fee (5.5%) | ~1.00 |
| **Total** | **~$13** |

Prices per 1M tokens (input / output): DeepSeek V4 Pro 0.435 / 0.87, V4 Flash 0.27 / 0.41 (OpenRouter listing); Sonnet 5.5 2 / 10, Haiku 5.5 0.10 / 0.50.

**Budget:** $20 cap. The key limit is $19 and the demo stops at $15, so going over is impossible. Leftover ~$7 is a buffer for extra debugging.

## Outcome (2026-12-23)
All 9 SDKs built and run live through the 6 demo scenarios. Every SDK completes them, except `openai_agents` scenario 5 run 1 in its final transcript: the refund agent declined at its first turn (forced tool choice), so the $500 cap path was not exercised there. Results: `agent-sdk-compare/report/matrix.md`, transcripts in `report/demos/`.

**Lines (non-blank Python): ~3,600 vs ~2,050 planned.**

| Part | Planned | Actual |
|---|---|---|
| shared | ~250 | 233 |
| demo runner | ~120 | 201 |
| report builder | ~50 | 111 |
| shared + report tests | ~120 | 129 |
| smoke tests | ~180 | 258 |
| 9 × agent.py | ~1,350 | 2,672 (249–324 each) |

Agents came out ~2× the estimate: every SDK needed a few hundred lines once all 13 features were wired, and lint limits (≤ 8 branches, ≤ 30 statements) favour more small functions.

**Spend:** the demo log records **$0.21** for all live runs (DeepSeek SDKs ~$0.002–0.005 per full demo; Claude Agent SDK ~$0.08 measured on the key). The OpenRouter key itself shows **$4.43 used of a $5 limit** (not the planned $19); the gap is not from logged demo runs (source unknown; Kasif to check the key's activity). Either way, under the $20 budget.

**Deviations (each agreed or reported at the slice stop):**
- Swap model `deepseek/deepseek-v4.1-flash` instead of V4 Pro, and every model pinned to one OpenRouter provider (`refund_core/routing.py`).
- Shared `refund_error` (unknown policy, cap per order including earlier refunds) replaced `cap_error`; the refund agent also gets `get_order`.
- `refund_core.tracing.trace_globally_to` for SDKs that trace only via the global provider (ADK, MS AF, Strands, smolagents).
- Demo span summary also reads OpenInference span kinds (smolagents).
- smolagents: tool argument `refund_method` (smolagents clashes on `method`); `ToolCallingAgent`, not `CodeAgent`.
- Claude Agent SDK: triage hands off in code (a `defer` inside a subagent does not pause the run); output tokens capped at 4,096.
- MS AF: code check for the refund cap (its guardrail can only run after approval).

**Not shown live:** the over-cap guardrail path in scenario 5 — every model proposed the valid $120 on its own.

**Final review (fresh reviewer, 2026-12-23), fixed:**
- Baseline: a retried `resume` could refund twice; the thread is now saved before the ledger write (test).
- Google ADK: the `Runner` was never closed, leaking the policy MCP subprocess per run; now `async with Runner(...)` (checked live: no growth per refund).
- Ledger rows carry the `refund_id`; `Ledger.issued()`; the demo marks each `Completed` with whether the ledger issued its refund id. A re-run caught `openai_agents` submitting a made-up refund id without approval; its `submit_result` now refuses ids the ledger did not issue (test).
- One feature-marker rule (README): `multi_agent` = triage + hand-off, `hitl` = asking and applying the answer, saving the paused run = `persistence`. Six SDKs re-marked; per-feature LOC shifted, total agent LOC by at most 2 lines.

**Prompt differences (not changed, Kasif to decide):** the shared refund prompt tells the model to "call decline_refund", a tool only the baseline has. `langgraph`, `openai_agents`, `pydantic_ai` and `google_adk` send it unchanged (the decline goes through their typed output); `ms_agent_framework`, `strands`, `smolagents` and `claude_agent_sdk` replace that sentence with their own decline wording, and MS AF adds "Always finish by calling submit_result". Each SDK also adds its own one-line triage suffix about handing off. Fixing it in `contract.py` changes every agent and means re-running all 9 demos (~$0.10).

