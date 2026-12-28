import pytest

from app.services.waiting_list_response_service import WaitingListResponseService

from app.schemas.waiting_list import WaitingListIntent


@pytest.fixture
def service():
    return WaitingListResponseService()


@pytest.mark.parametrize(
    "response",
    [
        "Yes",
        "Yes, 9 AM works for me.",
        "Yes, I can accept the available slot.",
        "Yes, 10 AM works for me.",
        "Yes, I am available.",
        "Haan, theek hai",
        "हाँ",
    ],
)
def test_acceptance(service, response):

    result = service.interpret(response)

    assert result.intent == WaitingListIntent.ACCEPT


@pytest.mark.parametrize("response", ["No", "No thanks", "I decline", "Nahi"])
def test_decline(service, response):

    result = service.interpret(response)

    assert result.intent == WaitingListIntent.DECLINE


@pytest.mark.parametrize("response", [None, "", "   "])
def test_no_answer(service, response):

    result = service.interpret(response)

    assert result.intent == WaitingListIntent.NO_ANSWER


@pytest.mark.parametrize(
    "response",
    [
        "Maybe later",
        "Yes, but I am not sure",
        "I am not available",
        "Can you come tomorrow instead?",
    ],
)
def test_ambiguous(service, response):

    result = service.interpret(response)

    assert result.intent == WaitingListIntent.AMBIGUOUS


def test_opt_out(service):

    result = service.interpret("Do not call me again")

    assert result.intent == WaitingListIntent.OPT_OUT
