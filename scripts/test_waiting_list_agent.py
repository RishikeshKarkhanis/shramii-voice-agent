from uuid import uuid4

from app.database.postgres import SessionLocal

from app.database.models import Visit

from app.agents.decision_agent import DecisionAgent

from app.agents.waiting_list_agent import WaitingListAgent

from app.schemas.decision import DecisionInput, DecisionIntent, DecisionAction


def main():

    run_id = f"WAITLIST-TEST-{uuid4()}"

    with SessionLocal() as session:

        try:

            decision_agent = DecisionAgent(session)

            waiting_agent = WaitingListAgent(session)

            # ======================================
            # CANCEL ORIGINAL APPOINTMENT
            # ======================================

            cancellation = decision_agent.process(
                DecisionInput(
                    run_id=run_id,
                    visit_id=1,
                    customer_id=1,
                    appliance="AC",
                    intent=DecisionIntent.CANCEL,
                )
            )

            assert cancellation.action == (DecisionAction.CANCELLED)

            assert cancellation.released_slot is not None

            released_slot = cancellation.released_slot

            print("\nRELEASED SLOT:")

            print(released_slot.model_dump_json(indent=2))

            # ======================================
            # FILL RELEASED SLOT
            # ======================================

            results = waiting_agent.fill_released_slots(
                run_id=run_id,
                released_slots=[released_slot],
                responses={
                    1: "Yes, 9 AM works for me.",
                    2: "Yes, I can accept the available slot.",
                    3: "Yes, 10 AM works for me.",
                    4: "Yes, I am available.",
                },
            )

            assert len(results) == 1

            result = results[0]

            print("\nWAITING LIST RESULT:")

            print(result.model_dump_json(indent=2))

            # ======================================
            # VERIFY WAITING LIST ALLOCATION
            # ======================================

            assert result.action == (DecisionAction.WAITLIST_ALLOCATED)

            assert result.waiting_list_id == 2

            assert result.customer_id == 12

            assert result.visit_id is not None

            assert result.assigned_slot.slot_id == (released_slot.slot_id)

            print("[PASS] Eligible waiting customer allocated")

            # ======================================
            # VERIFY NEW VISIT
            # ======================================

            new_visit = session.get(Visit, result.visit_id)

            assert new_visit is not None

            assert new_visit.customer_id == 12

            assert new_visit.status == "confirmed"

            assert new_visit.appliance == "AC"

            print("[PASS] New confirmed visit created")

            # ======================================
            # VERIFY WAITING LIST STATUS
            # ======================================

            entry = waiting_agent.waiting_repo.get_by_id(2)

            assert entry.status == "allocated"

            assert entry.allocated_visit_id == new_visit.id

            print("[PASS] Waiting list entry updated")

            # ======================================
            # VERIFY ORIGINAL VISIT
            # ======================================

            original_visit = session.get(Visit, 1)

            assert original_visit.status == "cancelled"

            assert decision_agent.schedule_repo.get_active_allocation(1) is None

            print("[PASS] Original cancellation preserved")

            # ======================================
            # VERIFY SLOT OCCUPANCY
            # ======================================

            assert not waiting_agent.slot_repo.is_available(released_slot.slot_id)

            allocation = waiting_agent.schedule_repo.get_active_allocation(new_visit.id)

            assert allocation is not None

            assert allocation.slot_id == released_slot.slot_id

            print("[PASS] Slot correctly occupied")

            # ======================================
            # PREVENT REPEATED ALLOCATION
            # ======================================

            repeated = waiting_agent.fill_released_slots(
                run_id=run_id,
                released_slots=[released_slot],
                responses={4: "Yes, I am available."},
            )

            assert repeated == []

            print("[PASS] Repeated allocation prevented")

            # ======================================
            # VERIFY DAILY SCHEDULE
            # ======================================

            schedule = waiting_agent.schedule_repo.get_daily_schedule(
                released_slot.slot_date
            )

            assert len(schedule) == 10

            print("[PASS] Daily schedule restored to 10 visits")

            print("\nALL 7 INTEGRATION CHECKS PASSED")

        finally:

            session.rollback()

            print("All temporary database changes rolled back.")


if __name__ == "__main__":
    main()
