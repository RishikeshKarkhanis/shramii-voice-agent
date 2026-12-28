from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database.models import FinalSchedule, TechnicianSlot, Visit

from app.repositories.technician_repository import TechnicianRepository


class ScheduleRepository:

    def __init__(self, session: Session):

        self.session = session

    # ======================================
    # GET ACTIVE ALLOCATION
    # ======================================

    def get_active_allocation(
        self, visit_id: int, lock: bool = False
    ) -> FinalSchedule | None:

        statement = (
            select(FinalSchedule)
            .options(
                joinedload(FinalSchedule.slot).joinedload(TechnicianSlot.technician)
            )
            .where(FinalSchedule.visit_id == visit_id, FinalSchedule.status == "active")
        )

        if lock:

            statement = statement.with_for_update(of=FinalSchedule)

        return self.session.scalar(statement)

    # ======================================
    # GET SLOT ALLOCATION
    # ======================================

    def get_slot_allocation(self, slot_id: int) -> FinalSchedule | None:

        statement = select(FinalSchedule).where(
            FinalSchedule.slot_id == slot_id, FinalSchedule.status == "active"
        )

        return self.session.scalar(statement)

    # ======================================
    # GET VISIT ALLOCATION HISTORY
    # ======================================

    def get_visit_history(self, visit_id: int) -> list[FinalSchedule]:

        statement = (
            select(FinalSchedule)
            .options(
                joinedload(FinalSchedule.slot).joinedload(TechnicianSlot.technician)
            )
            .where(FinalSchedule.visit_id == visit_id)
            .order_by(FinalSchedule.created_at, FinalSchedule.id)
        )

        return list(self.session.scalars(statement).all())

    # ======================================
    # GET DAILY SCHEDULE
    # ======================================

    def get_daily_schedule(self, schedule_date: date) -> list[FinalSchedule]:

        statement = (
            select(FinalSchedule)
            .join(FinalSchedule.slot)
            .options(
                joinedload(FinalSchedule.slot).joinedload(TechnicianSlot.technician),
                joinedload(FinalSchedule.visit).joinedload(Visit.customer),
            )
            .where(
                TechnicianSlot.slot_date == schedule_date,
                FinalSchedule.status == "active",
            )
            .order_by(TechnicianSlot.technician_id, TechnicianSlot.start_time)
        )

        return list(self.session.scalars(statement).all())

    # ======================================
    # RELEASE ACTIVE ALLOCATION
    # ======================================

    def release(self, visit_id: int, reason: str, run_id: str) -> FinalSchedule:

        allocation = self.get_active_allocation(visit_id, lock=True)

        if allocation is None:

            raise ValueError(f"No active allocation for visit {visit_id}")

        allocation.status = "released"

        allocation.reason = reason

        allocation.run_id = run_id

        self.session.flush()

        return allocation

    # ======================================
    # CREATE NEW ALLOCATION
    # ======================================

    def allocate(
        self, visit_id: int, slot_id: int, reason: str, run_id: str
    ) -> FinalSchedule:

        # Lock the visit to serialize competing allocations.

        visit = self.session.scalar(
            select(Visit).where(Visit.id == visit_id).with_for_update()
        )

        if visit is None:

            raise ValueError(f"Visit {visit_id} does not exist")

        if visit.status == "cancelled":

            raise ValueError("Cannot allocate a cancelled visit")

        # Lock the requested slot.

        slot = self.session.scalar(
            select(TechnicianSlot)
            .options(joinedload(TechnicianSlot.technician))
            .where(TechnicianSlot.id == slot_id)
            .with_for_update(of=TechnicianSlot)
            .execution_options(populate_existing=True)
        )

        if slot is None:

            raise ValueError(f"Slot {slot_id} does not exist")

        if slot.slot_date != visit.visit_date:

            raise ValueError("Slot date does not match visit date")

        if not slot.is_available:

            raise ValueError("Requested slot is unavailable")

        if not slot.technician.is_active:

            raise ValueError("Technician is inactive")

        if not TechnicianRepository.matches_specialization(
            slot.technician, visit.appliance
        ):

            raise ValueError("Technician specialization mismatch")

        if self.get_slot_allocation(slot_id):

            raise ValueError(f"Slot {slot_id} is already occupied")

        if self.get_active_allocation(visit_id):

            raise ValueError(f"Visit {visit_id} already has an active allocation")

        allocation = FinalSchedule(
            visit_id=visit_id,
            slot_id=slot_id,
            status="active",
            reason=reason,
            run_id=run_id,
        )

        self.session.add(allocation)

        self.session.flush()

        return allocation
