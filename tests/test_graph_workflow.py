import pytest

from app.graph.state import create_initial_state

from app.graph.workflow import build_customer_graph, execute_customer_graph

from app.graph.edges import route_after_calling, route_after_detail, route_after_rag

# ======================================
# TEST STATE FACTORY
# ======================================


def create_state():

    return create_initial_state(run_id="GRAPH-TEST", visit_id=1, call_responses=["1"])


# ======================================
# SIMULATED NODE FACTORY
# ======================================


def create_mock_node(name, next_node, extra_updates=None):

    def node(state):

        updates = {
            "visited_nodes": [*state["visited_nodes"], name],
            "next_node": next_node,
        }

        updates.update(extra_updates or {})

        return updates

    return node


# ======================================
# GRAPH FACTORY
# ======================================


def create_graph(
    calling_route="detail",
    detail_route="decision",
    rag_route="detail",
    detail_node=None,
    rag_node=None,
):

    return build_customer_graph(
        calling_node=create_mock_node("calling", calling_route),
        detail_node=(detail_node or create_mock_node("detail", detail_route)),
        rag_node=(rag_node or create_mock_node("rag", rag_route)),
        handoff_node=create_mock_node("handoff", "decision", {"human_handoff": True}),
        decision_node=create_mock_node("decision", "end", {"completed": True}),
    )


# ======================================
# TEST 1: GRAPH COMPILATION
# ======================================


def test_graph_compilation():

    graph = create_graph()

    assert graph is not None

    assert callable(graph.invoke)


# ======================================
# TEST 2: NORMAL CONFIRMATION
# ======================================


def test_confirmation_workflow():

    graph = create_graph()

    result = execute_customer_graph(create_state(), graph=graph)

    assert result["visited_nodes"] == ["calling", "detail", "decision"]

    assert result["completed"] is True


# ======================================
# TEST 3: DIRECT DECISION
# ======================================


def test_direct_decision_workflow():

    graph = create_graph(calling_route="decision")

    result = execute_customer_graph(create_state(), graph=graph)

    assert result["visited_nodes"] == ["calling", "decision"]


# ======================================
# TEST 4: CALLING HANDOFF
# ======================================


def test_calling_handoff_workflow():

    graph = create_graph(calling_route="handoff")

    result = execute_customer_graph(create_state(), graph=graph)

    assert result["visited_nodes"] == ["calling", "handoff", "decision"]

    assert result["human_handoff"] is True


# ======================================
# TEST 5: DETAIL HANDOFF
# ======================================


def test_detail_handoff_workflow():

    graph = create_graph(detail_route="handoff")

    result = execute_customer_graph(create_state(), graph=graph)

    assert result["visited_nodes"] == ["calling", "detail", "handoff", "decision"]


# ======================================
# TEST 6: MULTI-TURN DETAIL LOOP
# ======================================


def test_detail_conversation_loop():

    def detail_node(state):

        index = state["detail_response_index"] + 1

        next_node = "decision" if index >= 3 else "detail"

        return {
            "detail_response_index": index,
            "visited_nodes": [*state["visited_nodes"], "detail"],
            "next_node": next_node,
        }

    graph = create_graph(detail_node=detail_node)

    result = execute_customer_graph(create_state(), graph=graph)

    assert result["visited_nodes"] == [
        "calling",
        "detail",
        "detail",
        "detail",
        "decision",
    ]

    assert result["detail_response_index"] == 3


# ======================================
# TEST 7: RAG CONVERSATION LOOP
# ======================================


def test_rag_workflow():

    def detail_node(state):

        next_node = "rag" if state["faq_requests"] == 0 else "decision"

        return {
            "visited_nodes": [*state["visited_nodes"], "detail"],
            "next_node": next_node,
        }

    def rag_node(state):

        return {
            "faq_requests": (state["faq_requests"] + 1),
            "visited_nodes": [*state["visited_nodes"], "rag"],
            "next_node": "detail",
        }

    graph = create_graph(detail_node=detail_node, rag_node=rag_node)

    result = execute_customer_graph(create_state(), graph=graph)

    assert result["visited_nodes"] == ["calling", "detail", "rag", "detail", "decision"]

    assert result["faq_requests"] == 1


# ======================================
# TEST 8: UNKNOWN FAQ HANDOFF
# ======================================


def test_unknown_faq_workflow():

    def detail_node(state):

        next_node = "rag" if state["faq_requests"] == 0 else "handoff"

        return {
            "visited_nodes": [*state["visited_nodes"], "detail"],
            "next_node": next_node,
        }

    def rag_node(state):

        return {
            "faq_requests": 1,
            "human_handoff": True,
            "visited_nodes": [*state["visited_nodes"], "rag"],
            "next_node": "detail",
        }

    graph = create_graph(detail_node=detail_node, rag_node=rag_node)

    result = execute_customer_graph(create_state(), graph=graph)

    assert result["visited_nodes"] == [
        "calling",
        "detail",
        "rag",
        "detail",
        "handoff",
        "decision",
    ]

    assert result["human_handoff"] is True


# ======================================
# TEST 9: RAG CRITICAL FAILURE
# ======================================


def test_rag_failure_workflow():

    graph = create_graph(detail_route="rag", rag_route="handoff")

    result = execute_customer_graph(create_state(), graph=graph)

    assert result["visited_nodes"] == [
        "calling",
        "detail",
        "rag",
        "handoff",
        "decision",
    ]


# ======================================
# TEST 10: DIRECT TERMINATION
# ======================================


def test_direct_end():

    graph = create_graph(calling_route="end")

    result = execute_customer_graph(create_state(), graph=graph)

    assert result["visited_nodes"] == ["calling"]

    assert result["next_node"] == "end"


# ======================================
# TEST 11-13: INVALID ROUTES
# ======================================


@pytest.mark.parametrize(
    "router", [route_after_calling, route_after_detail, route_after_rag]
)
def test_invalid_route(router):

    state = create_state()

    state["next_node"] = "invalid_node"

    with pytest.raises(ValueError, match="Invalid"):

        router(state)


# ======================================
# TEST 14: GRAPH STATE ISOLATION
# ======================================


def test_graph_state_isolation():

    graph = create_graph()

    first = create_state()

    second = create_state()

    first_result = execute_customer_graph(first, graph=graph)

    second_result = execute_customer_graph(second, graph=graph)

    assert first_result["visited_nodes"] == ["calling", "detail", "decision"]

    assert second_result["visited_nodes"] == ["calling", "detail", "decision"]

    assert first["visited_nodes"] == []

    assert second["visited_nodes"] == []
