import logging

from sqlalchemy import select
from langsmith import traceable

from app.database.postgres import SessionLocal
from app.database.models import Visit

from app.agents.decision_agent import DecisionAgent
from app.agents.waiting_list_agent import WaitingListAgent

from app.services.alternative_service import AlternativeService

from app.repositories.schedule_repository import ScheduleRepository

from app.services.decision_logging_service import (
    DecisionLoggingService
)

from app.schemas.decision import (
    DecisionInput,
    DecisionResult,
    DecisionIntent,
    DecisionAction,
    BatchDecisionInput,
    BatchDecisionResult,
)

logger = logging.getLogger(__name__)


class DecisionService:

    def __init__(self, alternative_service=None, logging_service=None):
        self.alternative_service = alternative_service
        self.logging_service = logging_service

    # ======================================
    # EXECUTION PRIORITY
    # ======================================

    @staticmethod
    def get_priority(request: DecisionInput) -> int:

        if request.urgent:
            return 0

        if request.do_not_call or request.intent == DecisionIntent.OPT_OUT:
            return 1

        if request.human_handoff or request.intent == DecisionIntent.HUMAN_HANDOFF:
            return 2

        priorities = {
            DecisionIntent.CANCEL: 3,
            DecisionIntent.NO_ANSWER: 4,
            DecisionIntent.CONFIRM: 5,
            DecisionIntent.RESCHEDULE: 6,
            DecisionIntent.UNKNOWN: 7,
        }

        return priorities.get(request.intent, 7)

    # ======================================
    # VALIDATE BATCH REQUEST
    # ======================================

    @staticmethod
    def validate_batch(request: BatchDecisionInput):

        visit_ids = set()

        for decision in request.decisions:

            if decision.run_id != request.run_id:
                raise ValueError("Decision run ID does not match batch run ID")

            if decision.visit_id in visit_ids:
                raise ValueError(f"Duplicate visit ID: {decision.visit_id}")

            visit_ids.add(decision.visit_id)

        waiting_ids = set()

        for response in request.waiting_list_responses:

            if response.run_id != request.run_id:
                raise ValueError("Waiting list response run ID mismatch")

            if response.waiting_list_id in waiting_ids:
                raise ValueError("Duplicate waiting list response")

            waiting_ids.add(response.waiting_list_id)

    # ======================================
    # VALIDATE BOOKING DATE
    # ======================================

    @staticmethod
    def validate_booking_dates(session, request):

        for decision in request.decisions:

            visit = session.get(Visit, decision.visit_id)

            if visit is None:
                raise ValueError(f"Visit {decision.visit_id} does not exist")

            if visit.visit_date != request.schedule_date:
                raise ValueError(f"Visit {visit.id} belongs to another date")

            if visit.customer_id != decision.customer_id:
                raise ValueError(f"Customer mismatch for visit {visit.id}")

    # ======================================
    # PROCESS INDIVIDUAL DECISION
    # ======================================

    @traceable(name="decision_service.process_decision", run_type="chain")
    def process_decision(
        self, agent: DecisionAgent, request: DecisionInput
    ) -> DecisionResult:

        result = agent.process(request)

        if result.action == DecisionAction.OFFER_ALTERNATIVES:

            print(f"\nAlternatives for Visit {request.visit_id}:")

            for index, slot in enumerate(result.alternatives, start=1):
                print(
                    f"Option {index}: "
                    f"{slot.start_time} - "
                    f"{slot.technician_name}"
                )

            if self.alternative_service is None:
                self.alternative_service = AlternativeService()

            result = agent.process_alternative_responses(
                request, result, self.alternative_service
            )

        return result

    # ======================================
    # VALIDATE FINAL SCHEDULE
    # ======================================

    @staticmethod
    def validate_schedule(session, schedule_date):

        repository = ScheduleRepository(session)

        schedule = repository.get_daily_schedule(schedule_date)

        occupied_slots = set()
        scheduled_visits = set()
        technician_times = set()

        for allocation in schedule:

            slot = allocation.slot
            visit = allocation.visit

            technician_time = (slot.technician_id, slot.slot_date, slot.start_time)

            if allocation.slot_id in occupied_slots:
                raise ValueError("Duplicate active slot allocation")

            if allocation.visit_id in scheduled_visits:
                raise ValueError("Visit has multiple active allocations")

            if technician_time in technician_times:
                raise ValueError("Technician has overlapping appointments")

            if visit.status == "cancelled":
                raise ValueError("Cancelled visit has an active allocation")

            if visit.visit_date != slot.slot_date:
                raise ValueError("Visit and slot dates do not match")

            if not slot.is_available:
                raise ValueError("Appointment assigned to unavailable slot")

            occupied_slots.add(allocation.slot_id)
            scheduled_visits.add(allocation.visit_id)
            technician_times.add(technician_time)

        return schedule

    # ======================================
    # BUILD BATCH SUMMARY
    # ======================================

    @staticmethod
    def build_summary(
        request, decisions, waiting_results, released_slots
    ) -> BatchDecisionResult:

        def count(action):
            return sum(result.action == action for result in decisions)

        return BatchDecisionResult(
            run_id=request.run_id,
            schedule_date=request.schedule_date,
            decisions=decisions,
            waiting_list_results=waiting_results,
            released_slots=released_slots,
            total_confirmed=count(DecisionAction.CONFIRMED),
            total_cancelled=count(DecisionAction.CANCELLED),
            total_rescheduled=count(DecisionAction.RESCHEDULED),
            total_pending=count(DecisionAction.PENDING),
            total_opted_out=(
                count(DecisionAction.OPTED_OUT)
                + sum(
                    result.action == DecisionAction.OPTED_OUT
                    for result in waiting_results
                )
            ),
            total_handoffs=sum(result.human_handoff for result in decisions),
            total_waitlist_allocated=sum(
                result.action == DecisionAction.WAITLIST_ALLOCATED
                for result in waiting_results
            ),
            errors=[],
        )

    # ======================================
    # EXECUTE BATCH USING EXISTING SESSION
    # ======================================

    @traceable(
        name="decision_service.execute_batch",
        run_type="chain",
        tags=["decision-agent", "batch-scheduling"],
    )
    def execute_batch(
        self, session, request: BatchDecisionInput
    ) -> BatchDecisionResult:

        self.validate_batch(request)

        self.validate_booking_dates(session, request)

        decision_agent = DecisionAgent(session)

        waiting_agent = WaitingListAgent(session)

        ordered_requests = sorted(
            request.decisions, key=lambda item: (self.get_priority(item), item.visit_id)
        )

        decisions = []

        released_slots = {}

        # Process original appointments first.

        for decision_request in ordered_requests:

            result = self.process_decision(decision_agent, decision_request)

            decisions.append(result)

            if not result.success:
                raise RuntimeError(result.error or result.reason)

            if result.released_slot is not None:

                released_slots[result.released_slot.slot_id] = result.released_slot

        # Some released slots may have already been
        # occupied by rescheduled original customers.

        available_released_slots = [
            slot
            for slot in released_slots.values()
            if decision_agent.slot_repo.is_available(slot.slot_id)
        ]

        # Process waiting list only after original visits.

        waiting_responses = {
            item.waiting_list_id: item.response
            for item in request.waiting_list_responses
        }

        waiting_results = waiting_agent.fill_released_slots(
            run_id=request.run_id,
            released_slots=available_released_slots,
            responses=waiting_responses,
        )

        # Validate all changes before committing.

        session.flush()

        self.validate_schedule(session, request.schedule_date)

        # Return original visit results in ID order.

        decisions.sort(key=lambda result: result.visit_id)

        return self.build_summary(
            request=request,
            decisions=decisions,
            waiting_results=waiting_results,
            released_slots=list(released_slots.values()),
        )

    # ======================================
    # PUBLIC TRANSACTION ENTRY POINT
    # ======================================

    @traceable(
        name="decision_service.execute",
        run_type="chain",
        tags=["decision-agent", "transaction"]
    )
    def execute(
        self,
        request: BatchDecisionInput
    ) -> BatchDecisionResult:

        # Stage 1: PostgreSQL transaction.

        try:
            with SessionLocal.begin() as session:
                result = self.execute_batch(
                    session,
                    request
                )

        except Exception:
            logger.exception(
                "Batch scheduling failed; transaction rolled back"
            )
            raise

        # Stage 2: MongoDB audit persistence.
        # PostgreSQL has already committed.

        try:
            if self.logging_service is None:
                self.logging_service = (
                    DecisionLoggingService()
                )

            audit = self.logging_service.persist_batch(
                result
            )

            result.errors.extend(audit.errors)

        except Exception as exc:
            logger.exception(
                "Schedule committed, but audit persistence failed"
            )

            result.errors.append(
                "Schedule committed; audit persistence failed: "
                f"{type(exc).__name__}"
            )

        return result