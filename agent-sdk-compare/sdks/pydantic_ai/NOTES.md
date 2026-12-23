# pydantic_ai: notes

Pydantic AI 2.83 (`pydantic-ai-slim[openrouter,mcp]`) with `OpenRouterModel`.

## How each feature maps (checked against current docs with ctx7)
| Feature | Pydantic AI way | Native? |
|---|---|---|
| tools | plain functions with `RunContext[Desk]` deps, wrapped in `Tool(..., strict=True)` | native |
| MCP | `MCPToolset` over a FastMCP `StdioTransport` (v2 uses the standalone FastMCP client) | native |
| multi-agent | two agents, programmatic hand-off in our code (the documented pattern) | native pattern, a few lines of code |
| structured output | `output_type=[ToolOutput(RefundResult), DeferredToolRequests]` | native |
| streaming | `event_stream_handler` with typed tool call / result events | native |
| HITL | tool raises `ApprovalRequired`; run ends with `DeferredToolRequests`; resume with `build_results(approvals=...)` | native |
| guardrails | shared `refund_error` in the tool, raised as `ModelRetry` before asking for approval | DIY rule, native retry |
| persistence | `ConversationTypeAdapter` dumps/loads the paused conversation | native |
| memory | none for long-term facts; JSON file + dynamic `instructions` function | DIY |
| tracing | `Instrumentation(InstrumentationSettings(tracer_provider=...))` emits GenAI OTel spans | native |
| model via OpenRouter | `OpenRouterModel` + `OpenRouterModelSettings(openrouter_provider=...)` | native |
| testing | `TestModel` / `FunctionModel` ship with the library | native |
| deployment | no serving story in the core; agents can be exposed via A2A | partial |

## Friction log
- V2 renamed things: `MCPServerStdio` is gone (use `MCPToolset`), `instrument=` moved to
  `capabilities=[Instrumentation(...)]`; error messages point to the migration guide.
- Tools from the MCP server are sent as strict, ours were not; one provider rejected the
  mix, so our tools are declared `strict=True` too.
- With strict schemas DeepSeek V4 Pro answered `"null"` (a string) for an optional
  field; the triage output was reduced to one nullable `order_id`.
- Structured output is a forced tool call, which on DeepSeek V4 Pro only one provider
  supports; this drove the provider pinning in `refund_core/routing.py`.
- Smallest agent file so far (~307 lines): most features are one parameter.
