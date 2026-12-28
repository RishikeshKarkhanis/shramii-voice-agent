from datetime import time
from uuid import uuid4

from app.database.postgres import SessionLocal

from app.services.decision_service import DecisionService
from app.services.schedule_service import ScheduleService

from app.schemas.decision import (
    DecisionInput,
    DecisionIntent,
    DecisionAction,
    WaitingListInput,
    BatchDecisionInput,
)

from app.schemas.handoff import HandoffCategory


def main():

    run_id = f"BATCH-TEST-{uuid4()}"

    schedule_date = ScheduleService.get_tomorrow_date()

    service = DecisionService()

    def decision(visit_id, appliance, intent, **kwargs):

        return DecisionInput(
            run_id=run_id,
            visit_id=visit_id,
            customer_id=visit_id,
            appliance=appliance,
            intent=intent,
            **kwargs,
        )

    decisions = [
        # Visit 1: Normal confirmation.
        decision(
            1,
            "AC",
            DecisionIntent.CONFIRM,
            preferred_time=time(9, 0),
            problem="AC is not cooling",
            landmark="Near C21 Mall",
        ),
        # Visit 2: No answer.
        decision(2, "Washing Machine", DecisionIntent.NO_ANSWER),
        # Visit 3: Changed intent, cancellation.
        decision(3, "Microwave", DecisionIntent.CANCEL),
        # Visit 4: Ambiguous preferred time.
        decision(
            4,
            "Refrigerator",
            DecisionIntent.HUMAN_HANDOFF,
            human_handoff=True,
            handoff_category=HandoffCategory.AMBIGUOUS_RESPONSE,
            handoff_reason="Customer could not specify a time",
        ),
        # Visit 5: Request unavailable slot.
        # All technicians are unavailable at 12 PM.
        decision(
            5,
            "Washing Machine",
            DecisionIntent.RESCHEDULE,
            preferred_time=time(12, 0),
            alternative_responses=["The first option works for me."],
        ),
        # Visit 6: Urgent safety issue.
        decision(
            6,
            "AC",
            DecisionIntent.HUMAN_HANDOFF,
            urgent=True,
            urgency_reason="Customer reported burning smell",
        ),
        # Visit 7: Unknown repair cost.
        decision(
            7,
            "Microwave",
            DecisionIntent.HUMAN_HANDOFF,
            human_handoff=True,
            handoff_category=HandoffCategory.UNKNOWN_FAQ,
            handoff_reason="Exact repair cost unavailable",
        ),
        # Visit 8: Customer opt-out.
        decision(8, "AC", DecisionIntent.OPT_OUT, do_not_call=True),
        # Visit 9: Normal confirmation.
        decision(
            9, "Washing Machine", DecisionIntent.CONFIRM, preferred_time=time(14, 0)
        ),
        # Visit 10: Normal cancellation.
        decision(10, "Refrigerator", DecisionIntent.CANCEL),
    ]

    waiting_responses = [
        WaitingListInput(
            run_id=run_id, waiting_list_id=1, response="Yes, 9 AM works for me."
        ),
        WaitingListInput(
            run_id=run_id,
            waiting_list_id=2,
            response="Yes, I can accept the available slot.",
        ),
        WaitingListInput(
            run_id=run_id, waiting_list_id=3, response="Yes, 10 AM works for me."
        ),
        WaitingListInput(
            run_id=run_id, waiting_list_id=4, response="Yes, I am available."
        ),
    ]

    request = BatchDecisionInput(
        run_id=run_id,
        schedule_date=schedule_date,
        decisions=decisions,
        waiting_list_responses=waiting_responses,
    )

    with SessionLocal() as session:

        try:

            result = service.execute_batch(session, request)

            print("\n========== DECISIONS ==========")

            for item in result.decisions:

                print(
                    f"Visit {item.visit_id}: "
                    f"{item.action.value.upper()} | "
                    f"{item.reason}"
                )

            print("\n========== WAITING LIST ==========")

            for item in result.waiting_list_results:

                print(
                    f"Waiting entry {item.waiting_list_id}: "
                    f"{item.action.value.upper()} | "
                    f"{item.reason}"
                )

            print("\n========== BATCH SUMMARY ==========")

            print("Confirmed:", result.total_confirmed)
            print("Cancelled:", result.total_cancelled)
            print("Rescheduled:", result.total_rescheduled)
            print("Pending:", result.total_pending)
            print("Opted out:", result.total_opted_out)
            print("Handoffs:", result.total_handoffs)
            print("Waitlist allocated:", result.total_waitlist_allocated)

            assert len(result.decisions) == 10

            assert result.total_confirmed == 2
            assert result.total_cancelled == 2
            assert result.total_rescheduled == 1
            assert result.total_pending == 1
            assert result.total_opted_out == 1
            assert result.total_handoffs == 3

            assert result.total_waitlist_allocated == 3

            print("\n[PASS] Batch summary validated")

            schedule = service.validate_schedule(session, schedule_date)

            print("\n========== FINAL SCHEDULE ==========")

            for allocation in schedule:

                print(
                    allocation.slot.technician.name,
                    allocation.slot.start_time,
                    allocation.visit.customer.name,
                    allocation.visit.appliance,
                )

            assert len(schedule) == 11

            print("\n[PASS] Final schedule validated")

            print("[PASS] No double bookings")

            print("\nALL BATCH TESTS PASSED")

        finally:

            session.rollback()

            print("\nAll database changes rolled back.")


if __name__ == "__main__":
    main()
