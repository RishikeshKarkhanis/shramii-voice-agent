from sqlalchemy import select
from sqlalchemy.orm import Session

from langsmith import traceable

from app.database.models import Visit, Customer

from app.repositories.slot_repository import SlotRepository

from app.repositories.schedule_repository import ScheduleRepository

from app.schemas.decision import (
    DecisionInput,
    DecisionResult,
    DecisionIntent,
    DecisionAction,
)


from app.schemas.alternative import AlternativeIntent, AlternativeResult
from app.schemas.handoff import HandoffCategory

from app.prompts.decision_prompt import (
    CONFIRMED_MESSAGE,
    CANCELLED_MESSAGE,
    RESCHEDULED_MESSAGE,
    PENDING_MESSAGE,
    OPT_OUT_MESSAGE,
    SLOT_UNAVAILABLE_MESSAGE,
    NO_ALTERNATIVE_MESSAGE,
    HANDOFF_MESSAGE,
)


class DecisionAgent:

    def __init__(self, session: Session):

        self.session = session

        self.slot_repo = SlotRepository(session)

        self.schedule_repo = ScheduleRepository(session)

    def get_booking(self, request: DecisionInput):

        visit = self.session.scalar(
            select(Visit)
            .where(Visit.id == request.visit_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        if visit is None:

            raise ValueError(f"Visit {request.visit_id} does not exist")

        if visit.customer_id != request.customer_id:

            raise ValueError("Customer and visit mismatch")

        if visit.status == "cancelled":

            raise ValueError("Visit has already been cancelled")

        allocation = self.schedule_repo.get_active_allocation(visit.id, lock=True)

        if allocation is None:

            raise ValueError("Visit has no active allocation")

        return visit, allocation

    def update_details(self, visit: Visit, request: DecisionInput):

        if request.problem:

            visit.problem = request.problem

        if request.landmark:

            visit.customer.landmark = request.landmark

        self.session.flush()

    def build_result(
        self,
        request: DecisionInput,
        action: DecisionAction,
        reason: str,
        message: str,
        **kwargs,
    ) -> DecisionResult:

        return DecisionResult(
            run_id=request.run_id,
            visit_id=request.visit_id,
            customer_id=request.customer_id,
            intent=request.intent,
            action=action,
            reason=reason,
            message=message,
            **kwargs,
        )

    def confirm(self, request, visit, allocation) -> DecisionResult:

        self.update_details(visit, request)

        visit.status = "confirmed"

        visit.preferred_time = allocation.slot.start_time

        self.session.flush()

        slot = self.slot_repo.to_option(allocation.slot)

        return self.build_result(
            request=request,
            action=DecisionAction.CONFIRMED,
            reason=("Customer confirmed the existing appointment"),
            message=CONFIRMED_MESSAGE,
            original_slot=slot,
            assigned_slot=slot,
        )

    def cancel(self, request, visit, allocation) -> DecisionResult:

        original_slot = self.slot_repo.to_option(allocation.slot)

        self.schedule_repo.release(
            visit_id=visit.id,
            reason="Customer cancelled appointment",
            run_id=request.run_id,
        )

        visit.status = "cancelled"

        self.session.flush()

        return self.build_result(
            request=request,
            action=DecisionAction.CANCELLED,
            reason=(
                "Customer cancelled the appointment " "and released the technician slot"
            ),
            message=CANCELLED_MESSAGE,
            original_slot=original_slot,
            released_slot=original_slot,
        )

    def reschedule(self, request, visit, allocation) -> DecisionResult:

        original_slot = self.slot_repo.to_option(allocation.slot)

        if request.preferred_time is None:

            return self.handoff(
                request=request,
                visit=visit,
                allocation=allocation,
                category=HandoffCategory.AMBIGUOUS_RESPONSE,
                reason="Preferred appointment time is unclear",
            )

        # Customer requested their existing appointment time.

        if request.preferred_time == allocation.slot.start_time:

            return self.confirm(request, visit, allocation)

        new_slot = self.slot_repo.find_exact_slot(
            slot_date=visit.visit_date,
            appliance=visit.appliance,
            preferred_time=request.preferred_time,
        )

        # Requested slot is unavailable.

        if new_slot is None:

            alternatives = self.slot_repo.find_alternatives(
                slot_date=visit.visit_date,
                appliance=visit.appliance,
                preferred_time=request.preferred_time,
                limit=3,
                exclude_slot_ids={allocation.slot_id},
            )

            if not alternatives:

                return self.handoff(
                    request=request,
                    visit=visit,
                    allocation=allocation,
                    category=(HandoffCategory.SCHEDULING_CONFLICT),
                    reason="No suitable alternative slots available",
                    message=NO_ALTERNATIVE_MESSAGE,
                )

            return self.build_result(
                request=request,
                action=DecisionAction.OFFER_ALTERNATIVES,
                reason=("Requested appointment time is occupied " "or unavailable"),
                message=SLOT_UNAVAILABLE_MESSAGE,
                original_slot=original_slot,
                assigned_slot=original_slot,
                alternatives=[self.slot_repo.to_option(slot) for slot in alternatives],
            )

        # Release the old allocation and create the new one.
        # Both operations belong to the same transaction.

        self.schedule_repo.release(
            visit_id=visit.id,
            reason="Original slot released for rescheduling",
            run_id=request.run_id,
        )

        self.schedule_repo.allocate(
            visit_id=visit.id,
            slot_id=new_slot.id,
            reason="Customer requested a new appointment time",
            run_id=request.run_id,
        )

        self.update_details(visit, request)

        visit.status = "rescheduled"

        visit.preferred_time = new_slot.start_time

        self.session.flush()

        return self.build_result(
            request=request,
            action=DecisionAction.RESCHEDULED,
            reason=(
                f"Appointment moved from "
                f"{original_slot.start_time:%H:%M} "
                f"to {new_slot.start_time:%H:%M}"
            ),
            message=RESCHEDULED_MESSAGE,
            original_slot=original_slot,
            assigned_slot=self.slot_repo.to_option(new_slot),
            released_slot=original_slot,
        )

    def mark_pending(self, request, visit, allocation) -> DecisionResult:

        visit.status = "pending"

        self.session.flush()

        slot = self.slot_repo.to_option(allocation.slot)

        return self.build_result(
            request=request,
            action=DecisionAction.PENDING,
            reason=("Customer did not answer; " "existing appointment retained"),
            message=PENDING_MESSAGE,
            original_slot=slot,
            assigned_slot=slot,
        )

    def opt_out(self, request, visit, allocation) -> DecisionResult:

        customer = self.session.scalar(
            select(Customer).where(Customer.id == visit.customer_id).with_for_update()
        )

        customer.do_not_call = True

        self.session.flush()

        slot = self.slot_repo.to_option(allocation.slot)

        return self.build_result(
            request=request,
            action=DecisionAction.OPTED_OUT,
            reason=(
                "Customer opted out of automated calls; "
                "existing appointment retained"
            ),
            message=OPT_OUT_MESSAGE,
            original_slot=slot,
            assigned_slot=slot,
            do_not_call=True,
        )

    def handoff(
        self,
        request,
        visit,
        allocation,
        category: HandoffCategory,
        reason: str,
        message: str = HANDOFF_MESSAGE,
    ) -> DecisionResult:

        self.update_details(visit, request)

        visit.status = "human_handoff"

        if request.do_not_call:

            visit.customer.do_not_call = True

        self.session.flush()

        slot = self.slot_repo.to_option(allocation.slot)

        return self.build_result(
            request=request,
            action=DecisionAction.HUMAN_HANDOFF,
            reason=reason,
            message=message,
            original_slot=slot,
            assigned_slot=slot,
            human_handoff=True,
            handoff_category=category,
            handoff_reason=reason,
            urgent=request.urgent,
            do_not_call=visit.customer.do_not_call,
        )

    @traceable(
        name="decision_agent.process",
        run_type="chain",
        tags=["decision-agent", "scheduling"],
    )
    def process(self, request: DecisionInput) -> DecisionResult:

        visit, allocation = self.get_booking(request)

        # Priority 1: Safety concerns.

        if request.urgent:

            return self.handoff(
                request=request,
                visit=visit,
                allocation=allocation,
                category=HandoffCategory.URGENT_SAFETY,
                reason=(request.urgency_reason or "Customer reported a safety hazard"),
            )

        # Priority 2: Customer opt-out.

        if request.do_not_call or request.intent == DecisionIntent.OPT_OUT:

            return self.opt_out(request, visit, allocation)

        # Priority 3: Human escalation.

        if request.human_handoff or request.intent == DecisionIntent.HUMAN_HANDOFF:

            return self.handoff(
                request=request,
                visit=visit,
                allocation=allocation,
                category=(
                    request.handoff_category or HandoffCategory.AMBIGUOUS_RESPONSE
                ),
                reason=(
                    request.handoff_reason or "Customer request requires human review"
                ),
            )

        # Priority 4: Cancellation.

        if request.intent == DecisionIntent.CANCEL:

            return self.cancel(request, visit, allocation)

        # Priority 5: No answer.

        if request.intent == DecisionIntent.NO_ANSWER:

            return self.mark_pending(request, visit, allocation)

        # Priority 6: Rescheduling.

        if request.intent == DecisionIntent.RESCHEDULE:

            return self.reschedule(request, visit, allocation)

        # Priority 7: Confirmation.

        if request.intent == DecisionIntent.CONFIRM:

            # A customer may initially press 1 but later
            # request a different appointment time.

            if (
                request.preferred_time is not None
                and request.preferred_time != allocation.slot.start_time
            ):

                return self.reschedule(request, visit, allocation)

            return self.confirm(request, visit, allocation)

        # Priority 8: Unknown intent.

        return self.handoff(
            request=request,
            visit=visit,
            allocation=allocation,
            category=HandoffCategory.AMBIGUOUS_RESPONSE,
            reason="Customer intent could not be determined",
        )

    @traceable(
        name="decision_agent.resolve_alternative",
        run_type="chain",
        tags=["decision-agent", "alternative-slot"],
    )
    def resolve_alternative(
        self,
        request: DecisionInput,
        previous_result: DecisionResult,
        selection: AlternativeResult,
    ) -> DecisionResult:

        if previous_result.action != (DecisionAction.OFFER_ALTERNATIVES):

            raise ValueError("No pending alternative slot offer")

        if (
            previous_result.run_id != request.run_id
            or previous_result.visit_id != request.visit_id
            or previous_result.customer_id != request.customer_id
        ):

            raise ValueError("Alternative offer does not match request")

        visit, allocation = self.get_booking(request)

        # Ensure the original booking has not changed
        # since the alternatives were offered.

        if (
            previous_result.original_slot is None
            or allocation.slot_id != previous_result.original_slot.slot_id
        ):

            return self.handoff(
                request,
                visit,
                allocation,
                category=HandoffCategory.SCHEDULING_CONFLICT,
                reason="Original booking changed after slot offer",
            )

        # Handle technical failures.

        if selection.error:

            return self.handoff(
                request,
                visit,
                allocation,
                category=HandoffCategory.SYSTEM_FAILURE,
                reason=selection.reason,
            )

        # Handle urgent safety concerns.

        if selection.intent == AlternativeIntent.URGENT:

            updated_request = request.model_copy(
                update={"urgent": True, "urgency_reason": selection.reason}
            )

            return self.handoff(
                updated_request,
                visit,
                allocation,
                category=HandoffCategory.URGENT_SAFETY,
                reason=selection.reason,
            )

        # Handle explicit cancellation.

        if selection.intent == AlternativeIntent.CANCEL:

            updated_request = request.model_copy(
                update={"intent": DecisionIntent.CANCEL}
            )

            return self.cancel(updated_request, visit, allocation)

        # Handle opt-out.

        if selection.intent == AlternativeIntent.OPT_OUT:

            updated_request = request.model_copy(
                update={"intent": DecisionIntent.OPT_OUT, "do_not_call": True}
            )

            return self.opt_out(updated_request, visit, allocation)

        # Handle rejected alternatives.

        if selection.intent == AlternativeIntent.DECLINE:

            return self.handoff(
                request,
                visit,
                allocation,
                category=HandoffCategory.SCHEDULING_CONFLICT,
                reason="Customer declined all offered alternatives",
            )

        # Handle unclear responses.

        if selection.intent == AlternativeIntent.AMBIGUOUS:

            return previous_result.model_copy(
                update={
                    "message": (
                        "Please select one of the " "offered appointment times."
                    ),
                    "reason": selection.reason,
                }
            )

        # Validate accepted slot.

        selected = selection.selected_slot

        offered_slots = {slot.slot_id: slot for slot in previous_result.alternatives}

        if selected is None or selected.slot_id not in offered_slots:

            return self.handoff(
                request,
                visit,
                allocation,
                category=HandoffCategory.SCHEDULING_CONFLICT,
                reason="Customer selected an invalid alternative",
            )

        # Use the original offered slot information.

        selected = offered_slots[selected.slot_id]

        # Recheck current availability.

        available_slot = self.slot_repo.find_exact_slot(
            slot_date=visit.visit_date,
            appliance=visit.appliance,
            preferred_time=selected.start_time,
        )

        if available_slot is None:

            return self.handoff(
                request,
                visit,
                allocation,
                category=HandoffCategory.SCHEDULING_CONFLICT,
                reason="Accepted appointment time is no longer available",
            )

        updated_request = request.model_copy(
            update={
                "intent": DecisionIntent.RESCHEDULE,
                "preferred_time": selected.start_time,
            }
        )

        return self.reschedule(updated_request, visit, allocation)

    def process_alternative_responses(
        self,
        request: DecisionInput,
        result: DecisionResult,
        alternative_service,
    ) -> DecisionResult:
        from app.schemas.alternative import AlternativeInput

        MAX_ATTEMPTS = 2

        if result.action != DecisionAction.OFFER_ALTERNATIVES:
            return result

        for response in request.alternative_responses[:MAX_ATTEMPTS]:
            selection = alternative_service.interpret(
                AlternativeInput(
                    run_id=request.run_id,
                    visit_id=request.visit_id,
                    customer_id=request.customer_id,
                    response=response,
                    alternatives=result.alternatives,
                )
            )

            result = self.resolve_alternative(request, result, selection)

            if result.action != DecisionAction.OFFER_ALTERNATIVES:
                return result

        visit, allocation = self.get_booking(request)

        return self.handoff(
            request,
            visit,
            allocation,
            category=HandoffCategory.SCHEDULING_CONFLICT,
            reason=(
                "No alternative appointment was accepted " "within the allowed attempts"
            ),
        )
