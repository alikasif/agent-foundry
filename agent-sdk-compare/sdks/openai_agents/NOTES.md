# openai_agents: notes

OpenAI Agents SDK 0.28 on OpenRouter through `OpenAIChatCompletionsModel`
(Chat Completions, since OpenRouter has no Responses API for these models).

## How each feature maps (checked against current docs with ctx7)
| Feature | Agents SDK way | Native? |
|---|---|---|
| tools | `@function_tool` with a typed `RunContextWrapper` | native |
| MCP | `MCPServerStdio` on the agent (works with mcp v2) | native |
| multi-agent | `handoffs=[refund]` on the triage agent | native |
| structured output | `output_type` was ignored by DeepSeek (markdown back); a `submit_result` tool plus a custom `tool_use_behavior` stop rule | partial |
| streaming | `Runner.run_streamed` + `stream_events()` | native |
| HITL | `needs_approval=True`, `result.interruptions`, `state.approve/reject` | native |
| guardrails | `@tool_input_guardrail` with `pre_approval_tool_input_guardrails=True`, calling the shared `refund_error` | native hook, shared rule |
| persistence | `RunState.to_json()` / `RunState.from_json(..., context_override=...)`; we store the JSON | native |
| memory | none built in for long-term facts (sessions are chat history); JSON file + dynamic instructions | DIY |
| tracing | own tracing (exports to OpenAI); a `TracingProcessor` bridges spans to OTel; `set_trace_processors` is process-wide | partial |
| model via OpenRouter | `AsyncOpenAI(base_url=...)` + `OpenAIChatCompletionsModel` | native |
| testing | no fake model shipped; tests would subclass `Model` | DIY |
| deployment | none; run inside your own service | DIY |

## Friction log
- Triage with an `output_type` answered itself instead of handing off; triage now has
  plain text output and only declines in text.
- DeepSeek V4.1 Flash ignored `output_type`'s JSON schema and wrote markdown. Switched to
  a `submit_result` stop tool; with plain `StopAtTools` the model submitted an empty
  result at once, so a custom stop rule accepts only a valid result.
- Without forced tool use the refund agent sometimes ended with prose; `tool_choice=
  "required"` + `reset_tool_choice=False` fixed it on Flash.
- Provider swap first failed with HTTP 400. Root cause (found while building Pydantic AI):
  OpenRouter sent DeepSeek V4 Pro to Azure, the only provider that allows forced tool
  choice for that model, and Azure rejects a strict/non-strict tool mix. Every model is
  now pinned to one provider (`refund_core/routing.py`) and the swap model is DeepSeek
  V4.1 Flash; the swap then passes with only the model id changed.
- Forced tool choice has a cost: the refund agent sometimes jumps straight to
  `submit_result`. One run submitted a made-up refund id with no `issue_refund` and no
  approval (caught by the demo's ledger check). `submit_result` now refuses a refund id
  the ledger did not issue. One later run also declined at the first turn without
  checking the policy; the final transcript passes all 6, but the model never proposed
  $500, so the cap path was not exercised.
- `set_trace_processors` is global: two agents in one process share one processor.
