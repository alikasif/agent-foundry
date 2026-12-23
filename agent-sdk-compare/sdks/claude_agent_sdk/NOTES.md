# claude_agent_sdk: notes

Claude Agent SDK 0.2.204 (bundled Claude Code CLI) on `anthropic/claude-sonnet-5.5`,
swap `anthropic/claude-haiku-5.5`, through OpenRouter's Anthropic-compatible endpoint
(`ANTHROPIC_BASE_URL`, `ANTHROPIC_AUTH_TOKEN`). Each turn runs the CLI as a subprocess.

## How each feature maps (checked against current docs and the installed source)
| Feature | Claude Agent SDK way | Native? |
|---|---|---|
| tools | `@tool` functions served by an in-process SDK MCP server | native |
| MCP | the policy server as a stdio entry in `mcp_servers` | native |
| multi-agent | `AgentDefinition` subagents exist, but a deferred call inside one does not pause the run; triage hands off in code | partial |
| structured output | `output_format` JSON schema -> `ResultMessage.structured_output` | native |
| streaming | the `query()` message stream: each `ToolUseBlock` becomes an event | native |
| HITL | `PreToolUse` hook returns `"defer"`; the result carries `deferred_tool_use` | native |
| guardrails | the same hook denies with the shared `refund_error` reason before deferring | DIY rule, native hook |
| persistence | sessions on disk; resume with the session id and no prompt re-fires the hook | native |
| memory | none for per-customer facts (agent memory is per agent); JSON file in the prompt | DIY |
| tracing | the CLI exports OTel only over OTLP from its own process; our spans from the stream | DIY |
| model via OpenRouter | env vars; no request-body passthrough, so no provider pin | partial |
| testing | no fake model; `testing` only checks session stores | DIY |
| deployment | runs anywhere the CLI runs (hosting guide, containers); no serving API | partial |

## Friction log
- A `"defer"` from a hook inside a subagent ended the subagent with no output instead
  of pausing the run; the main agent retried and gave up. Not in the docs. Triage now
  runs as its own `query()` and hands off in code, as Pydantic AI does.
- `tools=[]` also removes the `Agent` tool that subagents need.
- The CLI asks for 128K output tokens per call; OpenRouter reserves credit for that and
  returned 402 near the key limit. `CLAUDE_CODE_MAX_OUTPUT_TOKENS=4096` fixed it.
- `cwd` must exist before the CLI starts (`WinError 267` otherwise).
- Isolation takes care: `setting_sources=[]` and a private `CLAUDE_CONFIG_DIR`, so the
  CLI never reads this machine's settings, memory or Claude login.
- The resume needs nothing but the session id: the deferred call is still in the
  transcript, and the hook answers allow or deny on the second pass.
- Provider routing cannot be pinned through the Anthropic-compatible endpoint.
- Each run starts a subprocess, plus the stdio MCP server.
- In the live run the model proposed the valid $120 directly, so the cap path did not run.
