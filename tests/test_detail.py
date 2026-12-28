from datetime import time
from unittest.mock import Mock

import pytest

from app.agents.detail_agent import DetailAgent

from app.schemas.details import (
    DetailInput,
    DetailMessage,
    DetailIntent,
    DetailAction,
    DetailField,
    ExtractedRepairDetails,
)

# ======================================
# FIXTURES
# ======================================


@pytest.fixture
def agent():

    return DetailAgent(llm=Mock())


@pytest.fixture
def request_data():

    return DetailInput(
        run_id="UNIT-TEST",
        visit_id=1,
        customer_id=1,
        appliance="AC",
        original_time=time(9, 0),
    )


@pytest.fixture
def complete_details():

    return ExtractedRepairDetails(
        appliance="AC",
        problem="Not cooling",
        landmark="Near C21 Mall",
        preferred_time=time(15, 0),
        language="hinglish",
    )


# ======================================
# COMPLETE INFORMATION
# ======================================


def test_complete_details(agent, request_data, complete_details):

    result = agent.evaluate(request_data, complete_details)

    assert result.completed is True

    assert result.next_action == (DetailAction.DECISION_AGENT)

    assert result.missing_fields == []


# ======================================
# MISSING INFORMATION
# ======================================


@pytest.mark.parametrize(
    "field, expected",
    [
        ("problem", DetailField.PROBLEM),
        ("landmark", DetailField.LANDMARK),
        ("preferred_time", DetailField.PREFERRED_TIME),
    ],
)
def test_missing_fields(agent, request_data, complete_details, field, expected):

    setattr(complete_details, field, None)

    result = agent.evaluate(request_data, complete_details)

    assert result.next_action == (DetailAction.ASK_QUESTION)

    assert expected in result.missing_fields

    assert result.completed is False


# ======================================
# CUSTOMER INTENT
# ======================================


def test_cancellation(agent, request_data):

    details = ExtractedRepairDetails(intent=DetailIntent.CANCEL)

    result = agent.evaluate(request_data, details)

    assert result.next_action == (DetailAction.DECISION_AGENT)

    assert result.completed is True


def test_unavailable_is_not_cancellation(agent, request_data):

    details = ExtractedRepairDetails(intent=DetailIntent.UNAVAILABLE)

    result = agent.evaluate(request_data, details)

    assert result.next_action == (DetailAction.CLARIFY)

    assert result.completed is False


def test_customer_opt_out(agent, request_data):

    details = ExtractedRepairDetails(intent=DetailIntent.OPT_OUT)

    result = agent.evaluate(request_data, details)

    assert result.do_not_call is True

    assert result.next_action == (DetailAction.DECISION_AGENT)

    assert result.details.intent != (DetailIntent.CANCEL)


def test_unknown_intent(agent, request_data):

    details = ExtractedRepairDetails(intent=DetailIntent.UNKNOWN)

    result = agent.evaluate(request_data, details)

    assert result.next_action == (DetailAction.CLARIFY)


# ======================================
# SAFETY AND URGENCY
# ======================================


def test_urgent_safety(agent, request_data):

    details = ExtractedRepairDetails(
        appliance="AC",
        problem="Burning smell",
        urgent=True,
        urgency_reason="Electrical hazard",
    )

    result = agent.evaluate(request_data, details)

    assert result.human_handoff is True

    assert result.next_action == (DetailAction.HUMAN_HANDOFF)


def test_safety_overrides_complete_details(agent, request_data, complete_details):

    complete_details.urgent = True

    result = agent.evaluate(request_data, complete_details)

    assert result.next_action == (DetailAction.HUMAN_HANDOFF)


@pytest.mark.parametrize(
    "response",
    [
        "There is a burning smell.",
        "AC se jalne ki smell aa rahi hai.",
        "I received an electric shock.",
        "AC se jalne ki badbu aa rahi hai.",
        "जलने की बदबू आ रही है।",
    ],
)
def test_safety_keyword_detection(agent, request_data, response):

    request_data.conversation = [DetailMessage(role="customer", content=response)]

    assert agent.detect_safety_signal(request_data) is not None


# ======================================
# AMBIGUOUS TIME
# ======================================


def test_ambiguous_time(agent, request_data):

    details = ExtractedRepairDetails(ambiguous_time=True)

    result = agent.evaluate(request_data, details)

    assert result.next_action == (DetailAction.CLARIFY)

    assert result.clarification_attempts == 1


def test_clarification_limit(agent, request_data):

    request_data.clarification_attempts = agent.MAX_CLARIFICATIONS

    details = ExtractedRepairDetails(ambiguous_time=True)

    result = agent.evaluate(request_data, details)

    assert result.human_handoff is True

    assert result.next_action == (DetailAction.HUMAN_HANDOFF)


# ======================================
# FAQ ROUTING
# ======================================


def test_faq_routing(agent, request_data):

    details = ExtractedRepairDetails(faq_question="How much does AC servicing cost?")

    result = agent.evaluate(request_data, details)

    assert result.next_action == DetailAction.RAG

    assert result.completed is False


def test_urgent_overrides_faq(agent, request_data):

    details = ExtractedRepairDetails(
        urgent=True, faq_question="How much will repair cost?"
    )

    result = agent.evaluate(request_data, details)

    assert result.next_action == (DetailAction.HUMAN_HANDOFF)


# ======================================
# LLM FAILURE HANDLING
# ======================================


def test_llm_failure(agent, request_data, monkeypatch):

    monkeypatch.setattr(
        agent, "extract", Mock(side_effect=RuntimeError("Simulated Gemini failure"))
    )

    result = agent.process(request_data)

    assert result.human_handoff is True

    assert result.next_action == (DetailAction.HUMAN_HANDOFF)

    assert result.reason == "LLM extraction failed"


def test_safety_during_llm_failure(agent, request_data, monkeypatch):

    request_data.conversation = [
        DetailMessage(role="customer", content="AC se jalne ki smell aa rahi hai.")
    ]

    monkeypatch.setattr(
        agent, "extract", Mock(side_effect=RuntimeError("Simulated Gemini failure"))
    )

    result = agent.process(request_data)

    assert result.details.urgent is True

    assert result.human_handoff is True


# ======================================
# IDENTIFIER PRESERVATION
# ======================================


def test_identifier_preservation(agent, request_data, complete_details):

    result = agent.evaluate(request_data, complete_details)

    assert result.run_id == request_data.run_id

    assert result.visit_id == request_data.visit_id

    assert result.customer_id == request_data.customer_id
