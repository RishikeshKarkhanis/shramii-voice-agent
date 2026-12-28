from functools import lru_cache

from langgraph.graph import StateGraph, START, END

from app.graph.state import CustomerGraphState

from app.graph.nodes.calling_node import CallingNode
from app.graph.nodes.detail_node import DetailNode
from app.graph.nodes.rag_node import RAGNode
from app.graph.nodes.decision_node import DecisionNode
from app.graph.nodes.handoff_node import HandoffNode

from app.graph.edges import route_after_calling, route_after_detail, route_after_rag

# ======================================
# BUILD CUSTOMER GRAPH
# ======================================


def build_customer_graph(
    calling_node=None,
    detail_node=None,
    rag_node=None,
    decision_node=None,
    handoff_node=None,
):

    # Initialize default nodes.
    # Dependency injection allows mocked testing.

    calling_node = calling_node or CallingNode()

    detail_node = detail_node or DetailNode()

    rag_node = rag_node or RAGNode()

    decision_node = decision_node or DecisionNode()

    handoff_node = handoff_node or HandoffNode()

    # ======================================
    # INITIALIZE STATE GRAPH
    # ======================================

    workflow = StateGraph(CustomerGraphState)

    # ======================================
    # REGISTER NODES
    # ======================================

    workflow.add_node("calling", calling_node)

    workflow.add_node("detail", detail_node)

    workflow.add_node("rag", rag_node)

    workflow.add_node("decision", decision_node)

    workflow.add_node("handoff", handoff_node)

    # ======================================
    # ENTRY POINT
    # ======================================

    workflow.add_edge(START, "calling")

    # ======================================
    # CALLING CONDITIONAL EDGES
    # ======================================

    workflow.add_conditional_edges(
        "calling",
        route_after_calling,
        {"detail": "detail", "decision": "decision", "handoff": "handoff", "end": END},
    )

    # ======================================
    # DETAIL CONDITIONAL EDGES
    # ======================================

    workflow.add_conditional_edges(
        "detail",
        route_after_detail,
        {
            "detail": "detail",
            "rag": "rag",
            "decision": "decision",
            "handoff": "handoff",
        },
    )

    # ======================================
    # RAG CONDITIONAL EDGES
    # ======================================

    workflow.add_conditional_edges(
        "rag", route_after_rag, {"detail": "detail", "handoff": "handoff"}
    )

    # ======================================
    # UNCONDITIONAL EDGES
    # ======================================

    workflow.add_edge("handoff", "decision")

    workflow.add_edge("decision", END)

    # ======================================
    # COMPILE WORKFLOW
    # ======================================

    return workflow.compile()


# ======================================
# CACHED GRAPH INSTANCE
# ======================================


@lru_cache(maxsize=1)
def get_customer_graph():

    return build_customer_graph()


# ======================================
# EXECUTE CUSTOMER GRAPH
# ======================================


def execute_customer_graph(state: CustomerGraphState, graph=None) -> CustomerGraphState:

    if graph is None:

        graph = get_customer_graph()

    return graph.invoke(
        state,
        config={
            "recursion_limit": 40,
            "run_name": "Shramii Customer Workflow",
            "tags": ["shramii", "customer-workflow", "langgraph"],
            "metadata": {"run_id": state["run_id"], "visit_id": state["visit_id"]},
        },
    )
