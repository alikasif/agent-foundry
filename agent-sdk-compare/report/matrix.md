# Agent SDK comparison

Cell = works (from the demo transcript) · support · feature LOC · friction 1 (easy) to 5 (fought it). `–` = not shown by the demo, scorecard note only. Agent LOC = all non-blank lines in the SDK's `src/`; feature LOC counts only code marked for that feature, not the shared loop.

| SDK | agent LOC | tools | mcp | multi_agent | structured_output | streaming | hitl | guardrails | persistence | memory | tracing | provider_swap | testing | deployment |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| [baseline_litellm](demos/baseline_litellm.md) | 323 | ✅ DIY·26·f2 | ✅ DIY·5·f3 | ✅ DIY·6·f3 | ✅ DIY·3·f2 | ✅ DIY·2·f2 | ✅ DIY·8·f3 | ✅ DIY·5·f2 | ✅ DIY·9·f3 | ✅ DIY·18·f2 | ✅ DIY·3·f3 | ✅ native·0·f1 | – DIY·17·f2 | – DIY·0·f4 |

Logged spend: $0.0139
