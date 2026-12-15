"""The agent graph (SRS SIR-2): understand -> one workflow -> compose.

The structure is declared once (nodes, the router, the edges). `build_graph` turns it into a LangGraph
`StateGraph` when langgraph is installed; `SimpleGraph` runs the same declaration without it, which is
what the offline unit tests use. Both expose `await graph.ainvoke(state) -> final state`.
"""
import logging
from typing import Any, Callable, Dict, Optional, Tuple, TypedDict

from .workflows import ROUTES, Node, route

log = logging.getLogger("askhr.agent")

ENTRY = "understand"
FINAL = "compose"


class AgentState(TypedDict, total=False):
    """Every key a node may return must be declared here (LangGraph rejects unknown keys)."""
    message: str
    ctx: Any
    intent: str
    slots: dict
    status: str
    answer: str
    citations: list
    pending: Optional[dict]
    draft_email: Optional[dict]
    facts: dict
    available: set
    excerpts: list
    template: str
    use_llm: bool
    must_state: list
    must_mention: list
    verified_employee_id: str
    policy_note: Optional[str]
    error_category: str
    answer_source: str
    warnings: list


class SimpleGraph:
    def __init__(self, nodes: Dict[str, Node], router: Callable[[dict], str]):
        self._nodes, self._route = nodes, router

    async def ainvoke(self, state: dict) -> dict:
        state = dict(state)
        state.update(await self._nodes[ENTRY](state))
        state.update(await self._nodes[self._route(state)](state))
        state.update(await self._nodes[FINAL](state))
        return state


def _langgraph(nodes: Dict[str, Node], router: Callable[[dict], str]):
    from langgraph.graph import END, StateGraph  # raises ImportError when not installed

    graph = StateGraph(AgentState)
    for name, fn in nodes.items():
        graph.add_node(name, fn)
    graph.set_entry_point(ENTRY)
    graph.add_conditional_edges(ENTRY, router, {r: r for r in ROUTES})
    for r in ROUTES:
        graph.add_edge(r, FINAL)
    graph.add_edge(FINAL, END)
    return graph.compile()


def build_graph(nodes: Dict[str, Node], engine: str = "auto") -> Tuple[Any, str]:
    """engine: 'auto' (LangGraph if installed), 'langgraph' (required) or 'simple'."""
    if engine not in ("auto", "langgraph", "simple"):
        raise ValueError("engine must be auto, langgraph or simple")
    if engine != "simple":
        try:
            return _langgraph(nodes, route), "langgraph"
        except Exception as exc:  # noqa: BLE001 - ImportError, or an incompatible langgraph/Python combination
            if engine == "langgraph":
                raise
            log.warning("LangGraph unavailable (%s: %s); using the built-in graph runner", type(exc).__name__, exc)
    return SimpleGraph(nodes, route), "simple"
