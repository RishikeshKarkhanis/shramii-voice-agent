import logging

from langsmith import traceable

from app.repositories.log_repository import LogRepository

from app.schemas.documents import HumanHandoff

from app.schemas.handoff import (
    HandoffInput,
    HandoffResult,
    HandoffCategory,
    HandoffPriority,
)

logger = logging.getLogger(__name__)


class HandoffService:

    def __init__(self, log_repository=None):

        self.log_repository = (
            log_repository if log_repository is not None else LogRepository()
        )

    @traceable(
        name="handoff_service.create",
        run_type="tool",
        tags=["human-handoff", "mongodb"],
    )
    def create(self, request: HandoffInput) -> HandoffResult:

        priority = request.priority

        # Safety issues always receive high priority.
        if request.category == HandoffCategory.URGENT_SAFETY:

            priority = HandoffPriority.HIGH

        try:

            document = HumanHandoff(
                run_id=request.run_id,
                visit_id=request.visit_id,
                customer_id=request.customer_id,
                category=request.category.value,
                priority=priority.value,
                reason=request.reason,
                status="pending",
            )

            handoff_id = self.log_repository.save_handoff(document)

            return HandoffResult(
                run_id=request.run_id,
                visit_id=request.visit_id,
                customer_id=request.customer_id,
                category=request.category,
                priority=priority,
                reason=request.reason,
                handoff_id=handoff_id,
                saved=True,
            )

        except Exception as exc:

            logger.exception(
                "Human handoff persistence failed " "for run=%s visit=%s",
                request.run_id,
                request.visit_id,
            )

            return HandoffResult(
                run_id=request.run_id,
                visit_id=request.visit_id,
                customer_id=request.customer_id,
                category=request.category,
                priority=priority,
                reason=request.reason,
                saved=False,
                error=type(exc).__name__,
            )

    def get_pending_handoffs(self):

        return self.log_repository.get_pending_handoffs()
