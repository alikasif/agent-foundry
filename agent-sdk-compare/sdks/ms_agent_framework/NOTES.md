# ms_agent_framework: notes

Microsoft Agent Framework 1.29 (`agent-framework-core`, `-openai`, `-orchestrations`)
with `OpenAIChatCompletionClient` pointed at OpenRouter.

## How each feature maps (checked against current docs with ctx7 and the installed source)
| Feature | Agent Framework way | Native? |
|---|---|---|
| tools | `@tool` functions; tools that need the customer are closures over a `Desk` | native |
| MCP | `MCPStdioTool`, opened with `async with` around each run | native |
| multi-agent | `HandoffBuilder` workflow: triage gets a generated `handoff_to_refund` tool | native |
| structured output | a `submit_result` tool that raises `MiddlewareTermination` to end the loop | partial |
| streaming | a `FunctionMiddleware` reports each tool call and result while the workflow streams | native |
| HITL | `@tool(approval_mode="always_require")`; the workflow pauses with a `function_approval_request` | native |
| guardrails | shared `refund_error` inside the tool, which runs only after the human approved | DIY, late |
| persistence | `FileCheckpointStorage` per thread; resume restores the checkpoint and answers the request | native |
| memory | a `ContextProvider` adds the saved preference to the refund agent's instructions | native hook, DIY store |
| tracing | built-in GenAI OTel spans, sent only to the process-wide tracer provider | native |
| model via OpenRouter | OpenAI-compatible client, `extra_body` in `default_options` pins the provider | native |
| testing | no fake chat client in the library | DIY |
| deployment | separate packages: DevUI, A2A, AG-UI, Foundry hosted agents | partial |

## Friction log
- `response_format` with tools: DeepSeek skipped the tools and made up the order total,
  so the answer is a `submit_result` tool instead (same as OpenAI Agents).
- Approval is decided before any tool code runs, and a rejection carries no reason, so
  the guardrail can only run after the human approved. A human may be asked to approve
  an over-cap amount; the ledger write is still blocked. Every other SDK checks first.
  (In the live run the model proposed the valid $120 directly, so this did not show;
  `test_issue_refund_blocks_amount_over_order_total` checks the cap in code.)
- The MCP client needs `tenacity`, which only the `all` extra declares:
  `ModuleNotFoundError` on the first tool call until it was added by hand.
- Agents keep their MCP connection open after a run, and the demo process hung on exit;
  the MCP tool is now opened and closed by our code around each run.
- Handoff needs `require_per_service_call_history_persistence=True` on every agent.
- After the refund agent answers, a handoff workflow waits for the user's next message
  (`HandoffAgentUserRequest`); we read the final answer from that request.
- Resume here is two calls: restore the checkpoint to rediscover the pending request,
  then answer it. The framework also takes both in one call, but building the answer
  needs the request `Content`, which we chose not to save ourselves. Checkpoints are
  found by workflow name, so each thread gets its own folder.
- Tracing uses only the global tracer provider (shared `trace_globally_to`, like ADK).
- `FileCheckpointStorage` is stable; `FileSessionStore` (sessions) is still experimental.
