from collections.abc import Mapping

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph

from mini_harness.agent.steps import Model
from mini_harness.router.choose import Choice, Exchange, Mode, choose_mode

THREAD_ID = "chat"
NO_REPLY = "(no reply)"
STOPPED = "(stopped at the step limit, no answer)"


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
        """Whether a model chooses the loop. With one loop there is no choice."""
        return len(self.agents) > 1

    def pick(self, question: str) -> Choice:
        """The loop for this question. Only with several loops is a model asked."""
        if not self.routes:
            [mode] = self.agents
            return Choice(mode)
        assert self._router is not None  # several loops are given a router
        return choose_mode(self._router, question, self._last)

    def finish(self, mode: Mode, question: str) -> None:
        """Tell the other loops what the loop `mode` was asked and answered."""
        history = self.agents[mode].get_state(self.config).values["messages"]
        last = history[-1]
        # A loop that was stopped at the step limit does not end on a reply.
        answer = last.text.strip() if isinstance(last, AIMessage) else STOPPED
        exchange = Exchange(question, answer or NO_REPLY)
        for other, agent in self.agents.items():
            if other != mode:
                agent.update_state(
                    self.config,
                    {"messages": [HumanMessage(question), AIMessage(exchange.answer)]},
                    as_node="model",
                )
        self._last = exchange
