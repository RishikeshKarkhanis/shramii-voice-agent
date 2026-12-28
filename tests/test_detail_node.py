from datetime import time
from unittest.mock import Mock

from app.graph.state import create_initial_state

from app.graph.nodes.detail_node import DetailNode

from app.schemas.call import CallIntent

from app.schemas.details import (
    DetailIntent,
    DetailAction
)

from app.schemas.handoff import HandoffCategory


def create_state(responses=None):

    state = create_initial_state(
        run_id="GRAPH-TEST",
        visit_id=1,
        call_responses=["1"],
        detail_responses=responses or [
            "My AC is not cooling."
        ]
    )

    state["customer_id"] = 1

    state["call_result"] = Mock(
        final_result=Mock(
            intent=CallIntent.CONFIRM
        )
    )

    return state


def create_node():

    conversation_service = Mock()
    detail_service = Mock()

    conversation = Mock(
        customer_id=1,
        completed=False,
        paused_for_rag=False
    )

    conversation_service.start.return_value = (
        conversation
    )

    detail_service.get_booking_context.return_value = {
        "customer_id": 1,
        "appliance": "AC",
        "original_time": time(9, 0)
    }

    final_result = Mock(
        human_handoff=False,
        next_action=DetailAction.DECISION_AGENT,
        reason="Required details collected",
        handoff_reason=None,
        details=Mock(urgent=False)
    )

    detail_service.persist_result.return_value = Mock(
        final_result=final_result,
        logging_error=None
    )

    node = DetailNode(
        conversation_service=conversation_service,
        detail_service=detail_service
    )

    return (
        node,
        conversation_service,
        detail_service,
        conversation
    )


# ======================================
# TEST 1: INITIALIZE CONVERSATION
# ======================================

def test_initialize_conversation():

    node, cs, ds, conversation = create_node()

    updates = node(create_state())

    cs.start.assert_called_once()

    ds.get_booking_context.assert_called_once_with(1)

    assert updates["customer_id"] == 1

    assert updates["detail_state"] is conversation


# ======================================
# TEST 2: CONFIRMATION INTENT
# ======================================

def test_confirmation_intent():

    node, cs, ds, conversation = create_node()

    node(create_state())

    kwargs = cs.start.call_args.kwargs

    assert kwargs["initial_intent"] == DetailIntent.CONFIRM


# ======================================
# TEST 3: RESCHEDULE INTENT
# ======================================

def test_reschedule_intent():

    node, cs, ds, conversation = create_node()

    state = create_state()

    state["call_result"].final_result.intent = (
        CallIntent.RESCHEDULE
    )

    node(state)

    kwargs = cs.start.call_args.kwargs

    assert (
        kwargs["initial_intent"]
        == DetailIntent.RESCHEDULE
    )


# ======================================
# TEST 4: CONSUME ONE RESPONSE
# ======================================

def test_consume_one_response():

    node, cs, ds, conversation = create_node()

    state = create_state([
        "My AC is not cooling.",
        "Near C21 Mall.",
        "9 AM works."
    ])

    updates = node(state)

    cs.process_turn.assert_called_once_with(
        conversation,
        "My AC is not cooling."
    )

    assert updates["detail_response_index"] == 1

    assert updates["next_node"] == "detail"

    ds.persist_result.assert_not_called()


# ======================================
# TEST 5: CONTINUE EXISTING CONVERSATION
# ======================================

def test_continue_existing_conversation():

    node, cs, ds, conversation = create_node()

    state = create_state([
        "My AC is not cooling.",
        "Near C21 Mall."
    ])

    state["detail_state"] = conversation

    conversation.model_copy.return_value = conversation

    state["detail_response_index"] = 1

    updates = node(state)

    cs.start.assert_not_called()

    cs.process_turn.assert_called_once_with(
        conversation,
        "Near C21 Mall."
    )

    assert updates["detail_response_index"] == 2


# ======================================
# TEST 6: ROUTE TO RAG
# ======================================

def test_rag_route():

    node, cs, ds, conversation = create_node()

    def process_turn(current, response):
        current.paused_for_rag = True

    cs.process_turn.side_effect = process_turn

    updates = node(
        create_state(["What is the AC service cost?"])
    )

    assert updates["next_node"] == "rag"

    ds.persist_result.assert_not_called()


# ======================================
# TEST 7: COMPLETED CONVERSATION
# ======================================

def test_completed_conversation():

    node, cs, ds, conversation = create_node()

    def process_turn(current, response):
        current.completed = True

    cs.process_turn.side_effect = process_turn

    updates = node(create_state())

    assert updates["next_node"] == "decision"

    assert updates["detail_result"] is not None

    ds.persist_result.assert_called_once()


# ======================================
# TEST 8: URGENT SAFETY HANDOFF
# ======================================

def test_urgent_handoff():

    node, cs, ds, conversation = create_node()

    def process_turn(current, response):
        current.completed = True

    cs.process_turn.side_effect = process_turn

    result = ds.persist_result.return_value.final_result

    result.human_handoff = True

    result.next_action = DetailAction.HUMAN_HANDOFF

    result.details.urgent = True

    result.handoff_reason = "Burning smell reported"

    updates = node(
        create_state(["AC se jalne ki smell aa rahi hai."])
    )

    assert updates["next_node"] == "handoff"

    assert updates["human_handoff"] is True

    assert (
        updates["handoff_category"]
        == HandoffCategory.URGENT_SAFETY
    )


# ======================================
# TEST 9: RESPONSES EXHAUSTED
# ======================================

def test_responses_exhausted():

    node, cs, ds, conversation = create_node()

    state = create_state()

    state["detail_responses"] = []

    def escalate(current, reason):
        current.completed = True

    cs.escalate.side_effect = escalate

    result = ds.persist_result.return_value.final_result

    result.human_handoff = True

    result.next_action = DetailAction.HUMAN_HANDOFF

    result.reason = "Customer responses exhausted"

    updates = node(state)

    cs.escalate.assert_called_once()

    cs.process_turn.assert_not_called()

    assert updates["next_node"] == "handoff"

    assert (
        updates["handoff_category"]
        == HandoffCategory.AMBIGUOUS_RESPONSE
    )


# ======================================
# TEST 10: SERVICE FAILURE
# ======================================

def test_service_failure():

    node, cs, ds, conversation = create_node()

    ds.get_booking_context.side_effect = RuntimeError(
        "Database unavailable"
    )

    updates = node(create_state())

    assert updates["next_node"] == "handoff"

    assert updates["human_handoff"] is True

    assert (
        updates["handoff_category"]
        == HandoffCategory.SYSTEM_FAILURE
    )

    assert len(updates["errors"]) == 1


# ======================================
# TEST 11: LOGGING FAILURE
# ======================================

def test_logging_failure():

    node, cs, ds, conversation = create_node()

    def process_turn(current, response):
        current.completed = True

    cs.process_turn.side_effect = process_turn

    ds.persist_result.return_value.logging_error = (
        "MongoDB unavailable"
    )

    updates = node(create_state())

    assert updates["next_node"] == "decision"

    assert "MongoDB unavailable" in updates["errors"]


# ======================================
# TEST 12: VISITED NODE TRACKING
# ======================================

def test_visited_nodes():

    node, cs, ds, conversation = create_node()

    state = create_state()

    state["visited_nodes"] = ["calling"]

    updates = node(state)

    assert updates["visited_nodes"] == [
        "calling",
        "detail"
    ]

    assert state["visited_nodes"] == ["calling"]