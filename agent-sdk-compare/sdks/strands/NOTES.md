# strands: notes

AWS Strands Agents 1.70 (`strands-agents`) with `OpenAIModel` pointed at OpenRouter.

## How each feature maps (checked against current docs with ctx7 and the installed source)
| Feature | Strands way | Native? |
|---|---|---|
| tools | `@tool` functions; tools that write the ledger or memory are closures | native |
| MCP | `MCPClient` opened with `with`, its `list_tools_sync()` given to the agent | native |
| multi-agent | `Swarm`: triage gets a generated `handoff_to_agent` tool | native |
| structured output | `structured_output_model=RefundResult` on the refund agent | native |
| streaming | `BeforeToolCallEvent` / `AfterToolCallEvent` hooks report progress | native |
| HITL | a `BeforeToolCallEvent` hook calls `event.interrupt(...)`; resume with an `interruptResponse` | native |
| guardrails | the same hook runs the shared `refund_error` first and sets `cancel_tool` | DIY rule, native hook |
| persistence | `SnapshotSessionManager` on the swarm restores it, interrupt included | native |
| memory | `MemoryManager` plugin over a `FileMemoryStore`, injected into model calls | native |
| tracing | built-in GenAI OTel spans (also memory search/inject), global provider only | native |
| model via OpenRouter | `OpenAIModel(client_args={base_url}, params={"extra_body": ...})` | native |
| testing | no fake model in the library | DIY |
| deployment | built-in A2A server; deployment guides for Lambda, Fargate, AgentCore | partial |

## Friction log
- Approval and guardrail live in one hook that runs before the tool, so invalid amounts
  never reach the human. (In the live run the model proposed the valid $120 directly.)
- Memory injection is per model call and by default only on user turns: the model calls
  inside the tool loop, where the refund method is chosen, never saw the saved
  preference until `trigger="everyTurn"` was set. The default `<memory>` XML block was
  also ignored by DeepSeek; a `format` callback renders it as a plain sentence.
- Memory search is keyword overlap, so our tool writes a fixed `refund preference:` line
  and the injection uses a fixed query.
- `FileSessionManager` is deprecated (removed in v2); `SnapshotSessionManager` replaces it.
- An `MCPClient` passed straight into `tools` manages its own lifecycle and clashes
  with `with`; the explicit form (`with` + `list_tools_sync()`) works.
- The interrupt id must be saved by us to answer it after a restart.
- Strands logs a warning that DeepSeek's reasoning content is dropped between turns.
- Tracing uses only the global tracer provider (shared `trace_globally_to`).
