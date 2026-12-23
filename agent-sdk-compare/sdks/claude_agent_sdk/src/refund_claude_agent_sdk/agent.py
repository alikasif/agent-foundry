"""Refund desk built with the Claude Agent SDK (Claude Code as a library).

Native pieces: in-process SDK MCP tools, a stdio MCP server, a `PreToolUse` hook that
denies bad refunds and returns "defer" to pause for approval, sessions that resume
the deferred call after a restart, `output_format` for the typed answer and the
message stream for progress.
Claude reaches OpenRouter through its Anthropic-compatible endpoint.
"""

import json
import sys
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    HookContext,
    HookMatcher,
    McpSdkServerConfig,
    ResultMessage,
    SdkMcpTool,
    ToolUseBlock,
    create_sdk_mcp_server,
    query,
    tool,
)
from claude_agent_sdk.types import McpStdioServerConfig
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from pydantic import BaseModel

from refund_core.contract import (
    MAX_TURNS,
    SYSTEM_PROMPTS,
    AwaitingApproval,
    Completed,
    Declined,
    Event,
    OnEvent,
    Outcome,
    RefundDecision,
    RefundProposal,
    RefundRequest,
)
from refund_core.guardrails import redact_card_numbers, refund_error
from refund_core.orders import Ledger, ledger_path
from refund_core.orders import get_order as find_order
from refund_core.tracing import AGENT_NAME, OPERATION, JsonlSpanExporter

OPENROUTER = "https://openrouter.ai/api"  # Anthropic-compatible endpoint
DESK = "mcp__desk__"
ISSUE_REFUND = f"{DESK}issue_refund"
METHOD = {"type": "string", "enum": ["card", "store_credit"]}


class TriageResult(BaseModel):
    """The order the customer means; None when there is no such order."""

    order_id: str | None = None


class RefundResult(BaseModel):
    decision: RefundDecision | None = None
    decline_reason: str | None = None


@dataclass
class Desk:
    """One run's customer and folder, and the human's answer once there is one."""

    customer_id: str
    state_dir: Path
    approved: bool | None = None

    @property
    def ledger(self) -> Ledger:
        return Ledger(ledger_path(self.state_dir))

    @property
    def preference_file(self) -> Path:
        return self.state_dir / "memory" / f"{self.customer_id}.json"


def build_agent(
    state_dir: Path, model: str, trace_file: Path, api_key: str
) -> "ClaudeAgent":
    """Create the refund agent; the bundled Claude Code CLI runs each turn."""
    # Point the CLI at OpenRouter and at its own config folder, so it never uses a
    # Claude login or settings from this machine.
    env = {
        "ANTHROPIC_BASE_URL": OPENROUTER,
        "ANTHROPIC_AUTH_TOKEN": api_key,
        "ANTHROPIC_API_KEY": "",
        "ANTHROPIC_DEFAULT_HAIKU_MODEL": "anthropic/claude-haiku-5.5",
        "CLAUDE_CONFIG_DIR": str(state_dir / "claude"),
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        # The CLI asks for 128K output tokens per call by default; OpenRouter
        # reserves credit for all of them.
        "CLAUDE_CODE_MAX_OUTPUT_TOKENS": "4096",
    }
    # feature: tracing
    # The CLI exports OTel only over OTLP from its own process; spans are ours.
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(JsonlSpanExporter(trace_file)))
    # end feature
    return ClaudeAgent(state_dir, model, env, provider)


