from datetime import time
from unittest.mock import Mock

import pytest

from app.graph.state import create_initial_state

from app.graph.nodes.decision_node import DecisionNode

from app.schemas.call import CallIntent
from app.schemas.details import DetailIntent
from app.schemas.decision import DecisionIntent
from app.schemas.handoff import HandoffCategory


def create_state(intent=CallIntent.CONFIRM):

    state = create_initial_state(run_id="GRAPH-TEST", visit_id=1, call_responses=["1"])

    state["customer_id"] = 1

    state["call_result"] = Mock(final_result=Mock(intent=intent, do_not_call=False))

    return state


def create_node():

    node = DecisionNode()

    node.get_booking_context = Mock(
        return_value={
            "customer_id": 1,
            "appliance": "AC",
            "problem": "Not cooling",
            "landmark": "Near C21 Mall",
            "do_not_call": False,
        }
    )

    return node


def add_details(state, intent=DetailIntent.CONTINUE, urgent=False, do_not_call=False):

    details = Mock(
        intent=intent,
        problem="AC cooling issue",
        landmark="Near Main Road",
        preferred_time=time(10, 0),
        urgent=urgent,
        urgency_reason=("Burning smell reported" if urgent else None),
    )

    state["detail_result"] = Mock(
        final_result=Mock(details=details, do_not_call=do_not_call)
    )

    return state


# ======================================
# CALLING INTENT MAPPING
# ======================================


@pytest.mark.parametrize(
    "call_intent,expected",
    [
        (CallIntent.CONFIRM, DecisionIntent.CONFIRM),
        (CallIntent.CANCEL, DecisionIntent.CANCEL),
        (CallIntent.RESCHEDULE, DecisionIntent.RESCHEDULE),
        (CallIntent.NO_ANSWER, DecisionIntent.NO_ANSWER),
        (CallIntent.OPT_OUT, DecisionIntent.OPT_OUT),
    ],
)
def test_call_intent_mapping(call_intent, expected):

    node = create_node()

    updates = node(create_state(call_intent))

    assert updates["decision_input"].intent == expected

    assert updates["completed"] is True

    assert updates["next_node"] == "end"


# ======================================
# CHANGED CUSTOMER INTENT
# ======================================


def test_changed_intent():

    node = create_node()

    state = create_state(CallIntent.CONFIRM)

    add_details(state, intent=DetailIntent.CANCEL)

    updates = node(state)

    assert updates["decision_input"].intent == DecisionIntent.CANCEL


# ======================================
# EXTRACTED DETAILS
# ======================================


def test_extracted_details():

    node = create_node()

    state = add_details(create_state())

    decision = node(state)["decision_input"]

    assert decision.problem == "AC cooling issue"

    assert decision.landmark == "Near Main Road"

    assert decision.preferred_time == time(10, 0)


# ======================================
# PRESERVE ORIGINAL RESCHEDULE INTENT
# ======================================


def test_original_reschedule_intent():

    node = create_node()

    state = create_state(CallIntent.RESCHEDULE)

    add_details(state, intent=DetailIntent.CONTINUE)

    decision = node(state)["decision_input"]

    assert decision.intent == DecisionIntent.RESCHEDULE


# ======================================
# URGENT SAFETY
# ======================================


def test_urgent_safety():

    node = create_node()

    state = add_details(create_state(), urgent=True)

    decision = node(state)["decision_input"]

    assert decision.urgent is True

    assert decision.human_handoff is True

    assert decision.intent == DecisionIntent.HUMAN_HANDOFF

    assert decision.handoff_category == HandoffCategory.URGENT_SAFETY


# ======================================
# HUMAN HANDOFF
# ======================================


def test_human_handoff():

    node = create_node()

    state = create_state()

    state["human_handoff"] = True

    state["handoff_category"] = HandoffCategory.UNKNOWN_FAQ

    state["handoff_reason"] = "Exact repair cost unavailable"

    decision = node(state)["decision_input"]

    assert decision.intent == DecisionIntent.HUMAN_HANDOFF

    assert decision.human_handoff is True

    assert decision.handoff_category == HandoffCategory.UNKNOWN_FAQ


# ======================================
# DETAIL OPT-OUT
# ======================================


def test_detail_opt_out():

    node = create_node()

    state = add_details(create_state(), intent=DetailIntent.OPT_OUT, do_not_call=True)

    decision = node(state)["decision_input"]

    assert decision.intent == DecisionIntent.OPT_OUT

    assert decision.do_not_call is True


# ======================================
# PREVIOUSLY OPTED-OUT CUSTOMER
# ======================================


def test_existing_opt_out():

    node = create_node()

    node.get_booking_context.return_value["do_not_call"] = True

    decision = node(create_state())["decision_input"]

    assert decision.intent == DecisionIntent.OPT_OUT

    assert decision.do_not_call is True


# ======================================
# UNKNOWN INTENT
# ======================================


def test_unknown_intent():

    node = create_node()

    state = create_state(CallIntent.UNKNOWN)

    decision = node(state)["decision_input"]

    assert decision.intent == DecisionIntent.HUMAN_HANDOFF

    assert decision.human_handoff is True


# ======================================
# ALTERNATIVE RESPONSES
# ======================================


def test_alternative_responses():

    node = create_node()

    state = create_state(CallIntent.RESCHEDULE)

    state["alternative_responses"] = ["The first option works for me."]

    decision = node(state)["decision_input"]

    assert decision.alternative_responses == ["The first option works for me."]


# ======================================
# CUSTOMER ID RECOVERY
# ======================================


def test_customer_id_recovery():

    node = create_node()

    state = create_state()

    state["customer_id"] = None

    updates = node(state)

    assert updates["customer_id"] == 1

    assert updates["decision_input"].customer_id == 1


# ======================================
# DATABASE FAILURE
# ======================================


def test_database_failure():

    node = create_node()

    node.get_booking_context.side_effect = RuntimeError("Database unavailable")

    updates = node(create_state())

    assert updates["decision_input"] is None

    assert updates["human_handoff"] is True

    assert updates["completed"] is True

    assert updates["next_node"] == "end"

    assert updates["handoff_category"] == HandoffCategory.SYSTEM_FAILURE


# ======================================
# NODE TRACKING
# ======================================


def test_visited_nodes():

    node = create_node()

    state = create_state()

    state["visited_nodes"] = ["calling", "detail"]

    updates = node(state)

    assert updates["visited_nodes"] == ["calling", "detail", "decision"]

    assert state["visited_nodes"] == ["calling", "detail"]


# ======================================
# URGENT SAFETY OVERRIDES OPT-OUT
# ======================================


def test_urgent_overrides_opt_out():

    node = create_node()

    state = add_details(
        create_state(), intent=DetailIntent.OPT_OUT, urgent=True, do_not_call=True
    )

    decision = node(state)["decision_input"]

    assert decision.intent == DecisionIntent.HUMAN_HANDOFF

    assert decision.urgent is True

    assert decision.do_not_call is True


# ======================================
# CALLING OPT-OUT FLAG
# ======================================


def test_calling_opt_out_flag():

    node = create_node()

    state = create_state(CallIntent.OPT_OUT)

    state["call_result"].final_result.do_not_call = True

    decision = node(state)["decision_input"]

    assert decision.do_not_call is True

    assert decision.intent == DecisionIntent.OPT_OUT
