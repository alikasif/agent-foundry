"""Every tool the agent gets. A new tool is a folder here and one entry below."""

from collections.abc import Callable, Coroutine
from typing import Any

from google.adk.tools.base_tool import BaseTool

from harness.sandbox.container import Container
from harness.sandbox.interpreter import Interpreter
from harness.tools.bash.tool import make_bash
from harness.tools.described import DescribedTool
from harness.tools.plan.tool import PlanState, make_plan
from harness.tools.python.tool import make_python


def build_tools(
    container: Container,
    interpreter: Interpreter,
    plan_state: PlanState,
    descriptions: dict[str, str],
    web_search: Callable[..., Coroutine[Any, Any, dict]] | None = None,
    memory: dict[str, Callable[..., Coroutine[Any, Any, dict]]] | None = None,
    extra: dict[str, Callable[..., Coroutine[Any, Any, dict]]] | None = None,
) -> list[BaseTool]:
    """The tools of one chat.

    ``web_search`` is left out unless one is given, and so are the memory tools
    (``remember``, ``recall``, ``update``, ``forget``): all four or none.
    ``extra`` tools come last.
    """
    functions: dict[str, Callable[..., Coroutine[Any, Any, dict]]] = {
        "plan": make_plan(plan_state),
        "bash": make_bash(container),
        "python": make_python(interpreter),
    }
    if web_search is not None:
        functions["web_search"] = web_search
    functions.update(memory or {})
    functions.update(extra or {})
    return [
        DescribedTool(function, descriptions[name])
        for name, function in functions.items()
    ]


def build_look_tools(
    container: Container,
    interpreter: Interpreter,
    descriptions: dict[str, str],
    extra: dict[str, Callable[..., Coroutine[Any, Any, dict]]],
) -> list[BaseTool]:
    """The tools of a planner: it only looks, so it needs no ``plan``."""
    return [
        DescribedTool(make_bash(container), descriptions["look_bash"]),
        DescribedTool(make_python(interpreter), descriptions["look_python"]),
        *(
            DescribedTool(function, descriptions[name])
            for name, function in extra.items()
        ),
    ]
