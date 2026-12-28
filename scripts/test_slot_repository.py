from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo

from app.database.postgres import SessionLocal

from app.repositories.technician_repository import TechnicianRepository

from app.repositories.slot_repository import SlotRepository


def main():

    tomorrow = datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)

    with SessionLocal() as session:

        technician_repo = TechnicianRepository(session)

        slot_repo = SlotRepository(session)

        print("\n" + "=" * 60)
        print("TECHNICIANS")
        print("=" * 60)

        technicians = technician_repo.get_active()

        for technician in technicians:

            print(technician.id, technician.name, technician.specialization)

        assert len(technicians) == 3

        print("\n[PASS] Active technicians")

        print("\n" + "=" * 60)
        print("SPECIALIZATION MATCHING")
        print("=" * 60)

        appliances = ["AC", "Refrigerator", "Washing Machine", "Microwave"]

        for appliance in appliances:

            eligible = technician_repo.get_eligible(appliance)

            print(appliance, "->", [tech.name for tech in eligible])

            assert len(eligible) == 2

        print("\n[PASS] Specialization matching")

        print("\n" + "=" * 60)
        print("SLOT AVAILABILITY")
        print("=" * 60)

        slots = slot_repo.get_by_date(tomorrow)

        occupied = [slot for slot in slots if slot_repo.is_occupied(slot.id)]

        available = [slot for slot in slots if slot_repo.is_available(slot.id)]

        unavailable = [slot for slot in slots if not slot.is_available]

        print("Date:", tomorrow)
        print("Total slots:", len(slots))
        print("Occupied slots:", len(occupied))
        print("Available slots:", len(available))
        print("Unavailable working slots:", len(unavailable))

        assert len(slots) == 27
        assert len(occupied) == 10
        assert len(available) == 9
        assert len(unavailable) == 8

        print("\n[PASS] Slot availability")

        print("\n" + "=" * 60)
        print("AVAILABLE AC SLOTS")
        print("=" * 60)

        ac_slots = slot_repo.get_available_slots(slot_date=tomorrow, appliance="AC")

        for slot in ac_slots:

            print(slot.start_time, slot.technician.name)

            assert slot_repo.is_available(slot.id)

            assert technician_repo.matches_specialization(slot.technician, "AC")

        assert ac_slots

        print("\n[PASS] Eligible available slots")

        print("\n" + "=" * 60)
        print("EXACT SLOT SEARCH")
        print("=" * 60)

        exact_slot = slot_repo.find_exact_slot(
            slot_date=tomorrow, appliance="AC", preferred_time=time(15, 0)
        )

        assert exact_slot is not None

        print(slot_repo.to_option(exact_slot).model_dump_json(indent=2))

        assert exact_slot.start_time == time(15, 0)

        print("\n[PASS] Exact slot search")

        print("\n" + "=" * 60)
        print("UNAVAILABLE SLOT SEARCH")
        print("=" * 60)

        unavailable_slot = slot_repo.find_exact_slot(
            slot_date=tomorrow, appliance="AC", preferred_time=time(12, 0)
        )

        assert unavailable_slot is None

        print("[PASS] Unavailable slot rejected")

        print("\n" + "=" * 60)
        print("ALTERNATIVE SLOT SEARCH")
        print("=" * 60)

        alternatives = slot_repo.find_alternatives(
            slot_date=tomorrow,
            appliance="Washing Machine",
            preferred_time=time(14, 0),
            limit=3,
        )

        for slot in alternatives:

            print(slot.start_time, slot.technician.name)

            assert slot_repo.is_available(slot.id)

        assert len(alternatives) == 3

        assert len({slot.start_time for slot in alternatives}) == len(alternatives)

        print("\n[PASS] Alternative slot selection")

        print("\n" + "=" * 60)
        print("ALL SLOT REPOSITORY TESTS PASSED")


if __name__ == "__main__":

    main()
