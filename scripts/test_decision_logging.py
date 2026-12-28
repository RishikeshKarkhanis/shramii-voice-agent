from uuid import uuid4

from app.database.mongodb import get_collection

from app.services.decision_logging_service import DecisionLoggingService

from app.services.schedule_service import ScheduleService

from app.schemas.decision import (
    DecisionResult,
    DecisionIntent,
    DecisionAction,
    WaitingListResult,
    BatchDecisionResult,
)

from app.schemas.handoff import HandoffCategory


def main():

    run_id = f"AUDIT-TEST-{uuid4()}"

    service = DecisionLoggingService()

    decisions = [
        DecisionResult(
            run_id=run_id,
            visit_id=1,
            customer_id=1,
            intent=DecisionIntent.CONFIRM,
            action=DecisionAction.CONFIRMED,
            reason="Customer confirmed original appointment",
            message="Appointment confirmed",
        ),
        DecisionResult(
            run_id=run_id,
            visit_id=4,
            customer_id=4,
            intent=DecisionIntent.HUMAN_HANDOFF,
            action=DecisionAction.HUMAN_HANDOFF,
            reason="Customer could not specify a time",
            message="Human assistance required",
            human_handoff=True,
            handoff_category=(HandoffCategory.AMBIGUOUS_RESPONSE),
        ),
        DecisionResult(
            run_id=run_id,
            visit_id=6,
            customer_id=6,
            intent=DecisionIntent.HUMAN_HANDOFF,
            action=DecisionAction.HUMAN_HANDOFF,
            reason="Customer reported burning smell",
            message="Urgent human assistance required",
            human_handoff=True,
            urgent=True,
            handoff_category=(HandoffCategory.URGENT_SAFETY),
        ),
        DecisionResult(
            run_id=run_id,
            visit_id=7,
            customer_id=7,
            intent=DecisionIntent.HUMAN_HANDOFF,
            action=DecisionAction.HUMAN_HANDOFF,
            reason="Exact repair cost unavailable",
            message="Support team assistance required",
            human_handoff=True,
            handoff_category=(HandoffCategory.UNKNOWN_FAQ),
        ),
    ]

    waiting_results = [
        WaitingListResult(
            run_id=run_id,
            waiting_list_id=2,
            customer_id=12,
            action=DecisionAction.WAITLIST_PENDING,
            reason="Customer acceptance could not be established",
            raw_response="Maybe later",
        )
    ]

    batch = BatchDecisionResult(
        run_id=run_id,
        schedule_date=ScheduleService.get_tomorrow_date(),
        decisions=decisions,
        waiting_list_results=waiting_results,
        total_confirmed=1,
        total_handoffs=3,
    )

    decision_logs = get_collection("decision_logs")

    waiting_logs = get_collection("waiting_list_logs")

    handoffs = get_collection("human_handoffs")

    try:
        audit = service.persist_batch(batch)

        print("\n========== AUDIT RESULT ==========")

        print(audit.model_dump_json(indent=2))

        assert audit.success

        assert audit.decision_logs_saved == 4

        assert audit.waiting_list_logs_saved == 1

        assert audit.handoffs_saved == 3

        print("[PASS] Audit summary validated")

        assert decision_logs.count_documents({"run_id": run_id}) == 4

        print("[PASS] Decision logs persisted")

        assert waiting_logs.count_documents({"run_id": run_id}) == 1

        print("[PASS] Waiting list logs persisted")

        assert handoffs.count_documents({"run_id": run_id}) == 3

        print("[PASS] Human handoffs persisted")

        urgent = handoffs.find_one({"run_id": run_id, "category": "urgent_safety"})

        assert urgent is not None
        assert urgent["priority"] == "high"

        print("[PASS] Urgent safety priority validated")

        pending = handoffs.count_documents({"run_id": run_id, "status": "pending"})

        assert pending == 3

        print("[PASS] Pending handoff queue validated")

        flagged = decision_logs.count_documents(
            {"run_id": run_id, "human_handoff": True}
        )

        assert flagged == 3

        print("[PASS] Human handoff query validated")

        print("\n========== SAMPLE DECISION LOG ==========")

        print(decision_logs.find_one({"run_id": run_id, "visit_id": 6}))

        print("\nALL 7 AUDIT CHECKS PASSED")

    finally:
        decision_logs.delete_many({"run_id": run_id})
        waiting_logs.delete_many({"run_id": run_id})
        handoffs.delete_many({"run_id": run_id})

        print("\nTemporary MongoDB documents removed.")


if __name__ == "__main__":
    main()
