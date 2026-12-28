import logging

from langsmith import traceable

from app.repositories.log_repository import LogRepository
from app.services.handoff_service import HandoffService

from app.schemas.documents import DecisionLog, WaitingListLog

from app.schemas.decision import (
    DecisionResult,
    WaitingListResult,
    BatchDecisionResult,
    DecisionAction,
)

from app.schemas.handoff import HandoffInput, HandoffCategory, HandoffPriority

from app.schemas.audit import AuditResult

logger = logging.getLogger(__name__)


class DecisionLoggingService:

    def __init__(self, log_repository=None, handoff_service=None):
        self.log_repository = log_repository or LogRepository()

        self.handoff_service = handoff_service or HandoffService(self.log_repository)

    # ======================================
    # SAVE ORIGINAL VISIT DECISION
    # ======================================

    @traceable(name="decision_logging.save_decision", run_type="tool")
    def save_decision(self, result: DecisionResult) -> str:

        document = DecisionLog(
            run_id=result.run_id,
            visit_id=result.visit_id,
            customer_id=result.customer_id,
            decision=result.action.value,
            reason=result.reason,
            human_handoff=result.human_handoff,
            priority="high" if result.urgent else "normal",
            metadata=result.model_dump(mode="json"),
        )

        return self.log_repository.save_decision(document)

    # ======================================
    # SAVE WAITING LIST DECISION
    # ======================================

    @traceable(name="decision_logging.save_waiting_list", run_type="tool")
    def save_waiting_list(self, result: WaitingListResult) -> str:

        document = WaitingListLog(
            run_id=result.run_id,
            waiting_list_id=result.waiting_list_id,
            customer_id=result.customer_id,
            visit_id=result.visit_id,
            raw_response=result.raw_response,
            decision=result.action.value,
            reason=result.reason,
            human_handoff=(
                result.action == DecisionAction.WAITLIST_PENDING
                and bool(result.raw_response)
                and bool(result.raw_response.strip())
            ),
            metadata=result.model_dump(mode="json"),
        )

        return self.log_repository.save_waiting_list_log(document)

    # ======================================
    # CREATE HUMAN HANDOFF
    # ======================================

    @traceable(name="decision_logging.create_handoff", run_type="tool")
    def create_handoff(self, result: DecisionResult):

        if not result.human_handoff:
            return None

        category = result.handoff_category or HandoffCategory.AMBIGUOUS_RESPONSE

        if result.urgent:
            category = HandoffCategory.URGENT_SAFETY

        request = HandoffInput(
            run_id=result.run_id,
            visit_id=result.visit_id,
            customer_id=result.customer_id,
            category=category,
            reason=result.handoff_reason or result.reason,
            priority=(
                HandoffPriority.HIGH if result.urgent else HandoffPriority.NORMAL
            ),
        )

        return self.handoff_service.create(request)

    # ======================================
    # PERSIST COMPLETE BATCH AUDIT
    # ======================================

    @traceable(
        name="decision_logging.persist_batch",
        run_type="chain",
        tags=["decision-agent", "mongodb", "audit"],
    )
    def persist_batch(self, batch: BatchDecisionResult) -> AuditResult:

        audit = AuditResult(run_id=batch.run_id)

        # Log every original appointment decision.

        for result in batch.decisions:

            try:
                self.save_decision(result)
                audit.decision_logs_saved += 1

            except Exception as exc:
                logger.exception("Decision log persistence failed")

                audit.errors.append(
                    f"Visit {result.visit_id}: "
                    f"decision log failed: "
                    f"{type(exc).__name__}"
                )

            # Handoff persistence is attempted even
            # if the decision log could not be saved.

            if result.human_handoff:

                try:
                    handoff = self.create_handoff(result)

                    if handoff is not None and handoff.saved:
                        audit.handoffs_saved += 1

                    else:
                        audit.errors.append(
                            f"Visit {result.visit_id}: " "handoff persistence failed"
                        )

                except Exception as exc:
                    logger.exception("Human handoff persistence failed")

                    audit.errors.append(
                        f"Visit {result.visit_id}: "
                        f"handoff failed: "
                        f"{type(exc).__name__}"
                    )

        # Log every attempted waiting list offer.

        for result in batch.waiting_list_results:

            try:
                self.save_waiting_list(result)
                audit.waiting_list_logs_saved += 1

            except Exception as exc:
                logger.exception("Waiting list log persistence failed")

                audit.errors.append(
                    f"Waiting entry {result.waiting_list_id}: "
                    f"log failed: {type(exc).__name__}"
                )

        return audit
