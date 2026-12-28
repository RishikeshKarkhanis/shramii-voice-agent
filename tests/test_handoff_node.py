from unittest.mock import Mock

import pytest

from app.graph.state import create_initial_state

from app.graph.nodes.handoff_node import HandoffNode

from app.schemas.handoff import HandoffCategory


def create_state():

    return create_initial_state(run_id="GRAPH-TEST", visit_id=1, call_responses=["1"])


# ======================================
# DEFAULT HANDOFF
# ======================================


def test_default_handoff():

    node = HandoffNode()

    updates = node(create_state())

    assert updates["human_handoff"] is True

    assert updates["handoff_category"] == HandoffCategory.AMBIGUOUS_RESPONSE

    assert updates["handoff_reason"]

    assert updates["next_node"] == "decision"


# ======================================
# PRESERVE HANDOFF CATEGORY
# ======================================


@pytest.mark.parametrize(
    "category",
    [
        HandoffCategory.URGENT_SAFETY,
        HandoffCategory.UNKNOWN_FAQ,
        HandoffCategory.AMBIGUOUS_RESPONSE,
        HandoffCategory.SCHEDULING_CONFLICT,
        HandoffCategory.INVALID_RESPONSE,
        HandoffCategory.SYSTEM_FAILURE,
    ],
)
def test_preserve_category(category):

    node = HandoffNode()

    state = create_state()

    state["handoff_category"] = category

    state["handoff_reason"] = "Test escalation"

    updates = node(state)

    assert updates["handoff_category"] == category

    assert updates["handoff_reason"] == "Test escalation"


# ======================================
# URGENT SAFETY OVERRIDE
# ======================================


def test_urgent_override():

    node = HandoffNode()

    state = create_state()

    state["handoff_category"] = HandoffCategory.AMBIGUOUS_RESPONSE

    state["detail_result"] = Mock(
        final_result=Mock(
            details=Mock(urgent=True, urgency_reason="Burning smell reported")
        )
    )

    updates = node(state)

    assert updates["handoff_category"] == HandoffCategory.URGENT_SAFETY

    assert updates["handoff_reason"] == "Burning smell reported"


# ======================================
# VISITED NODE TRACKING
# ======================================


def test_visited_nodes():

    node = HandoffNode()

    state = create_state()

    state["visited_nodes"] = ["calling", "detail", "rag"]

    updates = node(state)

    assert updates["visited_nodes"] == ["calling", "detail", "rag", "handoff"]

    assert state["visited_nodes"] == ["calling", "detail", "rag"]
