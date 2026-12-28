from datetime import time
from unittest.mock import Mock

import pytest

from app.agents.detail_agent import DetailAgent

from app.services.conversation_service import ConversationService

from app.schemas.details import DetailIntent, DetailAction, ExtractedRepairDetails


@pytest.fixture
def service():

    agent = DetailAgent(llm=Mock())

    return ConversationService(agent=agent)


@pytest.fixture
def state(service):

    return service.start(
        run_id="CONVERSATION-TEST",
        visit_id=1,
        customer_id=1,
        appliance="AC",
        original_time=time(9, 0),
        initial_intent=DetailIntent.CONFIRM,
    )


# ======================================
# INITIALIZATION
# ======================================


def test_initial_state(state):

    assert state.turn_count == 0

    assert state.completed is False

    assert state.paused_for_rag is False

    assert len(state.conversation) == 1

    assert state.conversation[0].role == "agent"

    assert state.details.appliance == "AC"


# ======================================
# MULTI-TURN CONVERSATION
# ======================================


def test_multi_turn_conversation(service, state, monkeypatch):

    outputs = [
        ExtractedRepairDetails(appliance="AC", problem="Not cooling"),
        ExtractedRepairDetails(
            appliance="AC", problem="Not cooling", landmark="Near C21 Mall"
        ),
        ExtractedRepairDetails(
            appliance="AC",
            problem="Not cooling",
            landmark="Near C21 Mall",
            preferred_time=time(15, 0),
        ),
    ]

    extractor = Mock(side_effect=outputs)

    monkeypatch.setattr(service.agent, "extract", extractor)

    state = service.run(
        state,
        ["Mera AC cooling nahi kar raha hai.", "C21 Mall ke paas.", "Dopahar 3 baje."],
    )

    assert state.completed is True

    assert state.turn_count == 3

    assert state.details.problem == "Not cooling"

    assert state.details.landmark == "Near C21 Mall"

    assert state.details.preferred_time == time(15, 0)

    assert state.final_result.next_action == (DetailAction.DECISION_AGENT)

    # Verify previous information was passed to the LLM.
    second_request = extractor.call_args_list[1].args[0]

    assert second_request.previous_details.problem == ("Not cooling")


# ======================================
# CHANGED CUSTOMER INTENT
# ======================================


def test_changed_intent(service, state, monkeypatch):

    monkeypatch.setattr(
        service.agent,
        "extract",
        Mock(
            side_effect=[
                ExtractedRepairDetails(intent=DetailIntent.UNAVAILABLE),
                ExtractedRepairDetails(intent=DetailIntent.CANCEL),
            ]
        ),
    )

    state = service.run(
        state, ["Actually, I will not be home.", "Please cancel my appointment."]
    )

    assert state.completed is True

    assert state.details.intent == DetailIntent.CANCEL

    assert state.turn_count == 2


# ======================================
# RESPONSES EXHAUSTED
# ======================================


def test_incomplete_conversation(service, state, monkeypatch):

    monkeypatch.setattr(
        service.agent,
        "extract",
        Mock(return_value=ExtractedRepairDetails(problem="Not cooling")),
    )

    state = service.run(state, ["My AC is not cooling."])

    assert state.completed is True

    assert state.final_result.human_handoff is True


# ======================================
# MAXIMUM TURN LIMIT
# ======================================


def test_maximum_turn_limit(service, state):

    state.turn_count = service.MAX_TURNS

    state = service.process_turn(state, "Another response")

    assert state.final_result.next_action == (DetailAction.HUMAN_HANDOFF)


# ======================================
# RAG PAUSE
# ======================================


def test_pause_for_rag(service, state, monkeypatch):

    monkeypatch.setattr(
        service.agent,
        "extract",
        Mock(
            return_value=ExtractedRepairDetails(
                faq_question="What is the service charge?"
            )
        ),
    )

    state = service.run(state, ["What is the service charge?"])

    assert state.paused_for_rag is True

    assert state.completed is False


# ======================================
# SUCCESSFUL RAG RESUME
# ======================================


def test_resume_after_rag(service, state, monkeypatch):

    monkeypatch.setattr(
        service.agent,
        "extract",
        Mock(
            return_value=ExtractedRepairDetails(
                faq_question="What is the service charge?"
            )
        ),
    )

    state = service.run(state, ["What is the service charge?"])

    state = service.resume_after_rag(
        state, answer="AC servicing costs Rs. 599.", answer_found=True
    )

    assert state.paused_for_rag is False

    assert state.details.faq_question is None

    assert state.final_result.next_action == (DetailAction.ASK_QUESTION)


# ======================================
# UNKNOWN FAQ ANSWER
# ======================================


def test_unknown_faq_handoff(service, state, monkeypatch):

    monkeypatch.setattr(
        service.agent,
        "extract",
        Mock(
            return_value=ExtractedRepairDetails(
                faq_question="Exact control board repair cost?"
            )
        ),
    )

    state = service.run(state, ["Exact control board repair cost?"])

    state = service.resume_after_rag(
        state, answer="I do not have that information.", answer_found=False
    )

    assert state.completed is True

    assert state.final_result.human_handoff is True


# ======================================
# TERMINAL STATE PROTECTION
# ======================================


def test_completed_conversation_rejects_input(service, state):

    state.completed = True

    with pytest.raises(ValueError):

        service.process_turn(state, "Another response")
