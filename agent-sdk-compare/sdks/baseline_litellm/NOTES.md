# baseline_litellm: notes

No agent SDK: LiteLLM for model calls, everything else hand-written.

## Friction log
- LiteLLM's `acompletion` return type is a union with the streaming wrapper; needs two
  `isinstance` asserts to satisfy the type checker.
- Every feature is DIY: tool loop, handoff, approval pause, thread state, memory, MCP
  bridge (list MCP tools, convert schemas), spans, redaction.
