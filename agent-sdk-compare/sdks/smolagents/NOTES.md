# smolagents: notes

Hugging Face smolagents 1.26 (`smolagents[openai,mcp,telemetry]`) with `OpenAIModel`
pointed at OpenRouter. `ToolCallingAgent`, not `CodeAgent`: a code action can call
`issue_refund` and `final_answer` in one block, so it cannot stop between them.

## How each feature maps (checked against current docs with ctx7 and the installed source)
| Feature | smolagents way | Native? |
|---|---|---|
| tools | `@tool` functions; the docstring `Args:` section is required | native |
| MCP | `MCPClient` (mcpadapt) does not import with mcp v2; the official client in a `@tool` | DIY |
| multi-agent | the refund agent is a `managed_agents` member of triage, called like a tool | native |
| structured output | `final_answer_checks` validates `final_answer` as a `RefundResult` | partial |
| streaming | `step_callbacks` report each step's tool calls and observations | native |
| HITL | none for tools; `issue_refund` saves the proposal and calls `agent.interrupt()` | DIY |
| guardrails | shared `refund_error` in the tool, before the stop | DIY |
| persistence | memory lives only in the process; we save a brief and the proposal, and resume with a new run | DIY |
| memory | none; JSON file added to the instructions | DIY |
| tracing | OpenInference instrumentation (not GenAI conventions), global provider only | partial |
| model via OpenRouter | `OpenAIModel(api_base=..., extra_body=...)` | native |
| testing | no fake model in the library | DIY |
| deployment | `GradioUI` for a chat demo; no serving API | partial |

## Friction log
- A tool argument named `method` clashes with smolagents' own `method` parameter:
  every `issue_refund` call failed with "got multiple values for argument 'method'".
  The argument is `refund_method` here (the other SDKs use `method`).
- The MCP client (mcpadapt 0.1.20) imports a function mcp v2 removed, like LangGraph's
  adapter; the policy server is called with the official `mcp` client inside a tool.
- No approval primitive: the run is stopped with `agent.interrupt()` on both the refund
  agent and its manager, which surfaces as an `AgentError` we catch.
- No way to save and load agent memory, so a paused refund cannot be resumed after a
  restart. Resume writes the approved refund itself and starts a new refund run told
  what happened.
- The library is synchronous; runs go to `asyncio.to_thread` and progress events are
  sent back to the event loop.
- `refund.task` holds the managed-agent report template; the first resume summary came
  back as "1) SHORT VERSION: ...", so the saved brief is the customer's message.
- Managed agents answer with a long three-part report to the manager (more tokens).
- Tools made with `@tool` all show up as `SimpleTool` spans.
- In the live run the model proposed the valid $120 directly, so the cap path did not run.
