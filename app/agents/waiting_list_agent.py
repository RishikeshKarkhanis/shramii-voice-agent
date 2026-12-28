from sqlalchemy import select
from sqlalchemy.orm import Session

from langsmith import traceable

from app.database.models import Visit, Customer, WaitingList

from app.repositories.slot_repository import SlotRepository

from app.repositories.schedule_repository import ScheduleRepository

from app.repositories.waiting_list_repository import WaitingListRepository

from app.repositories.technician_repository import TechnicianRepository

from app.services.waiting_list_response_service import WaitingListResponseService

from app.schemas.decision import SlotOption, WaitingListResult, DecisionAction

from app.schemas.waiting_list import WaitingListIntent


class WaitingListAgent:

    def __init__(self, session: Session):

        self.session = session

        self.slot_repo = SlotRepository(session)

        self.schedule_repo = ScheduleRepository(session)

        self.waiting_repo = WaitingListRepository(session)

        self.response_service = WaitingListResponseService()

    # ======================================
    # COMMON RESULT BUILDER
    # ======================================

    def build_result(
        self, run_id, entry, action, reason, response=None, **kwargs
    ) -> WaitingListResult:

        return WaitingListResult(
            run_id=run_id,
            waiting_list_id=entry.id,
            customer_id=entry.customer_id,
            action=action,
            reason=reason,
            raw_response=response,
            **kwargs,
        )

    # ======================================
    # VALIDATE ELIGIBILITY
    # ======================================

    def is_eligible(self, entry, slot) -> bool:

        if entry.status != "waiting":
            return False

        if entry.customer.do_not_call:
            return False

        if entry.preferred_date != slot.slot_date:
            return False

        if entry.preferred_time is not None and entry.preferred_time != slot.start_time:
            return False

        if not slot.is_available:
            return False

        if not slot.technician.is_active:
            return False

        return TechnicianRepository.matches_specialization(
            slot.technician, entry.appliance
        )

    # ======================================
    # CREATE VISIT
    # ======================================

    def create_visit(self, entry, slot) -> Visit:

        visit = Visit(
            customer_id=entry.customer_id,
            appliance=entry.appliance,
            problem=entry.problem,
            visit_date=slot.slot_date,
            preferred_time=slot.start_time,
            status="confirmed",
        )

        self.session.add(visit)

        self.session.flush()

        return visit

    # ======================================
    # ALLOCATE ACCEPTED SLOT
    # ======================================

    def allocate(self, run_id: str, entry, slot, response: str) -> WaitingListResult:

        if not self.slot_repo.is_available(slot.id):
            raise ValueError("Released slot is no longer available")

        if not self.is_eligible(entry, slot):
            raise ValueError("Waiting customer is no longer eligible")

        visit = self.create_visit(entry, slot)

        self.schedule_repo.allocate(
            visit_id=visit.id,
            slot_id=slot.id,
            reason="Released slot accepted by waiting customer",
            run_id=run_id,
        )

        self.waiting_repo.mark_allocated(waiting_list_id=entry.id, visit_id=visit.id)

        return self.build_result(
            run_id=run_id,
            entry=entry,
            action=DecisionAction.WAITLIST_ALLOCATED,
            reason=(
                "Eligible waiting customer accepted " "the released appointment slot"
            ),
            response=response,
            visit_id=visit.id,
            assigned_slot=self.slot_repo.to_option(slot),
        )

    # ======================================
    # PROCESS CUSTOMER RESPONSE
    # ======================================

    @traceable(
        name="waiting_list_agent.process_response",
        run_type="chain",
        tags=["waiting-list", "scheduling"],
    )
    def process_response(
        self, run_id: str, waiting_list_id: int, slot_id: int, response: str | None
    ) -> WaitingListResult:

        entry = self.waiting_repo.get_by_id(waiting_list_id, lock=True)

        if entry is None:
            raise ValueError("Waiting list entry does not exist")

        # Refresh state after acquiring the lock.

        self.session.refresh(entry)

        customer = self.session.scalar(
            select(Customer)
            .where(Customer.id == entry.customer_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        slot = self.slot_repo.get_by_id(slot_id)

        if slot is None:
            raise ValueError("Slot does not exist")

        if not self.is_eligible(entry, slot):
            raise ValueError("Waiting customer is not eligible")

        interpretation = self.response_service.interpret(response)

        # Customer accepted the appointment.

        if interpretation.intent == WaitingListIntent.ACCEPT:

            # If an explicit time appears in the mock
            # response, it must match the offered time.

            normalized = self.response_service.normalize(response)

            for hour in (9, 10):

                if f"{hour} am" in normalized and slot.start_time.hour != hour:
                    return self.build_result(
                        run_id=run_id,
                        entry=entry,
                        action=DecisionAction.WAITLIST_PENDING,
                        reason="Accepted time differs from offered time",
                        response=response,
                    )

            return self.allocate(run_id, entry, slot, response)

        # Customer declined.

        if interpretation.intent == WaitingListIntent.DECLINE:

            self.waiting_repo.mark_declined(entry.id)

            return self.build_result(
                run_id=run_id,
                entry=entry,
                action=DecisionAction.WAITLIST_DECLINED,
                reason=interpretation.reason,
                response=response,
            )

        # Customer opted out.

        if interpretation.intent == WaitingListIntent.OPT_OUT:

            customer.do_not_call = True

            self.waiting_repo.mark_removed(entry.id)

            self.session.flush()

            return self.build_result(
                run_id=run_id,
                entry=entry,
                action=DecisionAction.OPTED_OUT,
                reason=interpretation.reason,
                response=response,
            )

        # No answer or ambiguous response.
        # Retain the waiting list entry.

        return self.build_result(
            run_id=run_id,
            entry=entry,
            action=DecisionAction.WAITLIST_PENDING,
            reason=interpretation.reason,
            response=response,
        )

    # ======================================
    # FILL ONE RELEASED SLOT
    # ======================================

    @traceable(
        name="waiting_list_agent.fill_slot",
        run_type="chain",
        tags=["waiting-list", "allocation"],
    )
    def fill_slot(
        self,
        run_id: str,
        released_slot: SlotOption,
        responses: dict[int, str | None],
        contacted_ids: set[int] | None = None,
    ) -> list[WaitingListResult]:

        if contacted_ids is None:
            contacted_ids = set()

        results = []

        if not self.slot_repo.is_available(released_slot.slot_id):
            return results

        slot = self.slot_repo.get_by_id(released_slot.slot_id)

        if slot is None:
            return results

        eligible = self.waiting_repo.get_eligible_for_slot(slot)

        for entry in eligible:

            if entry.id in contacted_ids:
                continue

            if not self.slot_repo.is_available(slot.id):
                break

            contacted_ids.add(entry.id)

            response = responses.get(entry.id)

            result = self.process_response(
                run_id=run_id,
                waiting_list_id=entry.id,
                slot_id=slot.id,
                response=response,
            )

            results.append(result)

            if result.action == DecisionAction.WAITLIST_ALLOCATED:
                break

        return results

    # ======================================
    # FILL MULTIPLE RELEASED SLOTS
    # ======================================

    @traceable(
        name="waiting_list_agent.fill_released_slots",
        run_type="chain",
        tags=["waiting-list", "batch"],
    )
    def fill_released_slots(
        self,
        run_id: str,
        released_slots: list[SlotOption],
        responses: dict[int, str | None],
    ) -> list[WaitingListResult]:

        results = []

        contacted_ids = set()

        unique_slots = {slot.slot_id: slot for slot in released_slots}

        ordered_slots = sorted(
            unique_slots.values(),
            key=lambda slot: (slot.slot_date, slot.start_time, slot.technician_id),
        )

        for slot in ordered_slots:

            slot_results = self.fill_slot(
                run_id=run_id,
                released_slot=slot,
                responses=responses,
                contacted_ids=contacted_ids,
            )

            results.extend(slot_results)

        return results
