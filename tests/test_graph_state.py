from app.graph.state import create_initial_state


def test_initial_state():

    state = create_initial_state(run_id="GRAPH-TEST", visit_id=1, call_responses=["1"])

    assert state["run_id"] == "GRAPH-TEST"
    assert state["visit_id"] == 1
    assert state["customer_id"] is None

    assert state["next_node"] == "calling"
    assert state["completed"] is False

    assert state["call_result"] is None
    assert state["decision_input"] is None


def test_default_responses():

    state = create_initial_state(run_id="GRAPH-TEST", visit_id=1, call_responses=["1"])

    assert state["detail_responses"] == []
    assert state["alternative_responses"] == []


def test_customer_responses():

    state = create_initial_state(
        run_id="GRAPH-TEST",
        visit_id=5,
        call_responses=["3"],
        detail_responses=[
            "My washing machine is leaking.",
            "Near Annapurna Temple.",
            "I want the 2 PM slot.",
        ],
        alternative_responses=["The first option works for me."],
    )

    assert state["call_responses"] == ["3"]
    assert len(state["detail_responses"]) == 3
    assert len(state["alternative_responses"]) == 1


def test_no_answer_response():

    state = create_initial_state(run_id="GRAPH-TEST", visit_id=2, call_responses=[None])

    assert state["call_responses"] == [None]


def test_initial_handoff_state():

    state = create_initial_state(run_id="GRAPH-TEST", visit_id=6, call_responses=["1"])

    assert state["human_handoff"] is False
    assert state["handoff_category"] is None
    assert state["handoff_reason"] is None


def test_state_isolation():

    first = create_initial_state(run_id="GRAPH-TEST", visit_id=1, call_responses=["1"])

    second = create_initial_state(run_id="GRAPH-TEST", visit_id=2, call_responses=["2"])

    first["visited_nodes"].append("calling")
    first["errors"].append("Example error")

    assert second["visited_nodes"] == []
    assert second["errors"] == []


def test_input_list_isolation():

    responses = ["7", "1"]

    state = create_initial_state(
        run_id="GRAPH-TEST", visit_id=1, call_responses=responses
    )

    state["call_responses"].append("2")

    assert responses == ["7", "1"]


def test_conversation_counters():

    state = create_initial_state(run_id="GRAPH-TEST", visit_id=1, call_responses=["1"])

    assert state["detail_response_index"] == 0
    assert state["faq_requests"] == 0
    assert state["rag_results"] == []
