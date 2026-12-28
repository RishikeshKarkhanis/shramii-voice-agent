from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo

from app.database.postgres import SessionLocal

from app.repositories.schedule_repository import ScheduleRepository

from app.repositories.waiting_list_repository import WaitingListRepository

from app.repositories.slot_repository import SlotRepository


def main():

    tomorrow = datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)

    with SessionLocal() as session:

        schedule_repo = ScheduleRepository(session)

        waiting_repo = WaitingListRepository(session)

        slot_repo = SlotRepository(session)

        try:

            # ======================================
            # TEST 1: DAILY SCHEDULE
            # ======================================

            schedule = schedule_repo.get_daily_schedule(tomorrow)

            assert len(schedule) == 10

            print("\nDAILY SCHEDULE")

            for allocation in schedule:

                print(
                    allocation.slot.technician.name,
                    allocation.slot.start_time,
                    allocation.visit.customer.name,
                    allocation.visit.appliance,
                )

            print("[PASS] Daily schedule")

            # ======================================
            # TEST 2: ACTIVE ALLOCATION
            # ======================================

            original = schedule_repo.get_active_allocation(1)

            assert original is not None

            original_slot_id = original.slot_id

            print("\nOriginal slot:", original_slot_id)

            print("[PASS] Active allocation")

            # ======================================
            # TEST 3: WAITING LIST FIFO
            # ======================================

            waiting = waiting_repo.get_waiting(tomorrow)

            assert len(waiting) == 4

            print("\nWAITING LIST")

            for entry in waiting:

                print(
                    entry.id, entry.customer.name, entry.appliance, entry.preferred_time
                )

            print("[PASS] Waiting list retrieval")

            # ======================================
            # TEST 4: RELEASE SLOT
            # ======================================

            released = schedule_repo.release(
                visit_id=1, reason="Temporary cancellation test", run_id="SCHEDULE-TEST"
            )

            assert released.status == "released"

            assert schedule_repo.get_active_allocation(1) is None

            assert slot_repo.is_available(original_slot_id)

            print("[PASS] Slot release")

            # ======================================
            # TEST 5: WAITING LIST MATCHING
            # ======================================

            released_slot = slot_repo.get_by_id(original_slot_id)

            eligible = waiting_repo.get_eligible_for_slot(released_slot)

            assert eligible

            assert eligible[0].id == 2

            print("\nELIGIBLE WAITING CUSTOMERS")

            for entry in eligible:

                print(entry.customer.name, entry.appliance)

            print("[PASS] Waiting list matching")

            # ======================================
            # TEST 6: REALLOCATION
            # ======================================

            new_slot = slot_repo.find_exact_slot(
                slot_date=tomorrow, appliance="AC", preferred_time=time(15, 0)
            )

            assert new_slot is not None

            allocation = schedule_repo.allocate(
                visit_id=1,
                slot_id=new_slot.id,
                reason="Temporary rescheduling test",
                run_id="SCHEDULE-TEST",
            )

            assert allocation.status == "active"

            assert allocation.slot_id != original_slot_id

            assert not slot_repo.is_available(new_slot.id)

            print("[PASS] Slot reallocation")

            # ======================================
            # TEST 7: ALLOCATION HISTORY
            # ======================================

            history = schedule_repo.get_visit_history(1)

            assert len(history) == 2

            assert history[0].status == "released"

            assert history[1].status == "active"

            print("[PASS] Allocation history")

            # ======================================
            # TEST 8: DOUBLE BOOKING PREVENTION
            # ======================================

            try:

                with session.begin_nested():

                    schedule_repo.allocate(
                        visit_id=1,
                        slot_id=original_slot_id,
                        reason="Duplicate allocation test",
                        run_id="SCHEDULE-TEST",
                    )

            except ValueError as exc:

                print("Rejected:", exc)

            else:

                raise AssertionError("Duplicate allocation was accepted")

            print("[PASS] Duplicate allocation rejected")

            # ======================================
            # TEST 9: WAITING LIST STATUS
            # ======================================

            declined = waiting_repo.mark_declined(1)

            assert declined.status == "declined"

            removed = waiting_repo.mark_removed(3)

            assert removed.status == "removed"

            remaining = waiting_repo.get_waiting(tomorrow)

            assert len(remaining) == 2

            print("[PASS] Waiting list status updates")

            print("\nALL 9 REPOSITORY TESTS PASSED")

        finally:

            # Never permanently modify the mock dataset.

            session.rollback()

            print("All temporary changes rolled back.")


if __name__ == "__main__":

    main()
