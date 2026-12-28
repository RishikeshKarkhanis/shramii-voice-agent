from datetime import date, time

from sqlalchemy import select, exists
from sqlalchemy.orm import Session, joinedload

from app.database.models import Technician, TechnicianSlot, FinalSchedule

from app.repositories.technician_repository import TechnicianRepository

from app.schemas.decision import SlotOption


class SlotRepository:

    def __init__(self, session: Session):

        self.session = session

        self.technician_repository = TechnicianRepository(session)

    # ======================================
    # GET SLOT BY ID
    # ======================================

    def get_by_id(self, slot_id: int) -> TechnicianSlot | None:

        statement = (
            select(TechnicianSlot)
            .options(joinedload(TechnicianSlot.technician))
            .where(TechnicianSlot.id == slot_id)
        )

        return self.session.scalar(statement)

    # ======================================
    # GET ALL SLOTS FOR A DATE
    # ======================================

    def get_by_date(self, slot_date: date) -> list[TechnicianSlot]:

        statement = (
            select(TechnicianSlot)
            .options(joinedload(TechnicianSlot.technician))
            .where(TechnicianSlot.slot_date == slot_date)
            .order_by(TechnicianSlot.start_time, TechnicianSlot.technician_id)
        )

        return list(self.session.scalars(statement).all())

    # ======================================
    # CHECK SLOT OCCUPANCY
    # ======================================

    def is_occupied(self, slot_id: int) -> bool:

        statement = select(
            exists().where(
                FinalSchedule.slot_id == slot_id, FinalSchedule.status == "active"
            )
        )

        return bool(self.session.scalar(statement))

    # ======================================
    # CHECK COMPLETE SLOT AVAILABILITY
    # ======================================

    def is_available(self, slot_id: int) -> bool:

        slot = self.get_by_id(slot_id)

        if slot is None:
            return False

        if not slot.is_available:
            return False

        if not slot.technician.is_active:
            return False

        return not self.is_occupied(slot_id)

    # ======================================
    # FIND ELIGIBLE AVAILABLE SLOTS
    # ======================================

    def get_available_slots(
        self, slot_date: date, appliance: str, preferred_time: time | None = None
    ) -> list[TechnicianSlot]:

        technicians = self.technician_repository.get_eligible(appliance)

        if not technicians:
            return []

        technician_ids = [technician.id for technician in technicians]

        occupied = exists().where(
            FinalSchedule.slot_id == TechnicianSlot.id, FinalSchedule.status == "active"
        )

        statement = (
            select(TechnicianSlot)
            .join(TechnicianSlot.technician)
            .options(joinedload(TechnicianSlot.technician))
            .where(
                TechnicianSlot.slot_date == slot_date,
                TechnicianSlot.technician_id.in_(technician_ids),
                TechnicianSlot.is_available.is_(True),
                Technician.is_active.is_(True),
                ~occupied,
            )
        )

        if preferred_time is not None:

            statement = statement.where(TechnicianSlot.start_time == preferred_time)

        slots = list(self.session.scalars(statement).all())

        technician_priority = {
            technician.id: index for index, technician in enumerate(technicians)
        }

        return sorted(
            slots,
            key=lambda slot: (
                slot.start_time,
                technician_priority[slot.technician_id],
                slot.id,
            ),
        )

    # ======================================
    # FIND EXACT REQUESTED SLOT
    # ======================================

    def find_exact_slot(
        self, slot_date: date, appliance: str, preferred_time: time
    ) -> TechnicianSlot | None:

        slots = self.get_available_slots(
            slot_date=slot_date, appliance=appliance, preferred_time=preferred_time
        )

        return slots[0] if slots else None

    # ======================================
    # FIND ALTERNATIVE SLOTS
    # ======================================

    def find_alternatives(
        self,
        slot_date: date,
        appliance: str,
        preferred_time: time,
        limit: int = 3,
        exclude_slot_ids: set[int] | None = None,
    ) -> list[TechnicianSlot]:

        excluded = exclude_slot_ids or set()

        slots = self.get_available_slots(slot_date=slot_date, appliance=appliance)

        slots = [slot for slot in slots if slot.id not in excluded]

        requested_minutes = self.to_minutes(preferred_time)

        # Sort by proximity to the requested time.
        # Python's stable sort preserves technician priority
        # for slots with identical start times.

        slots.sort(
            key=lambda slot: (
                abs(self.to_minutes(slot.start_time) - requested_minutes),
                slot.start_time,
            )
        )

        # Return distinct appointment times.

        alternatives = []
        seen_times = set()

        for slot in slots:

            if slot.start_time in seen_times:
                continue

            alternatives.append(slot)
            seen_times.add(slot.start_time)

            if len(alternatives) >= limit:
                break

        return alternatives

    # ======================================
    # HELPER METHODS
    # ======================================

    @staticmethod
    def to_minutes(value: time) -> int:

        return value.hour * 60 + value.minute

    @staticmethod
    def to_option(slot: TechnicianSlot) -> SlotOption:

        return SlotOption(
            slot_id=slot.id,
            technician_id=slot.technician_id,
            technician_name=slot.technician.name,
            specialization=slot.technician.specialization,
            slot_date=slot.slot_date,
            start_time=slot.start_time,
            end_time=slot.end_time,
        )
