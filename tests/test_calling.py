import pytest

from app.agents.calling_agent import CallingAgent

from app.schemas.call import CallInput, CallIntent, CallStatus, CallAction

# ==========================================
# FIXTURES
# ==========================================


@pytest.fixture
def agent():

    return CallingAgent()


def make_call(response=None, attempt=1, opted_out=False):

    return CallInput(
        run_id="UNIT-TEST",
        visit_id=1,
        customer_id=1,
        raw_response=response,
        attempt_number=attempt,
        do_not_call=opted_out,
    )


# ==========================================
# 1. VALID DTMF RESPONSES
# ==========================================


@pytest.mark.parametrize(
    "response,expected_intent,expected_action",
    [
        ("1", CallIntent.CONFIRM, CallAction.DETAIL_AGENT),
        ("2", CallIntent.CANCEL, CallAction.DECISION_AGENT),
        ("3", CallIntent.RESCHEDULE, CallAction.DETAIL_AGENT),
    ],
)
def test_valid_dtmf(agent, response, expected_intent, expected_action):

    result = agent.process(make_call(response))

    assert result.intent == expected_intent

    assert result.next_action == expected_action

    assert result.call_status == CallStatus.ANSWERED

    assert result.human_handoff is False


# ==========================================
# 2. INVALID RESPONSES
# ==========================================


@pytest.mark.parametrize(
    "response", ["0", "4", "5", "6", "7", "8", "9", "*", "#", "", "hello"]
)
def test_invalid_response(agent, response):

    result = agent.process(make_call(response))

    assert result.intent == CallIntent.INVALID

    assert result.call_status == CallStatus.INVALID

    assert result.next_action == CallAction.RETRY


# ==========================================
# 3. RETRY LIMIT
# ==========================================


@pytest.mark.parametrize("attempt", [1, 2])
def test_retry_allowed(agent, attempt):

    result = agent.process(make_call("7", attempt))

    assert result.next_action == CallAction.RETRY

    assert result.human_handoff is False


def test_retry_exhausted(agent):

    result = agent.process(make_call("7", attempt=3))

    assert result.intent == CallIntent.INVALID

    assert result.next_action == CallAction.HUMAN_HANDOFF

    assert result.human_handoff is True


# ==========================================
# 4. NO ANSWER
# ==========================================


def test_no_answer(agent):

    result = agent.process(make_call(None))

    assert result.intent == CallIntent.NO_ANSWER

    assert result.call_status == CallStatus.NO_ANSWER

    assert result.next_action == CallAction.DECISION_AGENT

    assert result.raw_response is None


# ==========================================
# 5. OPT-OUT DETECTION
# ==========================================


@pytest.mark.parametrize(
    "response",
    [
        "Do not call me again",
        "DON'T CALL ME AGAIN!",
        "Stop calling me.",
        "Never call me again",
        "Mujhe dobara call mat karna",
        "Mujhe call mat karo",
        "मुझे दोबारा कॉल मत करना",
    ],
)
def test_opt_out(agent, response):

    result = agent.process(make_call(response))

    assert result.intent == CallIntent.OPT_OUT

    assert result.call_status == CallStatus.OPTED_OUT

    assert result.do_not_call is True

    assert result.next_action == CallAction.DECISION_AGENT


# ==========================================
# 6. PREVIOUSLY OPTED-OUT CUSTOMER
# ==========================================


def test_previously_opted_out(agent):

    result = agent.process(make_call(response="1", opted_out=True))

    assert result.skipped is True

    assert result.do_not_call is True

    assert result.intent == CallIntent.OPT_OUT

    assert result.next_action == CallAction.END


# ==========================================
# 7. RESPONSE NORMALIZATION
# ==========================================


@pytest.mark.parametrize("response", [" 1 ", "1.", "1!", "１"])
def test_normalization(agent, response):

    result = agent.process(make_call(response))

    assert result.intent == CallIntent.CONFIRM


# ==========================================
# 8. IDENTIFIER PRESERVATION
# ==========================================


def test_identifier_preservation(agent):

    result = agent.process(
        CallInput(
            run_id="CUSTOM-RUN",
            visit_id=42,
            customer_id=21,
            raw_response="3",
            attempt_number=2,
        )
    )

    assert result.run_id == "CUSTOM-RUN"

    assert result.visit_id == 42

    assert result.customer_id == 21

    assert result.attempt_number == 2


# ==========================================
# 9. RESPONSE AFTER INVALID ATTEMPT
# ==========================================


def test_valid_response_after_retry(agent):

    first = agent.process(make_call("7", attempt=1))

    second = agent.process(make_call("1", attempt=2))

    assert first.next_action == CallAction.RETRY

    assert second.intent == CallIntent.CONFIRM

    assert second.next_action == CallAction.DETAIL_AGENT


@pytest.mark.parametrize(
    "response,expected",
    [
        ("Do not call me again", True),
        ("DO NOT CALL ME AGAIN", True),
        ("Don't call me again", True),
        ("Stop calling me", True),
        ("Mujhe dobara call mat karna", True),
        ("मुझे दोबारा कॉल मत करना", True),
        ("Do   not call me again", True),
        ("Please confirm my appointment", False),
        ("1", False),
        ("", False),
    ],
)
def test_opt_out_normalization(response, expected):

    agent = CallingAgent()

    assert agent.is_opt_out(response) == expected
