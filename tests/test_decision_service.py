from datetime import date

import pytest

from app.services.decision_service import DecisionService

from app.schemas.decision import (
    DecisionInput,
    DecisionIntent,
    BatchDecisionInput,
    WaitingListInput,
)


def create_decision(**kwargs):

    data = {
        "run_id": "TEST-RUN",
        "visit_id": 1,
        "customer_id": 1,
        "appliance": "AC",
        "intent": DecisionIntent.CONFIRM,
    }

    data.update(kwargs)

    return DecisionInput(**data)


def create_batch(decisions=None, waiting_responses=None):

    return BatchDecisionInput(
        run_id="TEST-RUN",
        schedule_date=date.today(),
        decisions=decisions or [],
        waiting_list_responses=waiting_responses or [],
    )


# ======================================
# EXECUTION PRIORITY
# ======================================


@pytest.mark.parametrize(
    "intent,expected",
    [
        (DecisionIntent.OPT_OUT, 1),
        (DecisionIntent.HUMAN_HANDOFF, 2),
        (DecisionIntent.CANCEL, 3),
        (DecisionIntent.NO_ANSWER, 4),
        (DecisionIntent.CONFIRM, 5),
        (DecisionIntent.RESCHEDULE, 6),
        (DecisionIntent.UNKNOWN, 7),
    ],
)
def test_execution_priority(intent, expected):

    request = create_decision(intent=intent)

    assert DecisionService.get_priority(request) == expected


def test_urgent_has_highest_priority():

    request = create_decision(intent=DecisionIntent.CONFIRM, urgent=True)

    assert DecisionService.get_priority(request) == 0


def test_cancellation_before_rescheduling():

    cancellation = create_decision(intent=DecisionIntent.CANCEL)

    reschedule = create_decision(intent=DecisionIntent.RESCHEDULE)

    assert DecisionService.get_priority(cancellation) < DecisionService.get_priority(
        reschedule
    )


# ======================================
# BATCH VALIDATION
# ======================================


def test_valid_batch():

    request = create_batch(decisions=[create_decision()])

    DecisionService.validate_batch(request)


def test_duplicate_visit_rejected():

    request = create_batch(decisions=[create_decision(), create_decision()])

    with pytest.raises(ValueError, match="Duplicate visit"):

        DecisionService.validate_batch(request)


def test_mismatched_run_id_rejected():

    request = create_batch(decisions=[create_decision(run_id="INVALID-RUN")])

    with pytest.raises(ValueError, match="run ID"):

        DecisionService.validate_batch(request)


def test_duplicate_waiting_response_rejected():

    response = WaitingListInput(run_id="TEST-RUN", waiting_list_id=1, response="Yes")

    request = create_batch(waiting_responses=[response, response])

    with pytest.raises(ValueError, match="Duplicate waiting"):

        DecisionService.validate_batch(request)


def test_waiting_run_id_mismatch():

    response = WaitingListInput(run_id="INVALID-RUN", waiting_list_id=1, response="Yes")

    request = create_batch(waiting_responses=[response])

    with pytest.raises(ValueError, match="run ID"):

        DecisionService.validate_batch(request)
