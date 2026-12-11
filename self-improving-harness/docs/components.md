# Harness component list and gap analysis

Living list. Update it whenever scope or status changes. Last update: 2026-12-11.

- Source for the component ideas: https://www.langchain.com/blog/the-anatomy-of-an-agent-harness (Agent = Model + Harness).
- Goal: a **coding** harness that improves its own code and flow from what it learns (https://lilianweng.github.io/posts/2026-07-04-harness/).
- Status words: `done` built and tried; `partial` exists but incomplete; `missing` not built.
- How v1 went, live results and open minor items: [notes/v1.md](notes/v1.md).
- Design: [specs/2026-11-26-v1-terminal-codeact-design.md](specs/2026-11-26-v1-terminal-codeact-design.md). Plan: [plans/2026-11-26-v1-terminal-codeact.md](plans/2026-11-26-v1-terminal-codeact.md). Web search: [specs/2026-12-06-web-search-design.md](specs/2026-12-06-web-search-design.md). Memory: [specs/2026-12-06-memory-design.md](specs/2026-12-06-memory-design.md). Goal mode: [specs/2026-12-10-goal-mode-design.md](specs/2026-12-10-goal-mode-design.md).

## Planned capabilities and where they stand

| # | Planned capability | State | What exists / what is missing |
|---|---|---|---|
| 1 | Coding harness, simple first | done | `sih chat <folder>` |
| 2 | Claude Code-style terminal | done | `/goal`, `/diff`, `/apply`, `/usage`, `/plan`, `/reset`, `/exit`, Ctrl+C |
| 3 | Understand the request, then plan | done | plan gate; plan quality depends on the model |
| 4 | Bash + persistent Python (CodeAct) | done | `bash`, `python` tools |
| 5 | Agent decides when to use code | done | by prompt; 3 live checks passed |
| 6 | Docker sandbox | done | non-root, limits, network on (`--no-network`) |
| 7 | Filesystem + git for the agent | done | works on a copy; git inside the sandbox only |
| 8 | Prompts and tool descriptions as data | done | `src/harness/prompts/` |
| 9 | Traces | done | `sessions/*.jsonl`, secrets removed; read back for the estimate history |
| 10 | ADK, LiteLLM, OpenRouter, Python | done | SQLite holds the agent's memory (row 16) |
| 11 | Self-verification | partial | asked for in the prompt; enforced only in goal mode, where the harness runs the check |
| 12 | Hooks / middleware | partial | only the plan gate |
| 13 | Planning for long tasks | done | plan kept across messages, shown to the agent, `plan.md` in the session folder, `/plan` |
| 14 | Cost metering | done | tokens, dollars and time per turn and per chat (`/usage`), in the trace; a spending cap only in goal mode |
| 14a | Cost and time estimate with the plan | done | host-computed line under each plan; defaults, then learned from past turns; rough |
| 15 | Goal mode (run until done) | done | `/goal <text>`: plan in a read-only sandbox, you approve, rounds until the check passes or a limit (5 rounds, $0.25, 15 min); one live run; [design](specs/2026-12-10-goal-mode-design.md) |
| 16 | Memory across chats | done | SQLite notes in `~/.sih/memory.db`; the agent keeps them with `remember`, `recall`, `update`, `forget`; the 5 most relevant reach the model with a message; `/memory`, `/forget N`; keyword search, no embeddings; [design](specs/2026-12-06-memory-design.md) |
| 17 | Context management | missing | long chats overflow |
| 18 | Search | done | `web_search` for any task (Tavily, 3-5 query variants merged; one line on screen, results in the trace); needs `TAVILY_API_KEY`; off with `--no-network`; 3 calls per message |
| 19 | Subagents | missing | single agent |
| 20 | Skills, MCP | missing | |
| 21 | Benchmark: 30+ tasks, pass/fail, train/validation/test split, repeats | missing | needed to prove any improvement |
| 22 | Protected judge (grader, limits, history the agent cannot edit) | missing | existed in the old stage 1 (branch `feat/self-improving-harness`); not in v1 |
| 23 | Self-improvement: prompts and rules | missing | after the benchmark |
| 24 | Self-improvement: its own code and flow | missing | the original goal |
| 25 | Improving the improver | missing | last stage |
| 26 | Article | missing | after results |

Count: 16 done, 2 partial, 9 missing (27 rows, about 59% done).

## Stages toward self-improvement

| Stage | State |
|---|---|
| 1-2 base harness, sandbox, bash | done |
| 3 benchmark and baseline | missing (will run on the goal loop) |
| 4 hooks and verification | partial: plan gate, goal check |
| 5 improves prompts, rules, tool descriptions | missing |
| 6 improves its own code and flow | missing |
| 7 improves the improver | missing |
| Article | missing |

Next order: benchmark and judge (21, 22) -> improve loop (23-25).

## Notes
- The first design (kernel + self-editable harness, stage 1) is parked on branch `feat/self-improving-harness`. The owner asked to redo it simply; its judge ideas may be reused for #21-22.
- `agent-foundry/codeact_agent` is earlier work this one borrowed ideas from.
