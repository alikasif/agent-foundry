# langgraph: notes

LangGraph 1.3 + LangChain 1.7 (`create_agent`), langchain-openrouter, SQLite
checkpointer and store, LangSmith in OpenTelemetry mode.

## How each feature maps (checked against current docs with ctx7)
| Feature | LangGraph way | Native? |
|---|---|---|
| tools | `@tool` functions | native |
| MCP | `langchain-mcp-adapters` **does not import with mcp v2** (0.3.1); wrapped the official mcp client in a `@tool` | partial |
| multi-agent | two `create_agent` agents in a parent `StateGraph`; a node hands the refund agent a clean brief | native (graph), handoff brief by hand |
| structured output | `response_format=ToolStrategy(Model)` | native |
| streaming | `astream(stream_mode="updates", subgraphs=True)` | native |
| HITL | `interrupt()` inside the tool, `Command(resume=...)` | native |
| guardrails | shared `refund_error` called in the tool; redaction on events | DIY |
| persistence | `AsyncSqliteSaver` checkpointer, resume by thread id | native |
| memory | `AsyncSqliteStore` + `ToolRuntime.store` + `@dynamic_prompt` | native |
| tracing | LangSmith `Client(tracing_mode="otel", otel_tracer_provider=...)` as a callback | partial (needs LangSmith client in otel mode) |
| model via OpenRouter | `ChatOpenRouter` | native |
| testing | `GenericFakeChatModel` exists, but it cannot bind tools | partial |
| deployment | LangGraph Platform / `langgraph dev` server | native (not exercised) |

## Friction log
- First live run: the refund agent called `issue_refund` 4 times (4 approvals, 4 refunds)
  and sent the reason ("damaged") as the policy id. Fixed in the shared guardrail
  (`refund_error`: known policy ids, refunds per order capped at the total), which every
  SDK now uses, and a clearer shared prompt.
- Sharing the triage transcript with the refund agent made it loop on `get_order` until
  the recursion limit. Fixed by a node that starts the refund agent on a clean brief.
- Parent-graph stream updates repeat the subgraph messages; filtered by namespace.
- Type checking: `StateGraph` with a `typing.TypedDict` state fails pyrefly's bounds; a
  pydantic state works. `@dynamic_prompt` needs `ModelRequest[Customer]` or
  `create_agent` has no matching overload.
- Spans include full prompts and completions, so a card number in the customer message
  lands in the trace file (not in agent output).
- Agent file is ~365 lines, about the same as the no-SDK baseline: the native features
  save loop code, but streaming translation, outcome mapping and the MCP wrapper add it
  back.