class ClaudeAgent:
    """Triage, then (in code) the refund agent; approvals defer the refund run."""

    tool_names = frozenset({"get_order", "remember_preference", "issue_refund"}) | {
        "refund_policy"  # from the MCP server; declining is part of the output format
    }

    def __init__(
        self, state_dir: Path, model: str, env: dict[str, str], tracer: TracerProvider
    ) -> None:
        self._dir = state_dir
        self._dir.mkdir(parents=True, exist_ok=True)  # the CLI's working directory
        self._model = model
        self._env = env
        self._tracer = tracer.get_tracer("refund_claude_agent_sdk")

    async def start(
        self, thread_id: str, request: RefundRequest, on_event: OnEvent
    ) -> Outcome:
        desk = Desk(request.customer_id, self._dir)
        # feature: multi_agent
        # A deferred call inside a subagent ends the subagent instead of pausing the
        # run, so triage hands off in code and the refund agent runs on its own.
        triage = await self._run("triage", request.message, self._triage(), on_event)
        order = TriageResult.model_validate(triage.structured_output or {})
        if not order.order_id:
            return Declined(redact_card_numbers(triage.result or "no such order"))
        brief = f"Customer message: {request.message}\nOrder: {order.order_id}"
        await on_event(Event("triage", f"hands off order {order.order_id}"))
        # end feature
        result = await self._run("refund", brief, self._refund(desk), on_event)
        return self._outcome(thread_id, desk, result)

    async def resume(
        self, thread_id: str, approved: bool, on_event: OnEvent
    ) -> Outcome:
        # feature: persistence
        path = self._thread_file(thread_id)
        if not path.exists():
            raise ValueError(f"thread {thread_id} is not awaiting approval")
        saved = json.loads(path.read_text("utf-8"))
        path.unlink()
        desk = Desk(saved["customer_id"], self._dir, approved=approved)
        options = self._refund(desk)
        options.resume = saved["session_id"]
        # end feature
        # feature: hitl
        # No new prompt: the deferred issue_refund call fires the hook again.
        result = await self._run("refund", _no_prompt(), options, on_event)
        # end feature
        return self._outcome(thread_id, desk, result)

    def _triage(self) -> ClaudeAgentOptions:
        prompt = SYSTEM_PROMPTS["triage"] + (
            " Reply with the order_id, or null if there is no such order."
        )
        return self._options(
            prompt, [f"{DESK}get_order"], TriageResult, Desk("", self._dir)
        )

    def _refund(self, desk: Desk) -> ClaudeAgentOptions:
        prompt = SYSTEM_PROMPTS["refund"].replace(
            "call decline_refund", "give a decline_reason"
        ) + _known_preference(desk)
        tools = [
            f"{DESK}get_order",
            f"{DESK}remember_preference",
            "mcp__policy__refund_policy",
        ]
        return self._options(prompt, tools, RefundResult, desk)

    def _options(
        self, prompt: str, tools: list[str], output: type[BaseModel], desk: Desk
    ) -> ClaudeAgentOptions:
        """One CLI run: our prompt and tools only, nothing from this machine."""
        return ClaudeAgentOptions(
            model=self._model,
            system_prompt=prompt,
            tools=[],  # none of Claude Code's built-in tools
            mcp_servers={"desk": _desk_server(desk), "policy": _policy_server()},
            allowed_tools=tools,  # issue_refund is decided by the hook
            hooks={"PreToolUse": [HookMatcher(ISSUE_REFUND, [_gate(desk)])]},
            # feature: structured_output
            output_format={"type": "json_schema", "schema": output.model_json_schema()},
            # end feature
            setting_sources=[],
            max_turns=MAX_TURNS,
            env=self._env,
            cwd=str(self._dir),
        )

    async def _run(
        self,
        agent: str,
        prompt: str | AsyncIterator[dict[str, Any]],
        options: ClaudeAgentOptions,
        on_event: OnEvent,
    ) -> ResultMessage:
        """Stream one CLI run, reporting its tool calls."""
        result: ResultMessage | None = None
        span = {OPERATION: "invoke_agent", AGENT_NAME: agent}
        with self._tracer.start_as_current_span(agent, attributes=span):
            async for message in query(prompt=prompt, options=options):
                if isinstance(message, AssistantMessage):
                    await self._report(agent, message, on_event)
                elif isinstance(message, ResultMessage):
                    result = message
        assert result is not None  # the CLI always ends with a result
        return result

    def _outcome(self, thread_id: str, desk: Desk, result: ResultMessage) -> Outcome:
        """Pause on a deferred refund, otherwise map the typed answer."""
        if result.deferred_tool_use is not None:
            # feature: persistence
            saved = {"customer_id": desk.customer_id, "session_id": result.session_id}
            path = self._thread_file(thread_id)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(saved), "utf-8")
            # end feature
            # feature: hitl
            proposal = RefundProposal.model_validate(result.deferred_tool_use.input)
            return AwaitingApproval(proposal)
            # end feature
        return _answer(result)

    # feature: streaming
    async def _report(
        self, agent: str, message: AssistantMessage, on_event: OnEvent
    ) -> None:
        """Each tool call in the message stream becomes a progress event."""
        for block in message.content:
            if isinstance(block, ToolUseBlock):
                name = block.name.removeprefix(DESK).removeprefix("mcp__policy__")
                text = redact_card_numbers(f"calls {name}({block.input})")
                await on_event(Event(agent, text))
                self._trace_tool(name, agent)

    # end feature

    # feature: tracing
    def _trace_tool(self, name: str, agent: str) -> None:
        attributes = {OPERATION: "execute_tool", AGENT_NAME: agent}
        with self._tracer.start_as_current_span(name, attributes=attributes):
            pass

    # end feature

    def _thread_file(self, thread_id: str) -> Path:
        return self._dir / "threads" / f"{thread_id}.json"


