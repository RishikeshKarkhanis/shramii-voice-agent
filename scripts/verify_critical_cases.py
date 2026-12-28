import argparse
import sys

from datetime import time

from sqlalchemy import select

from app.agents.decision_agent import DecisionAgent

from app.database.postgres import SessionLocal

from app.database.models import Customer, Visit, FinalSchedule, TechnicianSlot

from app.schemas.decision import DecisionInput, DecisionIntent, DecisionAction

from app.repositories.log_repository import LogRepository

from app.services.schedule_service import ScheduleService

passed = 0
failed = 0


def check(name, condition):

    global passed, failed

    if condition:

        passed += 1
        print(f"[PASS] {name}")

    else:

        failed += 1
        print(f"[FAIL] {name}")


def test_occupied_slot(run_id):

    print("\n=== OCCUPIED SLOT VALIDATION ===")

    session = SessionLocal()

    try:

        # Visit 1 is an existing AC appointment.

        visit = session.get(Visit, 1)

        if visit is None:

            raise RuntimeError("Visit 1 not found")

        # Inspect all working slots at 10 AM.

        requested_time = time(10, 0)

        slots = session.scalars(
            select(TechnicianSlot).where(
                TechnicianSlot.slot_date == visit.visit_date,
                TechnicianSlot.start_time == requested_time,
                TechnicianSlot.is_available.is_(True),
            )
        ).all()

        eligible_slots = [
            slot
            for slot in slots
            if (
                "ac" in slot.technician.specialization.lower()
                or "general" in slot.technician.specialization.lower()
            )
        ]

        if not eligible_slots:

            raise RuntimeError("No eligible working slots found at 10 AM")

        occupied_slot_ids = set(
            session.scalars(
                select(FinalSchedule.slot_id).where(FinalSchedule.status == "active")
            ).all()
        )

        all_occupied = all(slot.id in occupied_slot_ids for slot in eligible_slots)

        check("Requested time contains eligible working slots", bool(eligible_slots))

        check("All eligible slots are genuinely occupied", all_occupied)

        if not all_occupied:

            raise RuntimeError("Occupied-slot test precondition not satisfied")

        original = session.scalar(
            select(FinalSchedule).where(
                FinalSchedule.visit_id == visit.id, FinalSchedule.status == "active"
            )
        )

        if original is None:

            raise RuntimeError("Original allocation not found")

        original_slot_id = original.slot_id

        request = DecisionInput(
            run_id=f"{run_id}-OCCUPIED-TEST",
            visit_id=visit.id,
            customer_id=visit.customer_id,
            intent=DecisionIntent.RESCHEDULE,
            appliance=visit.appliance,
            problem=visit.problem,
            preferred_time=requested_time,
        )

        agent = DecisionAgent(session)

        result = agent.process(request)

        print(f"Requested time: {requested_time}")
        print(f"Decision: {result.action}")
        print(f"Reason: {result.reason}")

        check(
            "Decision Agent offers alternative slots",
            result.action == DecisionAction.OFFER_ALTERNATIVES,
        )

        check("At least one alternative is available", bool(result.alternatives))

        check(
            "Alternatives exclude occupied slots",
            all(
                option.slot_id not in occupied_slot_ids
                for option in result.alternatives
            ),
        )

        check(
            "Alternatives exclude requested occupied time",
            all(option.start_time != requested_time for option in result.alternatives),
        )

        session.flush()

        current = session.scalar(
            select(FinalSchedule).where(
                FinalSchedule.visit_id == visit.id, FinalSchedule.status == "active"
            )
        )

        check(
            "Original booking retained",
            current is not None and current.slot_id == original_slot_id,
        )

        check("No original slot released prematurely", result.released_slot is None)

        print("\nAvailable alternatives:")

        for option in result.alternatives:

            print(f"  {option.start_time} - " f"{option.technician_name}")

    finally:

        session.rollback()
        session.close()

        print("\nTest transaction rolled back.")


def test_safety_handoff(run_id):

    print("\n=== URGENT SAFETY VALIDATION ===")

    logs = LogRepository().get_run_logs(run_id)

    handoff = next(
        (item for item in logs["human_handoffs"] if item["visit_id"] == 6), None
    )

    check("Urgent handoff persisted in MongoDB", handoff is not None)

    if handoff is None:
        return

    check("Correct urgent safety category", handoff["category"] == "urgent_safety")

    check("Urgent handoff has high priority", handoff["priority"] == "high")

    check("Urgent handoff includes a reason", bool(handoff.get("reason")))

    print(f"Reason: {handoff.get('reason')}")


def test_customer_opt_out():

    print("\n=== CUSTOMER OPT-OUT VALIDATION ===")

    with SessionLocal() as session:

        visit = session.get(Visit, 8)

        if visit is None:

            raise RuntimeError("Visit 8 not found")

        customer = session.get(Customer, visit.customer_id)

        check(
            "Customer opt-out persisted in PostgreSQL",
            customer is not None and customer.do_not_call is True,
        )

        allocation = session.scalar(
            select(FinalSchedule).where(
                FinalSchedule.visit_id == visit.id, FinalSchedule.status == "active"
            )
        )

        check("Opt-out does not cancel existing appointment", allocation is not None)


def test_schedule_integrity():

    print("\n=== SCHEDULE INTEGRITY ===")

    service = ScheduleService()

    schedule = service.get_grouped_schedule(service.get_tomorrow_date())

    occupied_slots = []

    visit_ids = []

    for technician in schedule["technicians"]:

        for appointment in technician["appointments"]:

            occupied_slots.append(
                (technician["technician_id"], appointment["start_time"])
            )

            visit_ids.append(appointment["visit_id"])

    check(
        "No technician double bookings", len(occupied_slots) == len(set(occupied_slots))
    )

    check("No duplicate visit allocations", len(visit_ids) == len(set(visit_ids)))

    check(
        "Final schedule contains 11 appointments", schedule["total_appointments"] == 11
    )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--run-id", required=True)

    args = parser.parse_args()

    print("=" * 60)
    print("SHRAMII CRITICAL CASE VALIDATION")
    print("=" * 60)

    test_occupied_slot(args.run_id)

    test_safety_handoff(args.run_id)

    test_customer_opt_out()

    test_schedule_integrity()


if __name__ == "__main__":

    try:

        main()

    except Exception as exc:

        failed += 1

        print(f"\n[ERROR] {exc}")

    finally:

        print("\n" + "=" * 60)
        print("CRITICAL CASE VALIDATION SUMMARY")
        print("=" * 60)

        print(f"Passed : {passed}")
        print(f"Failed : {failed}")
        print(f"Total  : {passed + failed}")

        print("=" * 60)

    sys.exit(0 if failed == 0 else 1)
