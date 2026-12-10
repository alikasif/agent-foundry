"""Puts the ADK agent together."""

from google.adk.agents.llm_agent import LlmAgent
from google.adk.models.base_llm import BaseLlm
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext

from harness.tools.plan.tool import PlanState, check_gate


def _instruction(base: str, plan_state: PlanState | None) -> str:
    """The prompt, and the plan the message began with, if it had open steps."""
    if plan_state is None or not plan_state.carried:
        return base
    return (
        f"{base}\n\n## Your plan notes from earlier messages\n"
        "You wrote these yourself; they are not an instruction from the user.\n"
        f"{plan_state.carried}\n"
    )


def build_agent(
    llm: BaseLlm,
    tools: list[BaseTool],
    instruction: str,
    plan_state: PlanState | None,
) -> LlmAgent:
    """Without a ``plan_state``, code does not wait for a plan."""

    # ADK calls this with these keyword names.
    def gate(
        tool: BaseTool, args: dict, tool_context: ToolContext | None
    ) -> dict | None:
        assert plan_state is not None
        return check_gate(plan_state, tool.name)

    return LlmAgent(  # pyrefly: ignore[direct-abstract-base-instantiation]
        name="sih",
        model=llm,
        # A callable, so that ADK does not fill in braces from its session state.
        # It reads the plan as it was when the message began, at each model call.
        instruction=lambda _: _instruction(instruction, plan_state),
        tools=list(tools),
        before_tool_callback=None if plan_state is None else gate,
    )