def _answer(result: ResultMessage) -> Outcome:
    """Map the typed answer; without one, the run's text is the decline reason."""
    if result.structured_output is None:
        return Declined(redact_card_numbers(result.result or "no decision"))
    answer = RefundResult.model_validate(result.structured_output)
    if answer.decision is None:
        return Declined(redact_card_numbers(answer.decline_reason or "no decision"))
    summary = redact_card_numbers(answer.decision.summary)
    return Completed(answer.decision.model_copy(update={"summary": summary}))


async def _no_prompt() -> AsyncIterator[dict[str, Any]]:
    return
    yield  # an empty async generator: resume without a new prompt


def _gate(desk: Desk) -> Any:
    """PreToolUse hook for issue_refund: check it, then wait for a human."""

    async def gate(
        hook_input: Any, tool_use_id: str | None, context: HookContext
    ) -> dict[str, Any]:
        proposal = RefundProposal.model_validate(hook_input["tool_input"])
        # feature: guardrails
        refunded = desk.ledger.refunded_total(proposal.order_id)
        if error := refund_error(proposal, refunded):
            return _decision("deny", error)
        # end feature
        # feature: hitl
        if desk.approved is None:
            return _decision("defer", "waiting for a human")
        if desk.approved:
            return _decision("allow", "approved by a human")
        return _decision("deny", "The human rejected this refund.")
        # end feature

    return gate


def _decision(decision: str, reason: str) -> dict[str, Any]:
    output = {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": reason,
    }
    return {"hookSpecificOutput": output}


# feature: mcp
def _policy_server() -> McpStdioServerConfig:
    args = ["-m", "refund_core.policy_mcp"]
    return {"type": "stdio", "command": sys.executable, "args": args}


# end feature


def _desk_server(desk: Desk) -> McpSdkServerConfig:
    """In-process MCP server with the tools that read or write this desk."""
    tools: list[SdkMcpTool[Any]] = [get_order, *_desk_tools(desk)]
    return create_sdk_mcp_server(name="desk", tools=tools)


# feature: tools
@tool("get_order", "Look up an order and its total.", {"order_id": str})
async def get_order(args: dict[str, Any]) -> dict[str, Any]:
    order = find_order(args["order_id"])
    return _text(order.model_dump() if order else {"error": "No such order."})


def _text(value: object) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(value)}]}


# end feature


def _desk_tools(desk: Desk) -> list[SdkMcpTool[Any]]:
    refund_schema = {
        "type": "object",
        "properties": {
            "order_id": {"type": "string"},
            "amount_usd": {"type": "number"},
            "method": METHOD,
            "policy_id": {"type": "string"},
        },
        "required": ["order_id", "amount_usd", "method", "policy_id"],
    }

    @tool("issue_refund", "Issue a refund; a human approves it first.", refund_schema)
    async def issue_refund(args: dict[str, Any]) -> dict[str, Any]:
        proposal = RefundProposal.model_validate(args)
        return _text({"refund_id": desk.ledger.refund(proposal)})

    # feature: memory
    preference_schema = {
        "type": "object",
        "properties": {"method": METHOD},
        "required": ["method"],
    }

    @tool(
        "remember_preference",
        "Save how this customer wants refunds paid.",
        preference_schema,
    )
    async def remember_preference(args: dict[str, Any]) -> dict[str, Any]:
        desk.preference_file.parent.mkdir(parents=True, exist_ok=True)
        method = args["method"]
        desk.preference_file.write_text(json.dumps({"method": method}), "utf-8")
        return _text(f"saved {method}")

    # end feature
    return [issue_refund, remember_preference]


# feature: memory
def _known_preference(desk: Desk) -> str:
    if not desk.preference_file.exists():
        return ""
    method = json.loads(desk.preference_file.read_text("utf-8"))["method"]
    return f"\nKnown refund preference for this customer: {method}."


# end feature
