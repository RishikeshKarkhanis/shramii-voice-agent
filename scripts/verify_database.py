from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo

from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from app.database.postgres import SessionLocal

from app.database.models import (
    Customer,
    Technician,
    TechnicianSlot,
    Visit,
    WaitingList,
    CallResponse,
    FinalSchedule,
)

# ==========================================
# 1. VERIFY DATASET COUNTS
# ==========================================


def verify_counts(session):

    expected = {
        Customer: 14,
        Technician: 3,
        TechnicianSlot: 27,
        Visit: 10,
        WaitingList: 4,
        CallResponse: 0,
        FinalSchedule: 10,
    }

    for model, expected_count in expected.items():

        actual = session.scalar(select(func.count()).select_from(model))

        assert actual == expected_count, (
            f"{model.__tablename__}: " f"Expected {expected_count}, got {actual}"
        )

        print(f"[PASS] {model.__tablename__}: {actual}")


# ==========================================
# 2. VERIFY INITIAL SCHEDULE
# ==========================================


def verify_schedule(session):

    tomorrow = datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)

    allocations = session.scalars(
        select(FinalSchedule).where(FinalSchedule.status == "active")
    ).all()

    assert len(allocations) == 10

    occupied_slots = set()
    allocated_visits = set()

    for allocation in allocations:

        assert allocation.slot.is_available
        assert allocation.slot.technician.is_active

        assert allocation.slot.slot_date == tomorrow
        assert allocation.visit.visit_date == tomorrow

        assert allocation.slot_id not in occupied_slots
        assert allocation.visit_id not in allocated_visits

        occupied_slots.add(allocation.slot_id)
        allocated_visits.add(allocation.visit_id)

        specialization = allocation.slot.technician.specialization

        supported = [value.strip().lower() for value in specialization.split(",")]

        assert "general" in supported or allocation.visit.appliance.lower() in supported

    print("[PASS] All initial allocations are valid")


# ==========================================
# CONSTRAINT TEST HELPER
# ==========================================


def expect_constraint_failure(session, record, expected_constraint, test_name):

    try:

        with session.begin_nested():

            session.add(record)
            session.flush()

    except IntegrityError as error:

        actual_constraint = getattr(
            getattr(error.orig, "diag", None), "constraint_name", None
        )

        assert actual_constraint == expected_constraint, (
            f"Expected {expected_constraint}, " f"got {actual_constraint}"
        )

        print(f"[PASS] {test_name}")

    else:

        raise AssertionError(f"[FAIL] {test_name}: Invalid record accepted")


# ==========================================
# 3. DOUBLE-BOOKING PREVENTION
# ==========================================


def verify_double_booking(session):

    existing = session.scalars(
        select(FinalSchedule).where(FinalSchedule.status == "active")
    ).first()

    # Create an unallocated temporary visit.

    temporary_visit = Visit(
        customer_id=existing.visit.customer_id,
        appliance=existing.visit.appliance,
        visit_date=existing.visit.visit_date,
        status="booked",
    )

    session.add(temporary_visit)
    session.flush()

    duplicate = FinalSchedule(
        visit_id=temporary_visit.id,
        slot_id=existing.slot_id,
        status="active",
        reason="Double-booking constraint test",
    )

    expect_constraint_failure(
        session, duplicate, "uq_active_slot", "Double-booking prevented"
    )


# ==========================================
# 4. MULTIPLE ALLOCATIONS FOR SAME VISIT
# ==========================================


def verify_duplicate_visit_allocation(session):

    existing = session.scalars(
        select(FinalSchedule).where(FinalSchedule.status == "active")
    ).first()

    occupied_slots = select(FinalSchedule.slot_id).where(
        FinalSchedule.status == "active"
    )

    free_slot = session.scalars(
        select(TechnicianSlot).where(
            TechnicianSlot.is_available.is_(True),
            TechnicianSlot.slot_date == existing.slot.slot_date,
            TechnicianSlot.id.not_in(occupied_slots),
        )
    ).first()

    assert free_slot is not None

    duplicate = FinalSchedule(
        visit_id=existing.visit_id,
        slot_id=free_slot.id,
        status="active",
        reason="Duplicate visit allocation test",
    )

    expect_constraint_failure(
        session, duplicate, "uq_active_visit", "Multiple active allocations prevented"
    )


# ==========================================
# 5. INVALID SLOT DURATION
# ==========================================


def verify_slot_duration(session):

    technician = session.scalars(select(Technician)).first()

    tomorrow = datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)

    invalid_slot = TechnicianSlot(
        technician_id=technician.id,
        slot_date=tomorrow + timedelta(days=1),
        start_time=time(9, 0),
        end_time=time(9, 30),
        is_available=True,
    )

    expect_constraint_failure(
        session, invalid_slot, "chk_slot_duration", "Invalid slot duration rejected"
    )


# ==========================================
# 6. WAITING-LIST FIFO ORDER
# ==========================================


def verify_waiting_list(session):

    entries = session.scalars(
        select(WaitingList)
        .where(WaitingList.status == "waiting")
        .order_by(WaitingList.created_at, WaitingList.id)
    ).all()

    assert len(entries) == 4

    ids = [entry.id for entry in entries]

    assert ids == [1, 2, 3, 4]

    print("[PASS] Waiting-list FIFO order verified")


# ==========================================
# MAIN VERIFICATION
# ==========================================


def verify_database():

    print("=" * 50)
    print("SHRAMII DATABASE VERIFICATION")
    print("=" * 50)

    with SessionLocal() as session:

        try:

            verify_counts(session)

            verify_schedule(session)

            verify_double_booking(session)

            verify_duplicate_visit_allocation(session)

            verify_slot_duration(session)

            verify_waiting_list(session)

            print()
            print("=" * 50)
            print("ALL DATABASE CHECKS PASSED")
            print("=" * 50)

        finally:

            session.rollback()

            print("Temporary database changes rolled back.")


if __name__ == "__main__":

    verify_database()
