from datetime import date
from unittest.mock import Mock

from app.services.decision_logging_service import DecisionLoggingService

from app.schemas.decision import (
    DecisionResult,
    DecisionIntent,
    DecisionAction,
    WaitingListResult,
    BatchDecisionResult,
)

from app.schemas.handoff import HandoffCategory, HandoffPriority


def create_decision(**kwargs):

    data = {
        "run_id": "TEST-RUN",
        "visit_id": 1,
        "customer_id": 1,
        "intent": DecisionIntent.CONFIRM,
        "action": DecisionAction.CONFIRMED,
        "reason": "Customer confirmed appointment",
        "message": "Appointment confirmed",
    }

    data.update(kwargs)

    return DecisionResult(**data)


def create_batch(decisions=None, waiting_results=None):

    return BatchDecisionResult(
        run_id="TEST-RUN",
        schedule_date=date.today(),
        decisions=decisions or [],
        waiting_list_results=waiting_results or [],
    )


def create_service():

    repository = Mock()
    handoff_service = Mock()

    handoff_service.create.return_value = Mock(saved=True)

    service = DecisionLoggingService(
        log_repository=repository, handoff_service=handoff_service
    )

    return service, repository, handoff_service


# ======================================
# TEST 1: NORMAL DECISION LOG
# ======================================


def test_normal_decision_logging():

    service, repository, handoff_service = create_service()

    batch = create_batch(decisions=[create_decision()])

    audit = service.persist_batch(batch)

    assert audit.success
    assert audit.decision_logs_saved == 1
    assert audit.handoffs_saved == 0

    repository.save_decision.assert_called_once()
    handoff_service.create.assert_not_called()


# ======================================
# TEST 2: HUMAN HANDOFF
# ======================================


def test_human_handoff_logging():

    service, repository, handoff_service = create_service()

    decision = create_decision(
        intent=DecisionIntent.HUMAN_HANDOFF,
        action=DecisionAction.HUMAN_HANDOFF,
        human_handoff=True,
        handoff_category=HandoffCategory.AMBIGUOUS_RESPONSE,
    )

    audit = service.persist_batch(create_batch(decisions=[decision]))

    assert audit.success
    assert audit.decision_logs_saved == 1
    assert audit.handoffs_saved == 1

    handoff_service.create.assert_called_once()


# ======================================
# TEST 3: URGENT SAFETY PRIORITY
# ======================================


def test_urgent_handoff_priority():

    service, repository, handoff_service = create_service()

    decision = create_decision(
        intent=DecisionIntent.HUMAN_HANDOFF,
        action=DecisionAction.HUMAN_HANDOFF,
        human_handoff=True,
        urgent=True,
        reason="Customer reported burning smell",
    )

    audit = service.persist_batch(create_batch(decisions=[decision]))

    request = handoff_service.create.call_args.args[0]

    assert audit.success
    assert request.priority == HandoffPriority.HIGH
    assert request.category == HandoffCategory.URGENT_SAFETY


# ======================================
# TEST 4: DECISION LOG FAILURE
# ======================================


def test_decision_log_failure():

    service, repository, handoff_service = create_service()

    repository.save_decision.side_effect = RuntimeError("MongoDB unavailable")

    audit = service.persist_batch(create_batch(decisions=[create_decision()]))

    assert not audit.success
    assert audit.decision_logs_saved == 0
    assert len(audit.errors) == 1


# ======================================
# TEST 5: HANDOFF DESPITE LOG FAILURE
# ======================================


def test_handoff_survives_decision_log_failure():

    service, repository, handoff_service = create_service()

    repository.save_decision.side_effect = RuntimeError("Decision log write failed")

    decision = create_decision(
        intent=DecisionIntent.HUMAN_HANDOFF,
        action=DecisionAction.HUMAN_HANDOFF,
        human_handoff=True,
        urgent=True,
    )

    audit = service.persist_batch(create_batch(decisions=[decision]))

    assert not audit.success
    assert audit.decision_logs_saved == 0
    assert audit.handoffs_saved == 1

    handoff_service.create.assert_called_once()


# ======================================
# TEST 6: HANDOFF PERSISTENCE FAILURE
# ======================================


def test_handoff_persistence_failure():

    service, repository, handoff_service = create_service()

    handoff_service.create.return_value = Mock(saved=False)

    decision = create_decision(
        intent=DecisionIntent.HUMAN_HANDOFF,
        action=DecisionAction.HUMAN_HANDOFF,
        human_handoff=True,
    )

    audit = service.persist_batch(create_batch(decisions=[decision]))

    assert not audit.success
    assert audit.decision_logs_saved == 1
    assert audit.handoffs_saved == 0
    assert len(audit.errors) == 1


# ======================================
# TEST 7: WAITING LIST LOG
# ======================================


def test_waiting_list_logging():

    service, repository, handoff_service = create_service()

    waiting_result = WaitingListResult(
        run_id="TEST-RUN",
        waiting_list_id=1,
        customer_id=11,
        action=DecisionAction.WAITLIST_ALLOCATED,
        reason="Customer accepted released slot",
        raw_response="Yes",
    )

    audit = service.persist_batch(create_batch(waiting_results=[waiting_result]))

    assert audit.success
    assert audit.waiting_list_logs_saved == 1

    repository.save_waiting_list_log.assert_called_once()


# ======================================
# TEST 8: AMBIGUOUS WAITING RESPONSE
# ======================================


def test_ambiguous_waiting_response():

    service, repository, handoff_service = create_service()

    waiting_result = WaitingListResult(
        run_id="TEST-RUN",
        waiting_list_id=1,
        customer_id=11,
        action=DecisionAction.WAITLIST_PENDING,
        reason="Customer response was ambiguous",
        raw_response="Maybe later",
    )

    audit = service.persist_batch(create_batch(waiting_results=[waiting_result]))

    document = repository.save_waiting_list_log.call_args.args[0]

    assert audit.success
    assert document.human_handoff is True


# ======================================
# TEST 9: EMPTY BATCH
# ======================================


def test_empty_batch():

    service, repository, handoff_service = create_service()

    audit = service.persist_batch(create_batch())

    assert audit.success
    assert audit.decision_logs_saved == 0
    assert audit.waiting_list_logs_saved == 0
    assert audit.handoffs_saved == 0
