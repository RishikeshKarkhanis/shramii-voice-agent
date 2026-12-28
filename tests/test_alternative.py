from datetime import date, time

import pytest

from app.schemas.decision import SlotOption

from app.schemas.alternative import (
    AlternativeInput,
    AlternativeSelection,
    AlternativeIntent,
)

from app.services.alternative_service import AlternativeService


@pytest.fixture
def request_data():

    slots = [
        SlotOption(
            slot_id=101,
            technician_id=1,
            technician_name="Rajesh",
            specialization="AC",
            slot_date=date(2027, 1, 1),
            start_time=time(15, 0),
            end_time=time(16, 0),
        ),
        SlotOption(
            slot_id=102,
            technician_id=1,
            technician_name="Rajesh",
            specialization="AC",
            slot_date=date(2027, 1, 1),
            start_time=time(16, 0),
            end_time=time(17, 0),
        ),
    ]

    return AlternativeInput(
        run_id="ALTERNATIVE-TEST",
        visit_id=1,
        customer_id=1,
        response="3 PM works for me",
        alternatives=slots,
    )


def test_valid_selection(request_data):

    selection = AlternativeSelection(
        intent=AlternativeIntent.ACCEPT,
        selected_slot_id=101,
        reason="Customer accepted first option",
    )

    result = AlternativeService.validate_selection(request_data, selection)

    assert result.intent == AlternativeIntent.ACCEPT

    assert result.selected_slot.slot_id == 101


def test_hallucinated_slot(request_data):

    selection = AlternativeSelection(
        intent=AlternativeIntent.ACCEPT,
        selected_slot_id=999,
        reason="Customer accepted slot",
    )

    result = AlternativeService.validate_selection(request_data, selection)

    assert result.intent == AlternativeIntent.AMBIGUOUS

    assert result.selected_slot is None


def test_missing_slot_id(request_data):

    selection = AlternativeSelection(
        intent=AlternativeIntent.ACCEPT, reason="Customer accepted"
    )

    result = AlternativeService.validate_selection(request_data, selection)

    assert result.intent == AlternativeIntent.AMBIGUOUS


@pytest.mark.parametrize(
    "intent",
    [
        AlternativeIntent.DECLINE,
        AlternativeIntent.AMBIGUOUS,
        AlternativeIntent.CANCEL,
        AlternativeIntent.OPT_OUT,
        AlternativeIntent.URGENT,
    ],
)
def test_non_acceptance_intents(request_data, intent):

    selection = AlternativeSelection(intent=intent, reason="Test response")

    result = AlternativeService.validate_selection(request_data, selection)

    assert result.intent == intent

    assert result.selected_slot is None
