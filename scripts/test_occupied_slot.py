from datetime import time, date
import argparse

from app.database.postgres import SessionLocal

from app.repositories.slot_repository import SlotRepository


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--date", required=True)

    args = parser.parse_args()

    schedule_date = date.fromisoformat(args.date)

    with SessionLocal() as session:

        repository = SlotRepository(session)

        # At 9 AM:
        # Rajesh handles an AC appointment.
        # Suresh handles a microwave appointment.
        # Both technicians eligible for AC are occupied.

        requested_time = time(9, 0)

        exact_slot = repository.find_exact_slot(schedule_date, "AC", requested_time)

        assert exact_slot is None, "Occupied slot was incorrectly offered"

        print("[PASS] Occupied 9 AM slot rejected")

        alternatives = repository.find_alternatives(
            schedule_date, "AC", requested_time, limit=3
        )

        assert alternatives, "No alternative slots found"

        print("[PASS] Alternative slots generated")

        for slot in alternatives:

            assert slot.start_time != requested_time

            print(f"Alternative: {slot.start_time}")

        print("\nOCCUPIED SLOT TEST PASSED")


if __name__ == "__main__":

    main()
