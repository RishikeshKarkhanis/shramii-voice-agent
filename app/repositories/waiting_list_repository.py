from datetime import date, time

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database.models import WaitingList, Customer, Visit

from app.repositories.technician_repository import TechnicianRepository


class WaitingListRepository:

    def __init__(self, session: Session):

        self.session = session

    # ======================================
    # GET WAITING LIST ENTRY
    # ======================================

    def get_by_id(self, waiting_list_id: int, lock: bool = False) -> WaitingList | None:

        statement = (
            select(WaitingList)
            .options(joinedload(WaitingList.customer))
            .where(WaitingList.id == waiting_list_id)
        )

        if lock:

            statement = statement.with_for_update(of=WaitingList)

        return self.session.scalar(statement)

    # ======================================
    # GET WAITING CUSTOMERS
    # ======================================

    def get_waiting(self, preferred_date: date) -> list[WaitingList]:

        statement = (
            select(WaitingList)
            .join(WaitingList.customer)
            .options(joinedload(WaitingList.customer))
            .where(
                WaitingList.preferred_date == preferred_date,
                WaitingList.status == "waiting",
                Customer.do_not_call.is_(False),
            )
            .order_by(WaitingList.created_at, WaitingList.id)
        )

        return list(self.session.scalars(statement).all())

    # ======================================
    # FIND ELIGIBLE WAITING CUSTOMERS
    # ======================================

    def get_eligible_for_slot(self, slot) -> list[WaitingList]:

        if not slot.is_available:

            return []

        if not slot.technician.is_active:

            return []

        waiting_customers = self.get_waiting(slot.slot_date)

        eligible = []

        for entry in waiting_customers:

            if not TechnicianRepository.matches_specialization(
                slot.technician, entry.appliance
            ):

                continue

            if (
                entry.preferred_time is not None
                and entry.preferred_time != slot.start_time
            ):

                continue

            eligible.append(entry)

        return eligible

    # ======================================
    # MARK CUSTOMER AS ALLOCATED
    # ======================================

    def mark_allocated(self, waiting_list_id: int, visit_id: int) -> WaitingList:

        entry = self.get_by_id(waiting_list_id, lock=True)

        if entry is None:

            raise ValueError("Waiting list entry does not exist")

        if entry.status != "waiting":

            raise ValueError("Customer is no longer waiting")

        visit = self.session.get(Visit, visit_id)

        if visit is None:

            raise ValueError("Allocated visit does not exist")

        if visit.customer_id != entry.customer_id:

            raise ValueError("Visit belongs to a different customer")

        if visit.visit_date != entry.preferred_date:

            raise ValueError("Visit date does not match waiting list")

        if visit.appliance != entry.appliance:

            raise ValueError("Visit appliance does not match waiting list")

        entry.status = "allocated"

        entry.allocated_visit_id = visit_id

        self.session.flush()

        return entry

    # ======================================
    # MARK CUSTOMER AS DECLINED
    # ======================================

    def mark_declined(self, waiting_list_id: int) -> WaitingList:

        entry = self.get_by_id(waiting_list_id, lock=True)

        if entry is None:

            raise ValueError("Waiting list entry does not exist")

        if entry.status != "waiting":

            raise ValueError("Customer is no longer waiting")

        entry.status = "declined"

        self.session.flush()

        return entry

    # ======================================
    # REMOVE CUSTOMER FROM WAITING LIST
    # ======================================

    def mark_removed(self, waiting_list_id: int) -> WaitingList:

        entry = self.get_by_id(waiting_list_id, lock=True)

        if entry is None:

            raise ValueError("Waiting list entry does not exist")

        if entry.status != "waiting":

            raise ValueError("Customer is no longer waiting")

        entry.status = "removed"

        self.session.flush()

        return entry
