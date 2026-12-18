from collections.abc import Mapping

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph

from mini_harness.agent.steps import Model
from mini_harness.router.choose import Choice, Exchange, Mode, choose_mode

THREAD_ID = "chat"
NO_REPLY = "(no reply)"
STOPPED = "(stopped at the step limit, no answer)"
# Added to both loops' prompts, as a loop sees only the answers of the other.
OTHER_MODE_NOTE = (
    "Some earlier questions in this conversation were answered in another mode, "
    "where the work was really done with code or tools that you cannot see here. "
    "Rely on those answers: do not redo, doubt or apologise for them, unless the "
    "user asks you to check."
)


class Conversation:
    """The loops one chat is held in, and what has been said so far.

    Each loop keeps its own history. After a turn, the question and the answer
    are copied into the other loops, but not the tool calls, code or results.
    Both loops must name their model node "model".
    """

    def __init__(
        self, agents: Mapping[Mode, CompiledStateGraph], router: Model | None = None
    ) -> None:
        self.agents = agents
        self.config: RunnableConfig = {"configurable": {"thread_id": THREAD_ID}}
        self._router = router
        self._last: Exchange | None = None

    @property
    def routes(self) -> bool:
        """Whether a model chooses the loop. Without a router, there is one loop."""
        return self._router is not None

    def pick(self, question: str) -> Choice:
        """The loop for this question. Only with a router is a model asked."""
        if self._router is None:
            [mode] = self.agents
            return Choice(mode)
        return choose_mode(self._router, question, self._last)

    @property
    def last(self) -> Exchange | None:
        """The question and answer of the last finished turn, if there was one."""
        return self._last

    def answer(self, mode: Mode) -> str | None:
        """What the loop `mode` last replied, or None if the turn did not end on a
        reply because it was stopped at the step limit."""
        last = self.agents[mode].get_state(self.config).values["messages"][-1]
        return last.text.strip() if isinstance(last, AIMessage) else None

    def finish(self, mode: Mode, question: str) -> None:
        """Tell the other loops what the loop `mode` was asked and answered."""
        answer = self.answer(mode)
        exchange = Exchange(question, STOPPED if answer is None else answer or NO_REPLY)
        for other, agent in self.agents.items():
            if other != mode:
                agent.update_state(
                    self.config,
                    {"messages": [HumanMessage(question), AIMessage(exchange.answer)]},
                    as_node="model",
                )
        self._last = exchange
