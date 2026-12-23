# Agent SDK Compare: refund desk

The same small refund-desk agent built in 9 agent SDKs. Each one is shown working end
to end through one shared live demo, and the results go into one comparison table:
[`report/matrix.md`](report/matrix.md).

Spec and plan: [`docs/`](docs/) (copied from agent-home, where they are maintained).
The plan ends with the outcome: actual lines, spend and deviations.

## Folders
- `shared/`: what every SDK uses: the agent contract and prompts, mock orders and the
  refund ledger, the policy MCP server, guardrails, the trace exporter.
- `sdks/<id>/`: one uv project per SDK. `src/refund_<id>/agent.py` is the file to read;
  `NOTES.md` is the friction log, `scorecard.toml` the scores.
- `demo/demo.py`: runs one SDK live through 6 scenarios and writes a transcript.
- `report/`: transcripts (`demos/`), spend log, `build_matrix.py` and `matrix.md`.
- `docs/`: the design spec and the implementation plan.

## Setup
1. Create an OpenRouter key with a **$19 credit limit** and top up $20.
2. Copy `.env.example` to `.env` (git-ignored) and set `OPENROUTER_API_KEY`. Optional:
   `MODEL` picks the DeepSeek model for the non-Claude SDKs.

## Run
```bash
cd sdks/baseline_litellm
uv sync
uv run pytest                                   # offline code checks
uv run python ../../demo/demo.py --sdk baseline_litellm --scenario 1   # one scenario
uv run python ../../demo/demo.py --sdk baseline_litellm                # all 6
uv run python ../../report/build_matrix.py      # rebuild report/matrix.md
```
The demo refuses to start once the key has used $15.

## Add an SDK
1. `sdks/<id>/` with its own `pyproject.toml` (depend on `refund-core` via
   `[tool.uv.sources] refund-core = { path = "../../shared", editable = true }`).
2. `src/refund_<id>/agent.py` exposing
   `build_agent(state_dir, model, trace_file, api_key) -> RefundAgent`, using the SDK's
   own way for each feature, with `# feature: <name>` ... `# end feature` markers.
   Markers are never nested, and mark only what a feature adds, so columns compare:
   - `multi_agent`: the triage agent and the hand-off. The refund agent is the main
     agent and stays unmarked.
   - `hitl`: asking for approval and applying the answer. The ledger write stays
     unmarked; saving the paused run is `persistence`.
   - `tools`: the plain tools. Lines a tool needs for another feature carry that
     feature's marker.
3. `tests/test_smoke.py`, `NOTES.md`, `scorecard.toml`; run the demo; rebuild the matrix.

## Models (OpenRouter, $ per 1M tokens, checked 2026-12-23)
Every DeepSeek model is pinned to DeepInfra in `shared/src/refund_core/routing.py`:
providers differ in which tool schemas they accept, so unpinned routing made results
depend on luck. The Claude Agent SDK reaches OpenRouter through its
Anthropic-compatible endpoint, which takes no provider setting, so Claude is not pinned.

| Model id | Input | Output | Used by |
|---|---|---|---|
| `deepseek/deepseek-v4.1-flash-1017` (`MODEL` in `.env`) | 0.10 | 0.40 | default, 8 non-Claude SDKs |
| `deepseek/deepseek-v4.1-flash` | 0.11 | 0.34 | swap scenario, 8 non-Claude SDKs (DeepInfra) |
| `anthropic/claude-sonnet-5.5` | 2.00 | 10.00 | Claude Agent SDK default |
| `anthropic/claude-haiku-5.5` | 0.10 | 0.50 | Claude Agent SDK swap scenario |
