# Agent SDK Compare: refund desk

The same small refund-desk agent built in 9 agent SDKs, each shown working end to end
through one shared live demo, plus a comparison table.

Spec and plan: `agent-home/docs/superpowers/specs/2026-12-19-agent-sdk-compare-design.md`
and `.../plans/2026-12-19-agent-sdk-compare.md`.

## Models (OpenRouter, prices checked 2026-12-19 from `/api/v1/models`, $ per 1M tokens)

| Model id | Input | Output | Used by |
|---|---|---|---|
| `deepseek/deepseek-v4-flash` | 0.09 | 0.18 | default for the 8 non-Claude SDKs |
| `deepseek/deepseek-v4-pro` | 0.88 | 1.51 | swap scenario for the 8 non-Claude SDKs |
| `anthropic/claude-sonnet-5.5` | 2.00 | 10.00 | Claude Agent SDK default |
| `anthropic/claude-haiku-5.5` | 0.10 | 0.50 | Claude Agent SDK swap scenario |

Spend: `GET https://openrouter.ai/api/v1/key` returns `usage` (credits used, all time)
and `limit_remaining`.
