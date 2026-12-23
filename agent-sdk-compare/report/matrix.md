# Agent SDK comparison

Cell = works (from the demo transcript) · support · feature LOC · friction 1 (easy) to 5 (fought it). `–` = not shown by the demo, scorecard note only. Agent LOC = all non-blank lines in the SDK's `src/`; feature LOC counts only code marked for that feature, not the shared loop.

| SDK | agent LOC | tools | mcp | multi_agent | structured_output | streaming | hitl | guardrails | persistence | memory | tracing | provider_swap | testing | deployment |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| [baseline_litellm](demos/baseline_litellm.md) | 324 | ✅ DIY·26·f2 | ✅ DIY·5·f3 | ✅ DIY·6·f3 | ✅ DIY·3·f2 | ✅ DIY·2·f2 | ✅ DIY·8·f3 | ✅ DIY·9·f2 | ✅ DIY·9·f3 | ✅ DIY·18·f2 | ✅ DIY·3·f3 | ✅ native·0·f1 | – DIY·23·f2 | – DIY·0·f4 |
| [claude_agent_sdk](demos/claude_agent_sdk.md) | 320 | ✅ native·6·f2 | ✅ native·3·f1 | ✅ partial·8·f4 | ✅ native·1·f1 | ✅ native·10·f1 | ✅ native·14·f2 | ✅ DIY·3·f1 | ✅ native·8·f1 | ✅ DIY·20·f2 | ✅ DIY·7·f3 | ✅ native·0·f1 | – DIY·24·f3 | – partial·0·f3 |
| [google_adk](demos/google_adk.md) | 249 | ✅ native·4·f1 | ✅ native·5·f1 | ✅ native·22·f1 | ✅ native·1·f2 | ✅ native·5·f1 | ✅ native·11·f3 | ✅ DIY·2·f1 | ✅ native·5·f2 | ✅ native·8·f1 | ✅ native·2·f2 | ✅ native·0·f1 | – DIY·25·f3 | – native·0·f1 |
| [langgraph](demos/langgraph.md) | 311 | ✅ native·5·f1 | ✅ partial·7·f4 | ✅ native·38·f3 | ✅ native·3·f2 | ✅ native·10·f2 | ✅ native·5·f1 | ✅ DIY·2·f2 | ✅ native·2·f1 | ✅ native·18·f2 | ✅ partial·5·f3 | ✅ native·0·f1 | – partial·25·f3 | – native·0·f2 |
| [ms_agent_framework](demos/ms_agent_framework.md) | 293 | ✅ native·5·f1 | ✅ native·5·f3 | ✅ native·16·f2 | ✅ partial·4·f3 | ✅ native·24·f2 | ✅ native·8·f2 | ✅ DIY·3·f3 | ✅ native·13·f2 | ✅ partial·23·f1 | ✅ native·2·f2 | ✅ native·0·f1 | – DIY·39·f3 | – partial·0·f2 |
| [openai_agents](demos/openai_agents.md) | 317 | ✅ native·5·f1 | ✅ native·3·f1 | ✅ native·21·f2 | ✅ partial·16·f4 | ✅ native·3·f1 | ✅ native·27·f1 | ✅ native·9·f2 | ✅ native·11·f2 | ✅ DIY·15·f2 | ✅ partial·23·f3 | ✅ native·0·f2 | – DIY·25·f3 | – DIY·0·f4 |
| [pydantic_ai](demos/pydantic_ai.md) | 264 | ✅ native·4·f1 | ✅ native·3·f2 | ✅ native·12·f2 | ✅ native·1·f2 | ✅ native·13·f1 | ✅ native·15·f1 | ✅ DIY·2·f1 | ✅ native·6·f1 | ✅ DIY·14·f2 | ✅ native·3·f1 | ✅ native·0·f2 | – native·25·f1 | – partial·0·f3 |
| [smolagents](demos/smolagents.md) | 309 | ✅ native·8·f3 | ✅ DIY·12·f4 | ✅ native·12·f2 | ✅ partial·8·f2 | ✅ native·17·f2 | ✅ DIY·11·f4 | ✅ DIY·2·f1 | ✅ DIY·19·f4 | ✅ DIY·16·f2 | ✅ partial·5·f2 | ✅ native·0·f1 | – DIY·24·f3 | – partial·0·f3 |
| [strands](demos/strands.md) | 290 | ✅ native·5·f1 | ✅ native·3·f2 | ✅ native·11·f1 | ✅ native·1·f1 | ✅ native·18·f1 | ✅ native·8·f2 | ✅ DIY·4·f1 | ✅ native·7·f2 | ✅ native·35·f3 | ✅ native·2·f2 | ✅ native·0·f1 | – DIY·24·f3 | – partial·0·f2 |

Logged spend: $0.2072
