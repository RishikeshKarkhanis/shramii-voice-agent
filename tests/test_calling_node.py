from unittest.mock import Mock

import pytest

from app.graph.state import create_initial_state

from app.graph.nodes.calling_node import CallingNode

from app.schemas.call import CallIntent, CallAction

from app.schemas.handoff import HandoffCategory


def create_state(responses=None):

    return create_initial_state(
        run_id="GRAPH-TEST",
        visit_id=1,
        call_responses=(responses if responses is not None else ["1"]),
    )


def create_node(
    intent=CallIntent.CONFIRM,
    action=CallAction.DETAIL_AGENT,
    human_handoff=False,
    do_not_call=False,
    logging_error=None,
):

    service = Mock()

    final_result = Mock(
        intent=intent,
        next_action=action,
        human_handoff=human_handoff,
        do_not_call=do_not_call,
        reason="Test calling result",
    )

    service.execute.return_value = Mock(
        customer_id=1, final_result=final_result, logging_error=logging_error
    )

    return CallingNode(service), service


# ======================================
# TEST CONDITIONAL ROUTING
# ======================================


@pytest.mark.parametrize(
    "intent,action,expected_node",
    [
        (CallIntent.CONFIRM, CallAction.DETAIL_AGENT, "detail"),
        (CallIntent.RESCHEDULE, CallAction.DETAIL_AGENT, "detail"),
        (CallIntent.CANCEL, CallAction.DECISION_AGENT, "decision"),
        (CallIntent.NO_ANSWER, CallAction.DECISION_AGENT, "decision"),
        (CallIntent.OPT_OUT, CallAction.DECISION_AGENT, "decision"),
    ],
)
def test_calling_routes(intent, action, expected_node):

    node, service = create_node(intent=intent, action=action)

    updates = node(create_state())

    assert updates["next_node"] == expected_node

    assert updates["customer_id"] == 1

    assert updates["visited_nodes"] == ["calling"]

    service.execute.assert_called_once()


# ======================================
# TEST INVALID RESPONSE HANDOFF
# ======================================


def test_invalid_response_handoff():

    node, service = create_node(
        intent=CallIntent.INVALID, action=CallAction.HUMAN_HANDOFF, human_handoff=True
    )

    updates = node(create_state(["7", "8", "9"]))

    assert updates["next_node"] == "handoff"

    assert updates["human_handoff"] is True

    assert updates["handoff_category"] == HandoffCategory.INVALID_RESPONSE


# ======================================
# TEST PREVIOUSLY OPTED-OUT CUSTOMER
# ======================================


def test_previously_opted_out():

    node, service = create_node(
        intent=CallIntent.OPT_OUT, action=CallAction.END, do_not_call=True
    )

    updates = node(create_state())

    assert updates["next_node"] == "decision"


# ======================================
# TEST SERVICE EXCEPTION
# ======================================


def test_calling_service_failure():

    service = Mock()

    service.execute.side_effect = RuntimeError("Database unavailable")

    node = CallingNode(service)

    updates = node(create_state())

    assert updates["next_node"] == "handoff"

    assert updates["human_handoff"] is True

    assert updates["handoff_category"] == HandoffCategory.SYSTEM_FAILURE

    assert len(updates["errors"]) == 1


# ======================================
# TEST MONGODB LOGGING FAILURE
# ======================================


def test_logging_failure_does_not_stop_workflow():

    node, service = create_node(logging_error="MongoDB transcript write failed")

    updates = node(create_state())

    assert updates["next_node"] == "detail"

    assert len(updates["errors"]) == 1


# ======================================
# TEST REQUEST CONSTRUCTION
# ======================================


def test_calling_request():

    node, service = create_node()

    node(create_state(["7", "1"]))

    request = service.execute.call_args.args[0]

    assert request.run_id == "GRAPH-TEST"

    assert request.visit_id == 1

    assert request.responses == ["7", "1"]


# ======================================
# TEST STATE IS NOT MUTATED
# ======================================


def test_state_not_mutated():

    node, service = create_node()

    state = create_state()

    updates = node(state)

    assert state["visited_nodes"] == []

    assert state["call_result"] is None

    assert updates["visited_nodes"] == ["calling"]


# ======================================
# TEST NORMAL END ROUTE
# ======================================


def test_end_route():

    node, service = create_node(intent=CallIntent.UNKNOWN, action=CallAction.END)

    updates = node(create_state())

    assert updates["next_node"] == "end"

    assert updates["completed"] is True


# ======================================
# TEST UNEXPECTED ROUTE
# ======================================


def test_unexpected_route():

    node, service = create_node(intent=CallIntent.INVALID, action=CallAction.RETRY)

    updates = node(create_state())

    assert updates["next_node"] == "handoff"

    assert updates["handoff_category"] == HandoffCategory.SYSTEM_FAILURE
