# google_adk: notes

Google ADK 2.17 (`google-adk[mcp,db]`) with `LiteLlm` to reach OpenRouter.

## How each feature maps (checked against current docs with ctx7)
| Feature | ADK way | Native? |
|---|---|---|
| tools | plain functions; `ToolContext` injected by name | native |
| MCP | `McpToolset(StdioConnectionParams(...))` | native |
| multi-agent | `sub_agents=[refund]`; the model calls `transfer_to_agent` | native |
| structured output | `output_schema=RefundResult` + `output_key` (tools still allowed) | native |
| streaming | `runner.run_async` events (calls, responses, text) | native |
| HITL | `tool_context.request_confirmation(...)`; answer with an `adk_request_confirmation` function response | native |
| guardrails | shared `refund_error` in the tool before asking for approval | DIY rule |
| persistence | `DatabaseSessionService("sqlite+aiosqlite:///...")`; resume by session id | native |
| memory | `user:` state prefix persists across a user's sessions; `{user:refund_method?}` in the instruction | native |
| tracing | built-in OTel spans (`invoke_agent`, `execute_tool`, `generate_content`) on the global provider | native, global |
| model via OpenRouter | `LiteLlm(model="openrouter/...", extra_body=...)` | partial (via LiteLLM) |
| testing | no fake model in the docs for agent flows | DIY |
| deployment | `adk api_server`, `adk web`, Agent Engine / Cloud Run | native |

## Friction log
- `pip install google-adk` resolved to 1.10 (a year old) because our OpenTelemetry floor
  was newer than ADK's cap (`<=1.45.2`); the shared floor was lowered.
- `DatabaseSessionService` needs the `db` extra (sqlalchemy) and `aiosqlite`.
- After `request_confirmation`, ADK let the model keep going: it wrote a placeholder
  decision ("PENDING-HUMAN-APPROVAL") before the run paused. The outcome is still right
  because we check for a pending confirmation first, but `output_key` briefly held a fake
  result.
- Resuming needs the pending `adk_request_confirmation` call id; we read it back from the
  session events (no "pending approvals" helper).
- Tracing uses the process-wide tracer provider, which can be set only once, so one
  exporter is installed and pointed at each agent's trace file.
- Pyrefly warns that `LlmAgent` is abstract (it is a pydantic model with ABCMeta).
- Windows console: an arrow in a model reply crashed `print` under cp1252; the demo now
  writes UTF-8.
